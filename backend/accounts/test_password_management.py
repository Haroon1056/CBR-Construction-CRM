"""Run: python manage.py test accounts.test_password_management"""
import json
from datetime import datetime, timedelta
from unittest.mock import patch
from urllib.parse import parse_qs, urlparse

from django.contrib.auth.tokens import default_token_generator
from django.core import mail
from django.core.cache import cache
from django.test import TestCase, override_settings

from .models import User


@override_settings(
    EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend",
    FRONTEND_URL="http://127.0.0.1:5173",
    PASSWORD_RESET_TIMEOUT=1800,
)
class PasswordManagementTests(TestCase):
    def setUp(self):
        cache.clear()
        self.user = User.objects.create_user(
            email="owner@example.com",
            password="OriginalSecure2026!",
            first_name="Owner",
        )

    def post_json(self, path, payload):
        return self.client.post(
            path, json.dumps(payload), content_type="application/json"
        )

    def link_parts(self):
        response = self.post_json(
            "/api/auth/password/forgot/", {"email": "owner@example.com"}
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(mail.outbox), 1)
        reset_url = mail.outbox[0].body.split("http://127.0.0.1:5173/reset-password?", 1)[1].split()[0]
        query = parse_qs(urlparse("https://example.com/reset-password?" + reset_url).query)
        return query["uid"][0], query["token"][0]

    def test_known_address_receives_reset_link(self):
        uid, token = self.link_parts()
        self.assertTrue(uid)
        self.assertTrue(token)
        self.assertIn("Reset your CBR Construction password", mail.outbox[0].subject)

    def test_unknown_address_does_not_disclose_account(self):
        response = self.post_json(
            "/api/auth/password/forgot/", {"email": "unknown@example.com"}
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(mail.outbox), 0)

    def test_password_reset_invalidates_old_password_and_token(self):
        uid, token = self.link_parts()
        payload = {
            "uid": uid, "token": token,
            "new_password": "ReplacementSecure2026!",
            "confirm_password": "ReplacementSecure2026!",
        }
        response = self.post_json("/api/auth/password/reset/", payload)
        self.assertEqual(response.status_code, 200)
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password("ReplacementSecure2026!"))
        self.assertFalse(self.user.check_password("OriginalSecure2026!"))
        self.assertEqual(self.post_json("/api/auth/password/reset/", payload).status_code, 400)

    def test_expired_token_is_rejected(self):
        uid, token = self.link_parts()
        with patch.object(
            default_token_generator,
            "_now",
            return_value=datetime.now() + timedelta(minutes=35),
        ):
            response = self.post_json(
                "/api/auth/password/reset/",
                {"uid": uid, "token": token,
                 "new_password": "ReplacementSecure2026!",
                 "confirm_password": "ReplacementSecure2026!"},
            )
        self.assertEqual(response.status_code, 400)

    def test_invalid_password_and_mismatched_confirmation(self):
        uid, token = self.link_parts()
        response = self.post_json(
            "/api/auth/password/reset/",
            {"uid": uid, "token": token,
             "new_password": "abc", "confirm_password": "abc"},
        )
        self.assertEqual(response.status_code, 400)
        response = self.post_json(
            "/api/auth/password/reset/",
            {"uid": uid, "token": token,
             "new_password": "ReplacementSecure2026!", "confirm_password": "wrong"},
        )
        self.assertEqual(response.status_code, 400)

    def test_rate_limit_does_not_disclose_existence(self):
        first = self.post_json("/api/auth/password/forgot/", {"email": "owner@example.com"})
        second = self.post_json("/api/auth/password/forgot/", {"email": "owner@example.com"})
        self.assertEqual(first.status_code, 200)
        self.assertEqual(second.status_code, 200)
        self.assertEqual(first.json(), second.json())
        self.assertEqual(len(mail.outbox), 1)

    def test_google_only_account_cannot_receive_password_reset(self):
        google_user = User.objects.create_user(
            email="google@example.com", password=None,
            google_subject="google-test-subject", email_verified=True,
        )
        self.assertFalse(google_user.has_usable_password())
        response = self.post_json(
            "/api/auth/password/forgot/", {"email": "google@example.com"}
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(mail.outbox), 0)

    def test_change_password_rejects_wrong_current_password(self):
        self.client.force_login(self.user)
        response = self.post_json(
            "/api/auth/password/change/",
            {"current_password": "wrong", "new_password": "ReplacementSecure2026!",
             "confirm_password": "ReplacementSecure2026!"},
        )
        self.assertEqual(response.status_code, 403)
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password("OriginalSecure2026!"))

    def test_change_password_keeps_current_session(self):
        self.client.force_login(self.user)
        response = self.post_json(
            "/api/auth/password/change/",
            {"current_password": "OriginalSecure2026!",
             "new_password": "ReplacementSecure2026!",
             "confirm_password": "ReplacementSecure2026!"},
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(self.client.get("/api/auth/me/").status_code, 200)
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password("ReplacementSecure2026!"))

    def test_change_password_requires_authentication(self):
        response = self.post_json(
            "/api/auth/password/change/",
            {"current_password": "OriginalSecure2026!",
             "new_password": "ReplacementSecure2026!",
             "confirm_password": "ReplacementSecure2026!"},
        )
        self.assertEqual(response.status_code, 401)

    def test_malformed_reset_token_returns_bad_request(self):
        response = self.post_json(
            "/api/auth/password/reset/",
            {"uid": "not-a-uuid", "token": "invalid",
             "new_password": "ReplacementSecure2026!",
             "confirm_password": "ReplacementSecure2026!"},
        )
        self.assertEqual(response.status_code, 400)
