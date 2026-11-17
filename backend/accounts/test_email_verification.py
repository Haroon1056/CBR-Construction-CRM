"""Isolated regression tests for email verification."""
from django.contrib.auth import get_user_model
from django.core import mail
from django.core.cache import cache
from django.test import TestCase, override_settings

from .email_verification import make_verification_token


@override_settings(
    EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend",
    FRONTEND_URL="http://127.0.0.1:5173",
    CBR_EMAIL_VERIFICATION_TIMEOUT=172800,
)
class EmailVerificationTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.user = User.objects.create_user(
            email="verify@example.com",
            password="SafePassword2026!",
            first_name="Sam",
            email_verified=False,
        )
        self.client.force_login(self.user)
        cache.delete(f"cbr:email-resend:{self.user.pk}")

    def tearDown(self):
        cache.delete(f"cbr:email-resend:{self.user.pk}")

    def test_resend_sends_a_link_without_returning_token_in_json(self):
        response = self.client.post("/api/auth/email/resend/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn("/verify-email?token=", mail.outbox[0].body)
        self.assertNotIn("token", response.json())

    def test_link_verifies_and_cannot_be_reused(self):
        token = make_verification_token(self.user)
        response = self.client.post(
            "/api/auth/email/verify/", {"token": token}, content_type="application/json"
        )
        self.assertEqual(response.status_code, 200)
        self.user.refresh_from_db()
        self.assertTrue(self.user.email_verified)
        again = self.client.post(
            "/api/auth/email/verify/", {"token": token}, content_type="application/json"
        )
        self.assertEqual(again.status_code, 400)

    def test_invalid_token_is_rejected(self):
        response = self.client.post(
            "/api/auth/email/verify/", {"token": "bad-token"}, content_type="application/json"
        )
        self.assertEqual(response.status_code, 400)
        self.user.refresh_from_db()
        self.assertFalse(self.user.email_verified)

    def test_second_resend_is_rate_limited(self):
        self.assertEqual(self.client.post("/api/auth/email/resend/").status_code, 200)
        self.assertEqual(self.client.post("/api/auth/email/resend/").status_code, 429)
        self.assertEqual(len(mail.outbox), 1)

    def test_resend_requires_authentication(self):
        self.client.logout()
        response = self.client.post("/api/auth/email/resend/")
        self.assertEqual(response.status_code, 401)

    def test_password_change_invalidates_link(self):
        token = make_verification_token(self.user)
        self.user.set_password("DifferentPassword2026!")
        self.user.save(update_fields=["password"])
        response = self.client.post(
            "/api/auth/email/verify/", {"token": token}, content_type="application/json"
        )
        self.assertEqual(response.status_code, 400)

    @override_settings(CBR_EMAIL_VERIFICATION_TIMEOUT=-1)
    def test_expired_link_is_rejected(self):
        token = make_verification_token(self.user)
        response = self.client.post(
            "/api/auth/email/verify/", {"token": token}, content_type="application/json"
        )
        self.assertEqual(response.status_code, 400)
