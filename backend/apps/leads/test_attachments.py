"""Module 2B acceptance checks for private lead attachments and tenant permissions."""
import shutil
import tempfile
from pathlib import Path
from unittest.mock import patch
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from accounts.models import User, Organization, Membership
from .attachments_models import LeadAttachment, private_lead_storage
from .models import Lead

PDF = b"%PDF-1.4\n1 0 obj\n<< /Type /Catalog >>\nendobj\n%%EOF\n"


class LeadAttachmentTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.owner = User.objects.create_user(email="a-owner@example.test", password="StrongPass2026!", email_verified=True)
        cls.rep = User.objects.create_user(email="a-rep@example.test", password="StrongPass2026!", email_verified=True)
        cls.outsider = User.objects.create_user(email="a-out@example.test", password="StrongPass2026!", email_verified=True)
        cls.unverified = User.objects.create_user(email="a-unverified@example.test", password="StrongPass2026!", email_verified=False)
        cls.org = Organization.objects.create(name="Attach East", created_by=cls.owner)
        cls.other = Organization.objects.create(name="Attach West", created_by=cls.outsider)
        cls.owner_m = Membership.objects.create(user=cls.owner, organization=cls.org, role="owner")
        cls.rep_m = Membership.objects.create(user=cls.rep, organization=cls.org, role="sales_rep")
        cls.out_m = Membership.objects.create(user=cls.outsider, organization=cls.other, role="owner")
        cls.unverified_m = Membership.objects.create(user=cls.unverified, organization=cls.org, role="sales_rep")
        cls.lead = Lead.objects.create(organization=cls.org, created_by=cls.owner,
            first_name="Robert", last_name="Johnson", phone="(512) 555-0187",
            property_street="123 Maple", property_city="Austin", property_state="TX",
            property_postal_code="78701", source="website", service_needed="roof_repair")

    def setUp(self):
        self.directory = tempfile.mkdtemp(prefix="cbr-private-lead-test-")
        self.patch_path = patch.object(private_lead_storage, "location", self.directory)
        self.patch_path.start()
        self.addCleanup(self.patch_path.stop)
        self.addCleanup(shutil.rmtree, self.directory, ignore_errors=True)
        self.url = f"/api/leads/{self.lead.pk}/attachments/"

    def use(self, user, org=None):
        self.client.force_login(user)
        return {"HTTP_X_ORGANIZATION_ID": str((org or self.org).pk)}

    def post(self, user=None, org=None, filename="roof.pdf", data=PDF):
        header = self.use(user or self.owner, org)
        return self.client.post(self.url, {"files": SimpleUploadedFile(filename, data)}, **header)

    def test_01_upload_list_and_private_download(self):
        created = self.post()
        self.assertEqual(created.status_code, 201, created.content)
        attachment = LeadAttachment.objects.get()
        self.assertNotIn("roof.pdf", attachment.file.name)
        self.assertNotIn("url", created.json()["attachments"][0])
        self.assertEqual(self.client.get(self.url, **self.use(self.owner)).json()["attachments"][0]["name"], "roof.pdf")
        download = self.client.get(f"{self.url}{attachment.id}/download/", **self.use(self.owner))
        self.assertEqual(download.status_code, 200)
        self.assertIn("attachment", download["Content-Disposition"])
        self.assertEqual(download["X-Content-Type-Options"], "nosniff")
        self.assertEqual(b"".join(download.streaming_content), PDF)

    def test_02_other_company_cannot_list_or_read(self):
        aid = self.post().json()["attachments"][0]["id"]
        self.assertEqual(self.client.get(self.url, **self.use(self.outsider, self.other)).status_code, 404)
        self.assertEqual(self.client.get(f"{self.url}{aid}/download/", **self.use(self.outsider, self.other)).status_code, 404)

    def test_03_unassigned_rep_cannot_read_files(self):
        aid = self.post().json()["attachments"][0]["id"]
        self.assertEqual(self.client.get(self.url, **self.use(self.rep)).status_code, 404)
        self.assertEqual(self.client.get(f"{self.url}{aid}/download/", **self.use(self.rep)).status_code, 404)

    def test_04_sales_rep_assigned_can_upload(self):
        self.lead.assigned_to = self.rep_m
        self.lead.save(update_fields=["assigned_to"])
        self.assertEqual(self.post(self.rep).status_code, 201)

    def test_05_rejects_bad_extensions_and_spoofed_pdf(self):
        self.assertEqual(self.post(filename="evil.svg", data=b"<svg></svg>").status_code, 400)
        self.assertEqual(self.post(filename="pretend.pdf", data=b"not a pdf").status_code, 400)
        self.assertEqual(LeadAttachment.objects.count(), 0)

    def test_06_rejects_large_and_empty_files(self):
        self.assertEqual(self.post(data=b"").status_code, 400)
        self.assertEqual(self.post(data=PDF + b"X" * (10*1024*1024)).status_code, 400)
        self.assertEqual(LeadAttachment.objects.count(), 0)

    def test_07_unverified_cannot_upload_even_if_assigned(self):
        self.lead.assigned_to = self.unverified_m
        self.lead.save(update_fields=["assigned_to"])
        self.assertEqual(self.post(self.unverified).status_code, 403)

    def test_08_delete_removes_file_and_logs_activity(self):
        aid = self.post().json()["attachments"][0]["id"]
        obj = LeadAttachment.objects.get(pk=aid)
        stored = Path(obj.file.path)
        self.assertTrue(stored.exists())
        r = self.client.delete(f"{self.url}{aid}/", **self.use(self.owner))
        self.assertEqual(r.status_code, 200, r.content)
        self.assertFalse(LeadAttachment.objects.filter(pk=aid).exists())
        self.assertFalse(stored.exists())
        self.assertEqual(self.lead.activities.count(), 2)

    def test_09_read_only_with_unauthenticated_user(self):
        self.client.logout()
        result = self.client.get(self.url, HTTP_X_ORGANIZATION_ID=str(self.org.pk))
        self.assertEqual(result.status_code, 401)

    def test_10_upload_limit_20_files(self):
        self.post()
        for n in range(19):
            self.assertEqual(self.post(filename=f"roof-{n}.pdf").status_code, 201)
        self.assertEqual(self.post(filename="excess.pdf").status_code, 400)
        self.assertEqual(LeadAttachment.objects.count(), 20)
