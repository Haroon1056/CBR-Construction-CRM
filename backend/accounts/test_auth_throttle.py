"""Tests for Module 0.7B. Requires middleware enabled in config/settings.py."""
import json
from unittest.mock import patch

from django.core.cache import cache
from django.test import Client, TestCase, override_settings

from .models import User


@override_settings(CBR_AUTH_THROTTLE_ENABLED=True)
class AuthenticationThrottleTests(TestCase):
    def setUp(self):
        cache.clear()
        self.client = Client(REMOTE_ADDR="198.51.100.10")
        self.user = User.objects.create_user(
            email="throttle-user@example.com",
            password="ThrottledPassword2026!",
            first_name="Throttle",
        )

    def tearDown(self):
        cache.clear()

    def post(self, url, data, *, client=None):
        return (client or self.client).post(
            url, data=json.dumps(data), content_type="application/json"
        )

    def test_password_login_blocks_after_six_failures_for_email_and_ip(self):
        for _ in range(6):
            r = self.post("/api/auth/login/", {
                "email": "throttle-user@example.com", "password": "not-correct"
            })
            self.assertEqual(r.status_code, 401)
        r = self.post("/api/auth/login/", {
            "email": "throttle-user@example.com",
            "password": "ThrottledPassword2026!",
        })
        self.assertEqual(r.status_code, 429)
        self.assertIn("Retry-After", r)
        self.assertEqual(self.client.get("/api/auth/me/").status_code, 401)

    def test_valid_login_before_limit_still_works(self):
        self.assertEqual(self.post("/api/auth/login/", {
            "email": "throttle-user@example.com", "password": "bad"
        }).status_code, 401)
        self.assertEqual(self.post("/api/auth/login/", {
            "email": "throttle-user@example.com",
            "password": "ThrottledPassword2026!",
        }).status_code, 200)
        self.assertEqual(self.client.get("/api/auth/me/").status_code, 200)

    def test_failures_of_one_email_do_not_block_other_emails(self):
        second = User.objects.create_user(
            email="second-throttle@example.com", password="OtherPassword2026!"
        )
        self.assertTrue(second.pk)
        for _ in range(6):
            self.post("/api/auth/login/", {
                "email": "throttle-user@example.com", "password": "wrong"
            })
        r = self.post("/api/auth/login/", {
            "email": "second-throttle@example.com", "password": "OtherPassword2026!"
        })
        self.assertEqual(r.status_code, 200)

    def test_forwarded_for_does_not_bypass_limit(self):
        for i in range(6):
            spoofed = Client(REMOTE_ADDR="198.51.100.10", HTTP_X_FORWARDED_FOR=f"203.0.113.{i + 1}")
            self.assertEqual(self.post("/api/auth/login/", {
                "email": "throttle-user@example.com", "password": "wrong"
            }, client=spoofed).status_code, 401)
        fresh_header = Client(REMOTE_ADDR="198.51.100.10", HTTP_X_FORWARDED_FOR="1.2.3.4")
        self.assertEqual(self.post("/api/auth/login/", {
            "email": "throttle-user@example.com", "password": "wrong"
        }, client=fresh_header).status_code, 429)

    def test_another_ip_is_not_locked_by_ip_plus_email_limit(self):
        for _ in range(6):
            self.post("/api/auth/login/", {
                "email": "throttle-user@example.com", "password": "wrong"
            })
        other_ip = Client(REMOTE_ADDR="198.51.100.88")
        self.assertEqual(self.post("/api/auth/login/", {
            "email": "throttle-user@example.com", "password": "ThrottledPassword2026!"
        }, client=other_ip).status_code, 200)

    @override_settings(GOOGLE_CLIENT_ID="test-google-client")
    @patch("accounts.views.id_token.verify_oauth2_token", side_effect=ValueError("Bad token"))
    def test_google_failed_credentials_are_rate_limited(self, mocked_verify):
        for _ in range(12):
            r = self.post("/api/auth/google/", {"credential": "bad-token"})
            self.assertEqual(r.status_code, 401)
        r = self.post("/api/auth/google/", {"credential": "bad-token"})
        self.assertEqual(r.status_code, 429)
        self.assertEqual(mocked_verify.call_count, 12)

    def test_reset_email_ip_budget_preserves_generic_response(self):
        for i in range(30):
            r = self.post("/api/auth/password/forgot/", {"email": f"missing{i}@example.com"})
            self.assertEqual(r.status_code, 200)
        r = self.post("/api/auth/password/forgot/", {"email": "missing30@example.com"})
        self.assertEqual(r.status_code, 429)
        another = Client(REMOTE_ADDR="198.51.100.99")
        self.assertEqual(self.post("/api/auth/password/forgot/", {
            "email": "missing30@example.com"
        }, client=another).status_code, 200)

    def test_invalid_reset_tokens_are_rate_limited(self):
        payload = {"uid": "bad", "token": "bad", "new_password": "New2026Password!", "confirm_password": "New2026Password!"}
        for _ in range(10):
            self.assertEqual(self.post("/api/auth/password/reset/", payload).status_code, 400)
        self.assertEqual(self.post("/api/auth/password/reset/", payload).status_code, 429)

    def test_non_auth_apis_are_not_blocked(self):
        for _ in range(6):
            self.post("/api/auth/login/", {"email": "throttle-user@example.com", "password": "wrong"})
        self.client.force_login(self.user)
        self.assertEqual(self.client.get("/api/auth/me/").status_code, 200)
        self.assertEqual(self.post("/api/auth/logout/", {}).status_code, 200)

    def test_throttle_can_be_disabled_explicitly_for_emergency_diagnostics(self):
        with override_settings(CBR_AUTH_THROTTLE_ENABLED=False):
            for _ in range(8):
                self.assertEqual(self.post("/api/auth/login/", {
                    "email": "throttle-user@example.com", "password": "wrong"
                }).status_code, 401)
