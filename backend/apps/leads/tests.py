"""Module 2A: tenant isolation, roles, validation and core lifecycle tests."""
import json
from django.test import TestCase, Client
from accounts.models import User, Organization, Membership
from .models import Lead, LeadActivity


class LeadCoreTests(TestCase):
    URL = "/api/leads/"

    @classmethod
    def setUpTestData(cls):
        cls.owner = User.objects.create_user(email="lead-owner@example.com", password="StrongPass2026!", email_verified=True)
        cls.rep = User.objects.create_user(email="lead-rep@example.com", password="StrongPass2026!", email_verified=True)
        cls.other = User.objects.create_user(email="lead-other@example.com", password="StrongPass2026!", email_verified=True)
        cls.crew = User.objects.create_user(email="lead-crew@example.com", password="StrongPass2026!", email_verified=True)
        cls.org = Organization.objects.create(name="CBR East", created_by=cls.owner)
        cls.other_org = Organization.objects.create(name="CBR West", created_by=cls.other)
        cls.owner_m = Membership.objects.create(user=cls.owner, organization=cls.org, role="owner")
        cls.rep_m = Membership.objects.create(user=cls.rep, organization=cls.org, role="sales_rep")
        cls.crew_m = Membership.objects.create(user=cls.crew, organization=cls.org, role="crew")
        cls.other_m = Membership.objects.create(user=cls.other, organization=cls.other_org, role="owner")

    def payload(self, **updates):
        data = {
            "first_name": "Robert", "last_name": "Johnson", "phone": "+1 (512) 555-0187",
            "email": "Robert@Example.COM", "preferred_contact_methods": ["phone", "email"],
            "customer_type": "residential", "property_street": "123 Maple St",
            "property_city": "Austin", "property_state": "Texas",
            "property_postal_code": "78701", "source": "google_ads",
            "service_needed": "roof_replacement", "description": "Roof leaking after storm",
            "priority": "high", "tags": ["Storm Damage"],
        }
        data.update(updates)
        return data

    def request(self, method, url=None, *, user=None, org=None, payload=None):
        if user:
            self.client.force_login(user)
        org_id = getattr(org, "pk", org) if org is not None else self.org.pk
        kwargs = {"HTTP_X_ORGANIZATION_ID": str(org_id)}
        return getattr(self.client, method)(url or self.URL,
            data=json.dumps(payload) if payload is not None else None,
            content_type="application/json", **kwargs)

    def create(self, user=None, org=None, **updates):
        return self.request("post", user=user or self.owner, org=org,
                            payload=self.payload(**updates))

    def test_01_requires_login(self):
        response = self.client.get(self.URL, HTTP_X_ORGANIZATION_ID=str(self.org.id))
        self.assertEqual(response.status_code, 401)

    def test_02_verified_owner_can_create_and_activity_is_logged(self):
        response = self.create()
        self.assertEqual(response.status_code, 201, response.content)
        lead = Lead.objects.get(pk=response.json()["lead"]["id"])
        self.assertEqual(lead.organization_id, self.org.id)
        self.assertEqual(lead.email, "robert@example.com")
        self.assertEqual(lead.activities.count(), 1)
        self.assertEqual(lead.activities.first().event_type, LeadActivity.Type.CREATED)

    def test_03_rejects_foreign_organization_header(self):
        response = self.create(org=self.other_org)
        self.assertEqual(response.status_code, 403)
        self.assertEqual(Lead.objects.count(), 0)

    def test_04_disallow_crew_and_inactive_members(self):
        response = self.create(user=self.crew)
        self.assertEqual(response.status_code, 403)
        self.rep_m.is_active = False
        self.rep_m.save(update_fields=["is_active"])
        self.assertEqual(self.create(user=self.rep).status_code, 403)

    def test_05_rep_can_create_own_lead_not_assign_to_other_rep(self):
        own = self.create(user=self.rep)
        self.assertEqual(own.status_code, 201, own.content)
        self.assertEqual(own.json()["lead"]["assigned_to"], str(self.rep_m.pk))
        foreign_assign = self.create(user=self.rep, assigned_to=str(self.owner_m.pk))
        self.assertEqual(foreign_assign.status_code, 403)

    def test_06_rep_does_not_see_owner_lead(self):
        lead_id = self.create().json()["lead"]["id"]
        r = self.request("get", user=self.rep)
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()["count"], 0)
        self.assertEqual(self.request("get", self.URL+lead_id+"/", user=self.rep).status_code, 404)

    def test_07_tenant_isolation_on_id(self):
        lead_id = self.create().json()["lead"]["id"]
        self.assertEqual(self.request("get", self.URL+lead_id+"/", user=self.other,
                          org=self.other_org).status_code, 404)

    def test_08_invalid_budget_and_tags_rejected(self):
        self.assertEqual(self.create(budget_min="12000", budget_max="1000").status_code, 400)
        self.assertEqual(self.create(tags=["Storm", "storm"]).status_code, 400)
        self.assertEqual(self.create(phone="abc").status_code, 400)
        self.assertEqual(Lead.objects.count(), 0)

    def test_09_rejects_won_without_pipeline(self):
        self.assertEqual(self.create(status="won").status_code, 400)

    def test_10_patch_changes_status_and_logs_event(self):
        lead_id = self.create().json()["lead"]["id"]
        r = self.request("patch", self.URL+lead_id+"/", user=self.owner,
                         payload={"status": "contacted"})
        self.assertEqual(r.status_code, 200, r.content)
        self.assertEqual(r.json()["lead"]["status"], "contacted")
        self.assertEqual(LeadActivity.objects.filter(lead_id=lead_id).count(), 2)

    def test_11_list_search_filter_pagination_and_stats(self):
        self.create()
        self.create(first_name="Sarah", email="sarah@example.com", source="referral", status="contacted")
        result = self.request("get", f"{self.URL}?q=Sarah&page=1&page_size=1", user=self.owner)
        self.assertEqual(result.status_code, 200, result.content)
        self.assertEqual(result.json()["count"], 1)
        self.assertEqual(result.json()["stats"]["total"], 2)
        self.assertEqual(result.json()["results"][0]["first_name"], "Sarah")
        self.assertEqual(self.request("get", f"{self.URL}?ordering=DROP", user=self.owner).status_code, 400)

    def test_12_notes_are_private_and_activity_logged(self):
        lead_id = self.create().json()["lead"]["id"]
        r = self.request("post", self.URL+lead_id+"/notes/", user=self.owner,
                         payload={"body": "Call before Friday"})
        self.assertEqual(r.status_code, 201, r.content)
        self.assertEqual(self.request("get", self.URL+lead_id+"/notes/", user=self.rep).status_code, 404)
        self.assertEqual(self.request("get", self.URL+lead_id+"/activity/", user=self.owner).json()["activities"][0]["event_type"], "note")

    def test_13_tasks_create_and_complete(self):
        lead_id = self.create().json()["lead"]["id"]
        url = self.URL+lead_id+"/tasks/"
        r = self.request("post", url, user=self.owner, payload={"title": "Call customer"})
        self.assertEqual(r.status_code, 201, r.content)
        task_id = r.json()["task"]["id"]
        done = self.request("patch", url+task_id+"/", user=self.owner, payload={"status": "done"})
        self.assertEqual(done.status_code, 200, done.content)
        self.assertEqual(done.json()["task"]["status"], "done")

    def test_14_only_manager_may_archive_or_restore(self):
        lead_id = self.create().json()["lead"]["id"]
        url = self.URL+lead_id+"/archive/"
        self.assertEqual(self.request("post", url, user=self.rep, payload={}).status_code, 403)
        self.assertEqual(self.request("post", url, user=self.owner, payload={}).status_code, 200)
        self.assertEqual(self.request("get", user=self.owner).json()["count"], 0)
        self.assertEqual(self.request("post", url, user=self.owner, payload={"restore":True}).status_code, 200)
        self.assertEqual(self.request("get", user=self.owner).json()["count"], 1)

    def test_15_duplicate_check_only_visible_records(self):
        self.create()
        response = self.request("get", self.URL+"duplicates/?email=robert@example.com", user=self.owner)
        self.assertEqual(len(response.json()["matches"]), 1)
        response = self.request("get", self.URL+"duplicates/?email=robert@example.com", user=self.rep)
        self.assertEqual(len(response.json()["matches"]), 0)
        phone_response = self.request("get", self.URL+"duplicates/?phone=15125550187", user=self.owner)
        self.assertEqual(len(phone_response.json()["matches"]), 1)

    def test_16_csv_export_manager_only(self):
        self.create(first_name="=HYPERLINK", last_name="Jones")
        self.assertEqual(self.request("get", self.URL+"export/", user=self.rep).status_code, 403)
        r = self.request("get", self.URL+"export/", user=self.owner)
        self.assertEqual(r.status_code, 200)
        self.assertIn("'=HYPERLINK", r.content.decode())

    def test_17_no_client_tenant_override(self):
        response = self.create(organization_id=str(self.other_org.id))
        self.assertEqual(response.status_code, 400, response.content)
        self.assertEqual(Lead.objects.count(), 0)

    def test_18_unverified_user_cannot_write(self):
        self.owner.email_verified = False
        self.owner.save(update_fields=["email_verified"])
        self.assertEqual(self.create().status_code, 403)

    def test_19_assignee_must_be_current_company_member(self):
        self.assertEqual(self.create(assigned_to=str(self.other_m.pk)).status_code, 400)

    def test_20_wrong_http_method_rejected(self):
        self.client.force_login(self.owner)
        self.assertEqual(self.client.delete(self.URL, HTTP_X_ORGANIZATION_ID=str(self.org.pk)).status_code, 405)
