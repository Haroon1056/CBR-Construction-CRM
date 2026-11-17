"""Module 0 photo tests — run with python manage.py test accounts."""
import tempfile
from io import BytesIO

from django.test import Client, TransactionTestCase, override_settings
from PIL import Image

from .models import User


def test_photo():
    image = Image.new("RGB", (128, 128), color="blue")
    buffer = BytesIO()
    image.save(buffer, format="JPEG")
    return buffer.getvalue()


class AvatarTests(TransactionTestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.settings_override = override_settings(MEDIA_ROOT=self.directory.name)
        self.settings_override.enable()
        self.user = User.objects.create_user(
            email="avatar-test@example.com", password="DemoPassword2026!"
        )
        self.client.force_login(self.user)

    def tearDown(self):
        self.settings_override.disable()
        self.directory.cleanup()

    
    def test_authenticated_upload_and_read(self):
        from django.core.files.uploadedfile import SimpleUploadedFile

        response = self.client.post(
            "/api/auth/avatar/",
            {
                "avatar": SimpleUploadedFile(
                    "headshot.jpg",
                    test_photo(),
                    content_type="image/jpeg",
                )
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertIn(
            "/api/auth/avatar/",
            response.json()["avatar_url"],
        )

        # FileResponse holds an open image file.
        # Close it explicitly before Windows removes
        # the temporary test directory.
        photo_response = self.client.get("/api/auth/avatar/")

        try:
            self.assertEqual(photo_response.status_code, 200)
            self.assertEqual(
                photo_response["Content-Type"],
                "image/jpeg",
            )

            image_content = b"".join(
                photo_response.streaming_content
            )
            self.assertGreater(len(image_content), 0)

        finally:
            photo_response.close()

        self.user.refresh_from_db()

        self.assertTrue(
            self.user.avatar.name.startswith("avatars/")
        )


    def test_delete_photo(self):
        from django.core.files.uploadedfile import SimpleUploadedFile

        self.client.post(
            "/api/auth/avatar/",
            {"avatar": SimpleUploadedFile("pic.jpg", test_photo(), content_type="image/jpeg")},
        )
        response = self.client.delete("/api/auth/avatar/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(self.client.get("/api/auth/avatar/").status_code, 404)

    def test_anonymous_user_cannot_read_or_upload(self):
        anonymous = Client()
        self.assertEqual(anonymous.get("/api/auth/avatar/").status_code, 401)
        self.assertEqual(anonymous.post("/api/auth/avatar/").status_code, 401)

    def test_invalid_photo_is_rejected(self):
        from django.core.files.uploadedfile import SimpleUploadedFile

        response = self.client.post(
            "/api/auth/avatar/",
            {"avatar": SimpleUploadedFile("fake.jpg", b"not an image", content_type="image/jpeg")},
        )
        self.assertEqual(response.status_code, 400)
        self.user.refresh_from_db()
        self.assertFalse(self.user.avatar)
