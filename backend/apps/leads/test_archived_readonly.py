"""Archived Leads: readable historical record; writes blocked; tenant scope unchanged."""
import json
from django.test import TestCase
from accounts.models import User, Organization, Membership
from .models import Lead


class ArchivedLeadReadOnlyTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.owner = User.objects.create_user(email="archive-owner@example.test", password="StrongPass2026!", email_verified=True)
        cls.outsider = User.objects.create_user(email="archive-outsider@example.test", password="StrongPass2026!", email_verified=True)
        cls.org = Organization.objects.create(name="Archive Test Org", created_by=cls.owner)
        cls.other_org = Organization.objects.create(name="Other Archive Org", created_by=cls.outsider)
        Membership.objects.create(organization=cls.org, user=cls.owner, role="owner")
        Membership.objects.create(organization=cls.other_org, user=cls.outsider, role="owner")
        cls.lead = Lead.objects.create(
            organization=cls.org, created_by=cls.owner,
            first_name="Sample", last_name="Archived", phone="15125550151",
            property_street="1 Sample Street", property_city="Austin", property_state="TX",
            property_postal_code="78701", source="website", service_needed="roof_repair"
        )

    def setUp(self):
        self.client.force_login(self.owner)
        self.root = f"/api/leads/{self.lead.pk}/"

    def call(self, method, path, payload=None, *, other=False):
        if other:
            self.client.force_login(self.outsider)
        header = {"HTTP_X_ORGANIZATION_ID": str((self.other_org if other else self.org).pk)}
        kwargs = dict(header)
        if payload is not None:
            kwargs["data"] = json.dumps(payload)
            kwargs["content_type"] = "application/json"
        return getattr(self.client, method)(path, **kwargs)

    def test_01_read_history_after_archive_but_no_new_notes_tasks_or_files(self):
        self.assertEqual(self.call("post", self.root+"notes/", {"body":"Before archive"}).status_code, 201)
        self.assertEqual(self.call("post", self.root+"tasks/", {"title":"Follow up"}).status_code, 201)
        self.assertEqual(self.call("post", self.root+"archive/", {}).status_code, 200)
        for endpoint, data_key in (("notes/", "notes"), ("tasks/", "tasks"), ("attachments/", "attachments")):
            res = self.call("get", self.root+endpoint)
            self.assertEqual(res.status_code, 200, res.content)
            self.assertIn(data_key, res.json())
        self.assertEqual(self.call("get", self.root+"activity/").status_code, 200)
        self.assertEqual(self.call("post", self.root+"notes/", {"body":"Not allowed"}).status_code, 404)
        self.assertEqual(self.call("post", self.root+"tasks/", {"title":"Not allowed"}).status_code, 404)
        self.assertEqual(self.call("patch", self.root, {"status":"contacted"}).status_code, 404)

    def test_02_other_company_cannot_read_archived_history(self):
        self.assertEqual(self.call("post", self.root+"archive/", {}).status_code, 200)
        for endpoint in ("", "notes/", "tasks/", "activity/", "attachments/"):
            response = self.call("get", self.root+endpoint, other=True)
            self.assertEqual(response.status_code, 404, (endpoint, response.content))

    def test_03_restored_lead_accepts_normal_changes(self):
        self.assertEqual(self.call("post", self.root+"archive/", {}).status_code, 200)
        self.assertEqual(self.call("post", self.root+"archive/", {"restore": True}).status_code, 200)
        self.assertEqual(self.call("post", self.root+"notes/", {"body": "Restored"}).status_code, 201)
        self.assertEqual(self.call("post", self.root+"tasks/", {"title": "Check roof"}).status_code, 201)
