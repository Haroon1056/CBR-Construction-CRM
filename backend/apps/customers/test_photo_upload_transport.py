"""Module 4B photo transport/error regressions (safe private photo storage)."""
from io import BytesIO
import tempfile
from unittest.mock import patch

from PIL import Image
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase

from accounts.models import Membership, Organization, User
from .models import Customer, CustomerProperty, private_customer_storage


class CustomerPhotoTransportTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user(
            email="photo-transport@example.com", password="TestPass#123", email_verified=True
        )
        cls.org = Organization.objects.create(name="Photo Transport Tests", created_by=cls.user)
        Membership.objects.create(organization=cls.org, user=cls.user, role="owner")
        cls.customer = Customer.objects.create(
            organization=cls.org, created_by=cls.user,
            first_name="Image", last_name="Tester", phone="5550100999",
            phone_digits="5550100999", email="image-tester@example.com",
            email_key="image-tester@example.com",
        )
        cls.prop = CustomerProperty.objects.create(
            customer=cls.customer, street="12 Test Street", city="Austin",
            state="TX", postal_code="78701", is_primary=True,
        )

    def setUp(self):
        self.client.force_login(self.user)
        self.url = f"/api/customers/{self.customer.pk}/properties/{self.prop.pk}/photo/"
        self.headers = {"HTTP_X_ORGANIZATION_ID": str(self.org.pk)}
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        override = patch.object(private_customer_storage, "location", temp.name)
        override.start()
        self.addCleanup(override.stop)

    def image(self, color="blue", *, fmt="PNG", mime="image/png"):
        stream = BytesIO()
        Image.new("RGB", (80, 64), color).save(stream, format=fmt)
        extension = "jpg" if fmt == "JPEG" else "png"
        return SimpleUploadedFile(f"house.{extension}", stream.getvalue(), content_type=mime)

    def test_missing_file_reports_missing_not_oversized(self):
        response = self.client.post(self.url, {}, **self.headers)
        self.assertEqual(response.status_code, 400)
        self.assertIn("No photo file received", response.json()["detail"])

    def test_json_transport_explicitly_rejected(self):
        response = self.client.post(self.url, '{"file":"not-a-file"}', content_type="application/json", **self.headers)
        self.assertEqual(response.status_code, 415)
        self.assertIn("multipart/form-data", response.json()["detail"])

    def test_empty_file_reports_empty_file(self):
        file = SimpleUploadedFile("empty.png", b"", content_type="image/png")
        response = self.client.post(self.url, {"file": file}, **self.headers)
        self.assertEqual(response.status_code, 400)
        self.assertIn("empty", response.json()["detail"].lower())

    def test_oversized_photo_reports_size_limit(self):
        file = SimpleUploadedFile("large.png", b"a" * (5 * 1024 * 1024 + 1), content_type="image/png")
        response = self.client.post(self.url, {"file": file}, **self.headers)
        self.assertEqual(response.status_code, 400)
        self.assertIn("exceeds the 5 MB", response.json()["detail"])

    def test_valid_photo_upload_and_private_thumbnail(self):
        uploaded = self.client.post(self.url, {"file": self.image()}, **self.headers)
        self.assertEqual(uploaded.status_code, 200, uploaded.content)
        self.assertTrue(uploaded.json()["property"]["has_photo"])
        response = self.client.get(self.url, **self.headers)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "image/jpeg")
        self.assertIn("private", response["Cache-Control"])
        self.assertIn("no-store", response["Cache-Control"])

    def test_replacement_photo_replaces_image_without_new_customer(self):
        first = self.client.post(self.url, {"file": self.image("red")}, **self.headers)
        self.assertEqual(first.status_code, 200, first.content)
        first_data = self.client.get(self.url, **self.headers).content
        second = self.client.post(self.url, {"file": self.image("green")}, **self.headers)
        self.assertEqual(second.status_code, 200, second.content)
        second_data = self.client.get(self.url, **self.headers).content
        self.assertNotEqual(first_data, second_data)
        self.assertEqual(Customer.objects.filter(pk=self.customer.pk).count(), 1)
        self.assertEqual(CustomerProperty.objects.filter(pk=self.prop.pk).count(), 1)
