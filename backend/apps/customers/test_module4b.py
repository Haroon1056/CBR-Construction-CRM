"""Module 4B: atomic onboarding, filters, private property photos, and access controls."""
from io import BytesIO
import json
from PIL import Image
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from accounts.models import Membership, Organization, User
from apps.leads.models import Lead
from .models import Customer, CustomerNote, CustomerProperty


class CustomerParityTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.owner = User.objects.create_user(email="m4b-owner@example.com", password="TestPass#123", email_verified=True)
        cls.other = User.objects.create_user(email="m4b-other@example.com", password="TestPass#123", email_verified=True)
        cls.rep = User.objects.create_user(email="m4b-rep@example.com", password="TestPass#123", email_verified=True)
        cls.org = Organization.objects.create(name="Customer Parity", created_by=cls.owner)
        cls.org2 = Organization.objects.create(name="Other Parity", created_by=cls.other)
        cls.member = Membership.objects.create(user=cls.owner, organization=cls.org, role="owner")
        cls.member2 = Membership.objects.create(user=cls.other, organization=cls.org2, role="owner")
        cls.rep_member = Membership.objects.create(user=cls.rep, organization=cls.org, role="sales_rep")

    def body(self, **overrides):
        customer = {"first_name":"Mia", "last_name":"Morgan", "phone":"+1-512-555-0108", "email":"mia-parity@example.com", "customer_type":"residential", "preferred_contact_methods":["phone"], "tags":["VIP"], "status":"active"}
        customer.update(overrides)
        return {"customer":customer,"primary_property":{"street":"123 Elm St","unit":"","city":"Austin","state":"TX","postal_code":"78701","country":"United States","roof_type":"Asphalt"},"source":"Referral","assigned_to":str(self.rep_member.pk),"note":"Prefers phone calls"}

    def request(self, method, path, *, payload=None, user=None, org=None):
        self.client.force_login(user or self.owner)
        return getattr(self.client, method)(path, data=json.dumps(payload) if payload is not None else None, content_type="application/json", HTTP_X_ORGANIZATION_ID=str(getattr(org,"pk",org) or self.org.pk))

    def create(self, payload=None):
        return self.request("post", "/api/customers/create-full/", payload=payload or self.body())

    def photo(self, data=None):
        if data is None:
            image = Image.new("RGB", (64, 48), "white")
            output = BytesIO(); image.save(output, format="PNG"); data = output.getvalue()
        return SimpleUploadedFile("test-photo.png", data, content_type="image/png")

    def upload(self, cid, pid, user=None, org=None, file=None):
        self.client.force_login(user or self.owner)
        return self.client.post(f"/api/customers/{cid}/properties/{pid}/photo/", {"file":file or self.photo()}, HTTP_X_ORGANIZATION_ID=str(getattr(org,"pk",org) or self.org.pk))

    def test_01_atomic_customer_property_and_note(self):
        r=self.create();self.assertEqual(r.status_code,201,r.content)
        c=r.json()["customer"]
        self.assertEqual(c["property_count"],1)
        self.assertEqual(c["source"],"Referral")
        self.assertEqual(c["assigned_to"],str(self.rep_member.pk))
        self.assertEqual(CustomerNote.objects.count(),1)
        self.assertEqual(CustomerProperty.objects.count(),1)
        self.assertEqual(c["properties"][0]["roof_type"],"Asphalt")

    def test_02_invalid_property_does_not_create_customer(self):
        payload=self.body();payload["primary_property"].pop("street")
        r=self.create(payload);self.assertEqual(r.status_code,400)
        self.assertEqual(Customer.objects.count(),0)

    def test_03_invalid_assignee_does_not_create_customer(self):
        payload=self.body();payload["assigned_to"]=str(self.member2.pk)
        self.assertEqual(self.create(payload).status_code,403)
        self.assertEqual(Customer.objects.count(),0)

    def test_04_duplicate_blocked_without_second_property(self):
        self.assertEqual(self.create().status_code,201)
        self.assertEqual(self.create().status_code,409)
        self.assertEqual(CustomerProperty.objects.count(),1)

    def test_05_create_without_property(self):
        payload=self.body();payload["primary_property"]=None
        r=self.create(payload);self.assertEqual(r.status_code,201,r.content)
        self.assertEqual(r.json()["customer"]["property_count"],0)

    def test_06_customer_filters_and_page_size(self):
        self.create()
        listing=self.request("get",f"/api/customers/?location=Austin&assigned_to={self.rep_member.pk}&page_size=10")
        self.assertEqual(listing.status_code,200,listing.content)
        self.assertEqual(listing.json()["count"],1)
        self.assertEqual(listing.json()["page_size"],10)
        self.assertEqual(self.request("get","/api/customers/?page_size=1000").status_code,400)

    def test_07_private_photo_upload_and_thumbnail(self):
        c=self.create().json()["customer"]
        p=c["properties"][0]["id"]
        uploaded=self.upload(c["id"],p)
        self.assertEqual(uploaded.status_code,200,uploaded.content)
        self.assertTrue(uploaded.json()["property"]["has_photo"])
        shown=self.request("get",f"/api/customers/{c['id']}/properties/{p}/photo/")
        self.assertEqual(shown.status_code,200)
        self.assertEqual(shown["Content-Type"],"image/jpeg")
        cache_directives = {
            part.strip().lower()
            for part in shown["Cache-Control"].split(",")
        }
        self.assertIn("private", cache_directives)
        self.assertIn("no-store", cache_directives)
        self.assertNotIn("photo_url",uploaded.json()["property"])

    def test_08_bad_photo_rejected(self):
        c=self.create().json()["customer"]
        p=c["properties"][0]["id"]
        self.assertEqual(self.upload(c["id"],p,file=self.photo(b"not a png image")).status_code,400)
        self.assertFalse(CustomerProperty.objects.get(pk=p).photo)

    def test_09_cross_company_photo_not_visible(self):
        c=self.create().json()["customer"];p=c["properties"][0]["id"]
        self.upload(c["id"],p)
        r=self.request("get",f"/api/customers/{c['id']}/properties/{p}/photo/",user=self.other,org=self.org2)
        self.assertEqual(r.status_code,404)

    def test_10_sales_rep_cannot_upload(self):
        c=self.create().json()["customer"];p=c["properties"][0]["id"]
        self.assertEqual(self.upload(c["id"],p,user=self.rep).status_code,403)

    def test_11_photo_delete(self):
        c=self.create().json()["customer"];p=c["properties"][0]["id"]
        self.upload(c["id"],p)
        r=self.request("delete",f"/api/customers/{c['id']}/properties/{p}/photo/")
        self.assertEqual(r.status_code,200,r.content)
        self.assertFalse(CustomerProperty.objects.get(pk=p).photo)

    def test_12_linked_won_photo_remains_managed_by_lead(self):
        lead=Lead.objects.create(organization=self.org,created_by=self.owner,first_name="Lead",last_name="Owner",phone="5125559988",phone_digits="5125559988",email="linked-4b@example.com",property_street="14 Pine St",property_city="Austin",property_state="TX",property_postal_code="78703",source="website",service_needed="roof_repair",status="won")
        c=self.request("post","/api/customers/convert/",payload={"lead_id":str(lead.pk)}).json()["customer"]
        self.assertEqual(self.upload(c["id"],c["properties"][0]["id"]).status_code,409)
