"""Module 2D1 — status history is truthful and avoids logging PII values."""
import json

from django.test import Client, TestCase
from accounts.models import User, Organization, Membership
from .models import Lead, LeadActivity


class LeadActivityTransitionsTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user(
            email="history-owner@example.com", password="StrongPass2026!", email_verified=True
        )
        cls.org = Organization.objects.create(name="History Test Org", created_by=cls.user)
        Membership.objects.create(user=cls.user, organization=cls.org, role="owner")
        cls.lead = Lead.objects.create(
            organization=cls.org, created_by=cls.user,
            first_name="Sample", last_name="Contact", phone="+1 512 555 0151",
            phone_digits="15125550151", email="sample@example.com",
            property_street="123 Test Ave", property_city="Austin",
            property_state="TX", property_postal_code="78701",
            source="website", service_needed="roof_repair", status="new",
        )

    def setUp(self):
        self.client = Client()
        self.client.force_login(self.user)

    def patch(self, payload):
        return self.client.patch(
            f"/api/leads/{self.lead.pk}/", data=json.dumps(payload),
            content_type="application/json", HTTP_X_ORGANIZATION_ID=str(self.org.pk)
        )

    def test_status_transition_stores_before_and_after(self):
        response = self.patch({"status": "contacted"})
        self.assertEqual(response.status_code, 200, response.content)
        event = LeadActivity.objects.filter(lead=self.lead).latest("created_at")
        self.assertEqual(event.event_type, LeadActivity.Type.STATUS)
        self.assertEqual(event.changes["status"], {"from": "new", "to": "contacted"})
        self.assertEqual(event.summary, "Status changed: New → Contacted")

    def test_non_status_changes_do_not_log_contact_values(self):
        response = self.patch({"email": "different@example.com"})
        self.assertEqual(response.status_code, 200, response.content)
        event = LeadActivity.objects.filter(lead=self.lead).latest("created_at")
        self.assertNotIn("different@example.com", json.dumps({"summary": event.summary, "changes": event.changes}))
        self.assertNotIn("sample@example.com", json.dumps({"summary": event.summary, "changes": event.changes}))
        self.assertEqual(event.changes["fields"], ["email"])

    def test_unchanged_status_creates_no_activity(self):
        response = self.patch({"status": "new"})
        self.assertEqual(response.status_code, 200, response.content)
        self.assertFalse(LeadActivity.objects.filter(lead=self.lead).exists())
