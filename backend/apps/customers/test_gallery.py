"""Private, multi-photo customer gallery; conversion and tenant protections."""
from io import BytesIO
from PIL import Image
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from accounts.models import Membership, Organization, User
from apps.customers.models import Customer, CustomerProperty, CustomerPropertyPhoto
from apps.leads.models import Lead


class CustomerGalleryTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.owner=User.objects.create_user(email="gallery-owner@example.com", password="StrongPass#123",email_verified=True)
        cls.other=User.objects.create_user(email="gallery-other@example.com", password="StrongPass#123",email_verified=True)
        cls.org=Organization.objects.create(name="Gallery Org",created_by=cls.owner)
        cls.org2=Organization.objects.create(name="Gallery Other Org",created_by=cls.other)
        Membership.objects.create(user=cls.owner,organization=cls.org,role="owner")
        Membership.objects.create(user=cls.other,organization=cls.org2,role="owner")
        cls.customer=Customer.objects.create(organization=cls.org,created_by=cls.owner,first_name="Test",last_name="Gallery",phone="5550123456",phone_digits="5550123456")
        cls.prop=CustomerProperty.objects.create(customer=cls.customer,street="10 Oak St",city="Austin",state="TX",postal_code="78701",is_primary=True)

    def setUp(self):
        import tempfile
        from unittest.mock import patch
        from apps.customers.models import private_customer_storage
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        patcher=patch.object(private_customer_storage,"location",self.temp.name)
        patcher.start();self.addCleanup(patcher.stop)
        self.client.force_login(self.owner)
        self.url=f"/api/customers/{self.customer.id}/properties/{self.prop.id}/gallery/"
        self.header={"HTTP_X_ORGANIZATION_ID":str(self.org.pk)}

    def picture(self,color):
        output=BytesIO();Image.new("RGB",(30,20),color).save(output,"PNG")
        return SimpleUploadedFile(f"{color}.png",output.getvalue(),content_type="image/png")

    def test_multiple_upload_and_list(self):
        response=self.client.post(self.url,{"files":[self.picture("red"),self.picture("blue")]},**self.header)
        self.assertEqual(response.status_code,201,response.content)
        self.assertEqual(CustomerPropertyPhoto.objects.count(),2)
        self.assertEqual(self.client.get(self.url,**self.header).json()["photos"].__len__(),2)
        self.assertEqual(CustomerProperty.objects.count(),1)

    def test_private_image_and_delete(self):
        photo_id=self.client.post(self.url,{"files":[self.picture("green")]},**self.header).json()["photos"][0]["id"]
        url=f"{self.url}{photo_id}/"
        fetched=self.client.get(url,**self.header)
        self.assertEqual(fetched.status_code,200)
        self.assertEqual(fetched["Content-Type"],"image/jpeg")
        self.assertIn("no-store",fetched["Cache-Control"])
        self.assertEqual(self.client.delete(url,**self.header).status_code,200)
        self.assertEqual(self.client.get(url,**self.header).status_code,404)

    def test_other_company_denied(self):
        self.client.force_login(self.other)
        headers={"HTTP_X_ORGANIZATION_ID":str(self.org2.pk)}
        self.assertEqual(self.client.get(self.url,**headers).status_code,404)
        self.assertEqual(self.client.post(self.url,{"files":[self.picture("red")]},**headers).status_code,404)

    def test_non_won_lead_conversion_denied(self):
        lead=Lead.objects.create(organization=self.org,created_by=self.owner,first_name="Open",last_name="Lead",phone="5559988999",phone_digits="5559988999",property_street="9 Elm",property_city="Austin",property_state="TX",property_postal_code="78703",source="website",service_needed="roof_repair",status="new")
        import json
        result=self.client.post('/api/customers/convert/',json.dumps({'lead_id':str(lead.pk)}),content_type='application/json',**self.header)
        self.assertEqual(result.status_code,409)
        self.assertFalse(Customer.objects.filter(lead=lead).exists())
