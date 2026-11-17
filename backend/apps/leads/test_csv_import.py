"""Module 2D2 regression tests for validation, company isolation, and two-phase import."""
import csv
import io
import json
from django.test import TestCase
from accounts.models import User, Organization, Membership
from .models import Lead, LeadActivity


class CsvImportTests(TestCase):
    PREVIEW = "/api/leads/import/preview/"
    COMMIT = "/api/leads/import/commit/"

    @classmethod
    def setUpTestData(cls):
        cls.owner = User.objects.create_user(email="csv-owner@example.com", password="StrongPassword!2026", email_verified=True)
        cls.rep = User.objects.create_user(email="csv-rep@example.com", password="StrongPassword!2026", email_verified=True)
        cls.crew = User.objects.create_user(email="csv-crew@example.com", password="StrongPassword!2026", email_verified=True)
        cls.other = User.objects.create_user(email="csv-other@example.com", password="StrongPassword!2026", email_verified=True)
        cls.org = Organization.objects.create(name="CSV Company", created_by=cls.owner)
        cls.other_org = Organization.objects.create(name="CSV Other", created_by=cls.other)
        Membership.objects.create(user=cls.owner, organization=cls.org, role="owner")
        Membership.objects.create(user=cls.rep, organization=cls.org, role="sales_rep")
        Membership.objects.create(user=cls.crew, organization=cls.org, role="crew")
        Membership.objects.create(user=cls.other, organization=cls.other_org, role="owner")

    @staticmethod
    def content(rows=None):
        stream = io.StringIO()
        writer = csv.writer(stream)
        writer.writerow(["First Name", "Last Name", "Phone", "Street", "City", "State", "Zip", "Source", "Service", "Email"])
        for row in rows or [["Robert", "Johnson", "+1-512-555-0100", "123 Maple Street", "Austin", "Texas", "78701", "Google Ads", "Roof Repair", "r@example.com"]]:
            writer.writerow(row)
        return stream.getvalue()

    @staticmethod
    def mapping():
        return dict(zip(["first_name", "last_name", "phone", "property_street", "property_city", "property_state", "property_postal_code", "source", "service_needed", "email"],
                        ["First Name", "Last Name", "Phone", "Street", "City", "State", "Zip", "Source", "Service", "Email"]))

    def request(self, endpoint, user=None, org=None, raw=None, mapping=None, token=None):
        self.client.force_login(user or self.owner)
        payload = {"csv_text": raw if raw is not None else self.content(), "mapping": mapping if mapping is not None else self.mapping()}
        if token is not None:
            payload["preview_token"] = token
        return self.client.post(endpoint, data=json.dumps(payload), content_type="application/json", HTTP_X_ORGANIZATION_ID=str(org or self.org.pk))

    def test_preview_is_read_only_then_commit_creates_and_logs(self):
        result = self.request(self.PREVIEW)
        self.assertEqual(result.status_code, 200, result.content)
        self.assertEqual(result.json()["counts"]["valid"], 1)
        self.assertEqual(Lead.objects.count(), 0)
        commit = self.request(self.COMMIT, token=result.json()["preview_token"])
        self.assertEqual(commit.status_code, 200, commit.content)
        self.assertEqual(commit.json()["counts"]["valid"], 1)
        lead = Lead.objects.get()
        self.assertEqual(lead.source, "google_ads")
        self.assertEqual(lead.service_needed, "roof_repair")
        self.assertEqual(lead.activities.first().event_type, LeadActivity.Type.CREATED)

    def test_repeat_commit_skips_duplicate(self):
        preview = self.request(self.PREVIEW).json()
        self.request(self.COMMIT, token=preview["preview_token"])
        repeated = self.request(self.COMMIT, token=preview["preview_token"])
        self.assertEqual(repeated.json()["counts"]["duplicate"], 1)
        self.assertEqual(Lead.objects.count(), 1)

    def test_representative_cannot_import(self):
        self.assertEqual(self.request(self.PREVIEW, user=self.rep).status_code, 403)
        self.assertEqual(self.request(self.PREVIEW, user=self.crew).status_code, 403)
        self.assertEqual(Lead.objects.count(), 0)

    def test_wrong_tenant_header_denied(self):
        self.assertEqual(self.request(self.PREVIEW, user=self.owner, org=self.other_org.pk).status_code, 403)

    def test_signed_preview_binds_user_and_org(self):
        token = self.request(self.PREVIEW).json()["preview_token"]
        self.assertEqual(self.request(self.COMMIT, user=self.other, org=self.other_org.pk, token=token).status_code, 409)
        self.assertEqual(Lead.objects.count(), 0)

    def test_changed_file_or_mapping_fails_without_writes(self):
        token = self.request(self.PREVIEW).json()["preview_token"]
        changed = self.content([["Another", "User", "5554442222", "24 Main", "Austin", "Texas", "78701", "Website", "Roof Repair", "different@example.com"]])
        self.assertEqual(self.request(self.COMMIT, raw=changed, token=token).status_code, 409)
        self.assertEqual(Lead.objects.count(), 0)

    def test_validation_error_preview_does_not_import(self):
        csv_text = self.content([["Robert", "Johnson", "abc", "123 Maple Street", "Austin", "Texas", "78701", "Website", "Roof Repair", "r@example.com"]])
        preview = self.request(self.PREVIEW, raw=csv_text)
        self.assertEqual(preview.status_code, 200)
        self.assertEqual(preview.json()["counts"]["invalid"], 1)
        result = self.request(self.COMMIT, raw=csv_text, token=preview.json()["preview_token"])
        self.assertEqual(result.json()["counts"]["valid"], 0)
        self.assertEqual(Lead.objects.count(), 0)

    def test_duplicate_within_csv_skips_second(self):
        item = ["Robert", "Johnson", "+1-512-555-0100", "123 Maple Street", "Austin", "Texas", "78701", "Website", "Roof Repair", "r@example.com"]
        content = self.content([item, item])
        preview = self.request(self.PREVIEW, raw=content)
        self.assertEqual(preview.json()["counts"]["duplicate"], 1)
        commit = self.request(self.COMMIT, raw=content, token=preview.json()["preview_token"])
        self.assertEqual(commit.json()["counts"]["valid"], 1)
        self.assertEqual(Lead.objects.count(), 1)

    def test_missing_mapping_and_invalid_csv(self):
        mapping = self.mapping()
        mapping.pop("phone")
        self.assertEqual(self.request(self.PREVIEW, mapping=mapping).status_code, 400)
        malformed = self.content().splitlines()[0] + '\n"unterminated'
        self.assertEqual(self.request(self.PREVIEW, raw=malformed).status_code, 400)

    def test_max_rows_and_no_unapproved_tenant_field(self):
        base = ["Robert", "Johnson", "+1-512-555-0100", "123 Maple Street", "Austin", "Texas", "78701", "Website", "Roof Repair", "r@example.com"]
        self.assertEqual(self.request(self.PREVIEW, raw=self.content([base] * 251)).status_code, 400)
        m = self.mapping()
        m["organization_id"] = "First Name"
        self.assertEqual(self.request(self.PREVIEW, mapping=m).status_code, 400)

    def test_won_status_cannot_be_imported(self):
        mapping = self.mapping()
        mapping["status"] = "Stage"
        raw = self.content().replace("Service,Email", "Service,Email,Stage").replace("Roof Repair,r@example.com", "Roof Repair,r@example.com,Won")
        result = self.request(self.PREVIEW, raw=raw, mapping=mapping)
        self.assertEqual(result.status_code, 200, result.content)
        self.assertEqual(result.json()["counts"]["invalid"], 1)

    def test_other_org_duplicate_does_not_block(self):
        owner_preview = self.request(self.PREVIEW).json()
        self.request(self.COMMIT, token=owner_preview["preview_token"])
        preview_other = self.request(self.PREVIEW, user=self.other, org=self.other_org.pk)
        self.assertEqual(preview_other.json()["counts"]["valid"], 1)
