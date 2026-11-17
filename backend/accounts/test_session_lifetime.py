"""Tests for accounts.session_lifetime.SessionLifetimeMiddleware.

Run: python manage.py test accounts.test_session_lifetime
"""
import json
from datetime import timedelta

from django.core.cache import cache
from django.test import Client, TestCase, override_settings
from django.utils import timezone

from .models import User
from .session_lifetime import SESSION_LAST_ACTIVITY, SESSION_STARTED


@override_settings(
    CBR_AUTH_THROTTLE_ENABLED=False,
    CBR_SESSION_IDLE_SECONDS=1800,
    CBR_SESSION_MAX_SECONDS=43200,
    CBR_SESSION_TOUCH_SECONDS=60,
)
class SessionLifetimeTests(TestCase):
    def setUp(self):
        cache.clear()
        self.user = User.objects.create_user(
            email="session-test@example.com",
            password="SessionTestPass2026!",
            first_name="Session",
        )
        self.client = Client()

    def tearDown(self):
        cache.clear()

    def login(self, client=None):
        return (client or self.client).post(
            "/api/auth/login/",
            data=json.dumps({
                "email": self.user.email,
                "password": "SessionTestPass2026!",
            }),
            content_type="application/json",
        )

    def prepare(self):
        self.assertEqual(self.login().status_code, 200)
        self.assertEqual(self.client.get("/api/auth/me/").status_code, 200)

    def rewrite_timestamps(self, *, started_delta=0, activity_delta=0):
        session = self.client.session
        now = timezone.now().timestamp()
        session[SESSION_STARTED] = now - started_delta
        session[SESSION_LAST_ACTIVITY] = now - activity_delta
        session.save()

    def test_new_login_stamps_session_immediately(self):
        self.assertEqual(self.login().status_code, 200)
        session = self.client.session
        self.assertIn(SESSION_STARTED, session)
        self.assertIn(SESSION_LAST_ACTIVITY, session)
        self.assertAlmostEqual(
            session[SESSION_STARTED], session[SESSION_LAST_ACTIVITY], delta=2
        )

    def test_idle_session_expires_after_thirty_minutes(self):
        self.prepare()
        self.rewrite_timestamps(started_delta=1801, activity_delta=1801)
        self.assertEqual(self.client.get("/api/auth/me/").status_code, 401)
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_idle_session_still_works_just_before_limit(self):
        self.prepare()
        self.rewrite_timestamps(started_delta=1790, activity_delta=1790)
        self.assertEqual(self.client.get("/api/auth/me/").status_code, 200)

    def test_absolute_limit_expires_despite_recent_activity(self):
        self.prepare()
        self.rewrite_timestamps(started_delta=43201, activity_delta=1)
        self.assertEqual(self.client.get("/api/auth/me/").status_code, 401)
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_meaningful_request_refreshes_idle_timestamp_only(self):
        self.prepare()
        self.rewrite_timestamps(started_delta=400, activity_delta=200)
        old_started = self.client.session[SESSION_STARTED]
        old_activity = self.client.session[SESSION_LAST_ACTIVITY]
        self.assertEqual(self.client.get("/api/auth/profile/").status_code, 200)
        session = self.client.session
        self.assertEqual(session[SESSION_STARTED], old_started)
        self.assertGreater(session[SESSION_LAST_ACTIVITY], old_activity)

    def test_passive_me_request_does_not_refresh_activity(self):
        self.prepare()
        self.rewrite_timestamps(started_delta=400, activity_delta=200)
        old_activity = self.client.session[SESSION_LAST_ACTIVITY]
        self.assertEqual(self.client.get("/api/auth/me/").status_code, 200)
        self.assertEqual(self.client.session[SESSION_LAST_ACTIVITY], old_activity)

    def test_anonymous_user_has_no_session_timestamps(self):
        self.assertEqual(self.client.get("/api/auth/csrf/").status_code, 200)
        self.assertNotIn(SESSION_STARTED, self.client.session)
        self.assertEqual(self.client.get("/api/auth/me/").status_code, 401)

    def test_expired_session_can_sign_in_again(self):
        self.prepare()
        self.rewrite_timestamps(started_delta=1801, activity_delta=1801)
        self.assertEqual(self.login().status_code, 200)
        self.assertEqual(self.client.get("/api/auth/me/").status_code, 200)

    def test_logout_removes_authentication(self):
        self.prepare()
        response = self.client.post(
            "/api/auth/logout/", data="{}", content_type="application/json"
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(self.client.get("/api/auth/me/").status_code, 401)
        self.assertNotIn(SESSION_STARTED, self.client.session)

    def test_password_change_keeps_this_session_and_revokes_another(self):
        other = Client()
        self.prepare()
        self.assertEqual(self.login(other).status_code, 200)
        response = self.client.post(
            "/api/auth/password/change/",
            data=json.dumps({
                "current_password": "SessionTestPass2026!",
                "new_password": "ChangedSessionPass2026!",
                "confirm_password": "ChangedSessionPass2026!",
            }),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(self.client.get("/api/auth/me/").status_code, 200)
        self.assertEqual(other.get("/api/auth/me/").status_code, 401)
