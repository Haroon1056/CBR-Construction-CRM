"""Module 3A: designated private photo, authorization, and Pipeline integration."""
import io
import json
import shutil
import tempfile
from unittest.mock import patch

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from PIL import Image

from accounts.models import User, Organization, Membership
from .attachments_models import LeadAttachment, private_lead_storage
from .models import Lead
from .property_photo_models import LeadPropertyPhoto


def image_bytes():
    output = io.BytesIO()
    Image.new("RGB", (700, 350), (54, 105, 163)).save(output, format="JPEG")
    return output.getvalue()


class PropertyPhotoTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.owner = User.objects.create_user(email="photo-owner@example.test", password="StrongPass2026!", email_verified=True)
        cls.rep = User.objects.create_user(email="photo-rep@example.test", password="StrongPass2026!", email_verified=True)
        cls.other = User.objects.create_user(email="photo-other@example.test", password="StrongPass2026!", email_verified=True)
        cls.unverified = User.objects.create_user(email="photo-unverified@example.test", password="StrongPass2026!", email_verified=False)
        cls.org = Organization.objects.create(name="Property Photo East", created_by=cls.owner)
        cls.foreign = Organization.objects.create(name="Property Photo West", created_by=cls.other)
        cls.owner_m = Membership.objects.create(user=cls.owner, organization=cls.org, role="owner")
        cls.rep_m = Membership.objects.create(user=cls.rep, organization=cls.org, role="sales_rep")
        Membership.objects.create(user=cls.other, organization=cls.foreign, role="owner")
        Membership.objects.create(user=cls.unverified, organization=cls.org, role="sales_rep")
        cls.lead = Lead.objects.create(organization=cls.org, created_by=cls.owner, first_name="House",
            last_name="One", phone="5550000044", property_street="321 Maple",
            property_city="Austin", property_state="TX", property_postal_code="78701",
            source="website", service_needed="roof_repair")

    def setUp(self):
        self.directory = tempfile.mkdtemp(prefix="cbr-property-photo-")
        patcher = patch.object(private_lead_storage, "location", self.directory)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.addCleanup(shutil.rmtree, self.directory, ignore_errors=True)
        self.base = f"/api/leads/{self.lead.pk}/property-photo/"

    def as_user(self, user=None, org=None):
        self.client.force_login(user or self.owner)
        return {"HTTP_X_ORGANIZATION_ID": str((org or self.org).pk)}

    def upload(self, *, user=None, lead=None, name="property.jpg", data=None):
        lid = (lead or self.lead).pk
        r = self.client.post(f"/api/leads/{lid}/attachments/",
            {"files": SimpleUploadedFile(name, data if data is not None else image_bytes())},
            **self.as_user(user))
        self.assertEqual(r.status_code, 201, r.content)
        return r.json()["attachments"][0]["id"]

    def select(self, id, *, user=None, org=None):
        return self.client.put(self.base, json.dumps({"attachment_id": str(id)}),
            content_type="application/json", **self.as_user(user, org))

    def test_01_empty_photo_is_explicit(self):
        response = self.client.get(self.base, **self.as_user())
        self.assertEqual(response.status_code, 200)
        self.assertIsNone(response.json()["attachment_id"])
        board = self.client.get("/api/pipeline/board/", **self.as_user()).json()
        self.assertIsNone(board["columns"]["new"][0]["property_photo_attachment_id"])

    def test_02_designated_photo_thumbnail_and_board(self):
        attachment_id = self.upload()
        r = self.select(attachment_id)
        self.assertEqual(r.status_code, 200, r.content)
        self.assertEqual(r.json()["attachment_id"], attachment_id)
        self.assertEqual(LeadPropertyPhoto.objects.count(), 1)
        preview = self.client.get(self.base + "thumbnail/", **self.as_user())
        self.assertEqual(preview.status_code, 200)
        self.assertEqual(preview["Content-Type"], "image/jpeg")
        with Image.open(io.BytesIO(preview.content)) as img:
            self.assertLessEqual(img.width, 360)
            self.assertLessEqual(img.height, 240)
        board = self.client.get("/api/pipeline/board/", **self.as_user()).json()
        self.assertEqual(board["columns"]["new"][0]["property_photo_attachment_id"], attachment_id)
        self.assertNotIn("file_url", str(board))

    def test_03_other_workspace_cannot_view_or_choose(self):
        attachment_id = self.upload()
        self.assertEqual(self.select(attachment_id).status_code, 200)
        self.assertEqual(self.client.get(self.base, **self.as_user(self.other, self.foreign)).status_code, 404)
        self.assertEqual(self.client.get(self.base + "thumbnail/", **self.as_user(self.other, self.foreign)).status_code, 404)
        self.assertEqual(self.select(attachment_id, user=self.other, org=self.foreign).status_code, 404)

    def test_04_unassigned_rep_cannot_view_photo(self):
        attachment_id = self.upload()
        self.select(attachment_id)
        self.assertEqual(self.client.get(self.base + "thumbnail/", **self.as_user(self.rep)).status_code, 404)

    def test_05_non_image_and_wrong_lead_rejected(self):
        fake = self.upload(name="report.pdf", data=b"%PDF-1.4\n%%EOF")
        self.assertEqual(self.select(fake).status_code, 400)
        second = Lead.objects.create(organization=self.org, created_by=self.owner, first_name="House",
            last_name="Two", phone="5550000088", property_street="88 Lane",
            property_city="Austin", property_state="TX", property_postal_code="78701",
            source="website", service_needed="roof_repair")
        image_on_second = self.upload(lead=second)
        self.assertEqual(self.select(image_on_second).status_code, 404)
        self.assertEqual(LeadPropertyPhoto.objects.count(), 0)

    def test_06_reselection_and_removal_retains_private_file(self):
        first = self.upload(name="front.jpg")
        second = self.upload(name="back.jpg")
        self.assertEqual(self.select(first).status_code, 200)
        self.assertEqual(self.select(second).status_code, 200)
        self.assertEqual(LeadPropertyPhoto.objects.count(), 1)
        self.assertEqual(self.client.delete(self.base, **self.as_user()).status_code, 200)
        self.assertFalse(LeadPropertyPhoto.objects.exists())
        self.assertEqual(LeadAttachment.objects.count(), 2)
        self.assertEqual(self.client.get(self.base + "thumbnail/", **self.as_user()).status_code, 404)

    def test_07_archived_lead_is_readonly(self):
        from django.utils import timezone
        image_id = self.upload()
        self.select(image_id)
        self.lead.archived_at = timezone.now()
        self.lead.save(update_fields=["archived_at"])
        self.assertEqual(self.client.get(self.base, **self.as_user()).status_code, 200)
        self.assertEqual(self.client.get(self.base + "thumbnail/", **self.as_user()).status_code, 200)
        self.assertIn(self.select(image_id).status_code, (404, 409))
        self.assertIn(self.client.delete(self.base, **self.as_user()).status_code, (404, 409))

    def test_08_deleting_attachment_clears_designation(self):
        image_id = self.upload()
        self.select(image_id)
        r = self.client.delete(f"/api/leads/{self.lead.pk}/attachments/{image_id}/", **self.as_user())
        self.assertEqual(r.status_code, 200, r.content)
        self.assertFalse(LeadPropertyPhoto.objects.exists())

    def test_09_unverified_user_cannot_set_image(self):
        image_id = self.upload()
        self.lead.assigned_to = Membership.objects.get(user=self.unverified, organization=self.org)
        self.lead.save(update_fields=["assigned_to"])
        self.assertEqual(self.select(image_id, user=self.unverified).status_code, 403)

    def test_10_anonymous_requests_require_authentication(self):
        self.client.logout()
        self.assertEqual(self.client.get(self.base, HTTP_X_ORGANIZATION_ID=str(self.org.pk)).status_code, 401)
        self.assertEqual(self.client.get(self.base + "thumbnail/", HTTP_X_ORGANIZATION_ID=str(self.org.pk)).status_code, 401)
