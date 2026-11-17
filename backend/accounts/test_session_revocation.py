"""Focused security tests for per-user session revocation.

Run: python manage.py test accounts.test_session_revocation
"""

import json

from django.test import Client, TestCase, override_settings
from django.utils import timezone

from .models import User
from .session_lifetime import SESSION_STARTED
from .session_revocation import SESSION_GENERATION_KEY


@override_settings(CBR_AUTH_THROTTLE_ENABLED=False)
class SessionRevocationTests(TestCase):
    def setUp(self):
        self.person = User.objects.create_user(
            email="revocation@example.test",
            password="ComplexPassword-2026!",
            first_name="Session",
        )
        self.other = User.objects.create_user(
            email="unrelated@example.test",
            password="AnotherComplexPassword-2026!",
            first_name="Other",
        )
        self.owner = Client()
        self.device = Client()

    def sign_in(self, client, *, other_user=False):
        user = self.other if other_user else self.person
        pw = "AnotherComplexPassword-2026!" if other_user else "ComplexPassword-2026!"
        response = client.post(
            "/api/auth/login/",
            data=json.dumps({"email": user.email, "password": pw}),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 200, response.content)

    def revoke(self, client=None):
        return (client or self.owner).post(
            "/api/auth/sessions/revoke-others/",
            data="{}", content_type="application/json",
        )

    def test_anonymous_cannot_revoke(self):
        self.assertEqual(self.revoke().status_code, 401)
        self.assertEqual(User.objects.get(pk=self.person.pk).session_generation, 0)

    def test_get_is_not_allowed(self):
        self.sign_in(self.owner)
        self.assertEqual(self.owner.get("/api/auth/sessions/revoke-others/").status_code, 405)

    def test_login_stamps_generation(self):
        self.sign_in(self.owner)
        self.assertEqual(self.owner.session[SESSION_GENERATION_KEY], 0)

    def test_revoke_other_session_preserves_current(self):
        self.sign_in(self.owner)
        self.sign_in(self.device)
        self.assertEqual(self.revoke().status_code, 200)
        self.assertEqual(self.owner.get("/api/auth/me/").status_code, 200)
        self.assertEqual(self.device.get("/api/auth/me/").status_code, 401)
        self.assertEqual(User.objects.get(pk=self.person.pk).session_generation, 1)

    def test_revoke_does_not_change_unrelated_account(self):
        unrelated = Client()
        self.sign_in(self.owner)
        self.sign_in(unrelated, other_user=True)
        self.assertEqual(self.revoke().status_code, 200)
        self.assertEqual(unrelated.get("/api/auth/me/").status_code, 200)

    def test_revoked_cookie_cannot_adopt_new_generation(self):
        self.sign_in(self.owner)
        self.sign_in(self.device)
        session = self.device.session
        session.pop(SESSION_GENERATION_KEY, None)
        session.save()  # Simulates a session established before deployment.
        self.assertEqual(self.revoke().status_code, 200)
        self.assertEqual(self.device.get("/api/auth/me/").status_code, 401)

    def test_legacy_session_can_be_upgraded_before_first_revocation(self):
        self.sign_in(self.owner)
        session = self.owner.session
        session.pop(SESSION_GENERATION_KEY, None)
        session.save()
        self.assertEqual(self.owner.get("/api/auth/me/").status_code, 200)
        self.assertEqual(self.owner.session[SESSION_GENERATION_KEY], 0)

    def test_second_revoke_increments_again(self):
        self.sign_in(self.owner)
        self.assertEqual(self.revoke().status_code, 200)
        self.assertEqual(self.revoke().status_code, 200)
        self.assertEqual(User.objects.get(pk=self.person.pk).session_generation, 2)
        self.assertEqual(self.owner.get("/api/auth/me/").status_code, 200)

    def test_recent_sign_in_required(self):
        self.sign_in(self.owner)
        session = self.owner.session
        session[SESSION_STARTED] = timezone.now().timestamp() - 400
        session.save()
        self.assertEqual(self.revoke().status_code, 403)
        self.assertEqual(User.objects.get(pk=self.person.pk).session_generation, 0)

    def test_signed_in_again_after_revocation(self):
        self.sign_in(self.owner)
        self.sign_in(self.device)
        self.assertEqual(self.revoke().status_code, 200)
        self.assertEqual(self.device.get("/api/auth/me/").status_code, 401)
        self.sign_in(self.device)
        self.assertEqual(self.device.session[SESSION_GENERATION_KEY], 1)
        self.assertEqual(self.device.get("/api/auth/me/").status_code, 200)

    def test_google_only_user_does_not_require_password(self):
        google_user = User.objects.create_user(
            email="google-session@example.test", password=None,
            first_name="Google", google_subject="google-session-subject",
        )
        self.device.force_login(google_user)
        self.assertEqual(self.device.get("/api/auth/me/").status_code, 200)
        self.assertEqual(self.revoke(self.device).status_code, 200)
        self.assertEqual(self.device.get("/api/auth/me/").status_code, 200)

    def test_csrf_enforced(self):
        strict = Client(enforce_csrf_checks=True)
        strict.get("/api/auth/csrf/")
        token = strict.cookies["csrftoken"].value
        response = strict.post(
            "/api/auth/login/",
            data=json.dumps({"email": self.person.email, "password": "ComplexPassword-2026!"}),
            content_type="application/json", HTTP_X_CSRFTOKEN=token,
        )
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(self.revoke(strict).status_code, 403)
        # Django rotates CSRF token when login succeeds.
        fresh_token = strict.cookies["csrftoken"].value
        self.assertEqual(
            strict.post("/api/auth/sessions/revoke-others/", "{}",
                        content_type="application/json", HTTP_X_CSRFTOKEN=fresh_token).status_code,
            200,
        )
