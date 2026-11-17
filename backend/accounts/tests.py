
import json
from unittest.mock import patch

from django.test import Client, TestCase, override_settings

from .models import Membership, Organization, User


class AuthenticationTests(TestCase):
    def post_json(self, url, payload):
        return self.client.post(
            url,
            data=json.dumps(payload),
            content_type="application/json",
        )

    def register_user(self):
        return self.post_json(
            "/api/auth/register/",
            {
                "first_name": "John",
                "last_name": "Smith",
                "company_name": "CBR Test Roofing",
                "email": "john@example.com",
                "password": "SecureTestPassword2026!",
                "confirm_password": "SecureTestPassword2026!",
            },
        )

    def test_registration_creates_user_and_company(self):
        response = self.register_user()

        self.assertEqual(response.status_code, 201)
        self.assertEqual(User.objects.count(), 1)
        self.assertEqual(Organization.objects.count(), 1)
        self.assertEqual(Membership.objects.count(), 1)

        membership = Membership.objects.get()
        self.assertEqual(membership.role, Membership.Role.OWNER)
        self.assertEqual(
            membership.organization.name,
            "CBR Test Roofing",
        )

    def test_registration_creates_authenticated_session(self):
        self.register_user()

        response = self.client.get("/api/auth/me/")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.json()["user"]["email"],
            "john@example.com",
        )

    def test_login_and_logout(self):
        self.register_user()

        self.post_json("/api/auth/logout/", {})

        unauthorized = self.client.get("/api/auth/me/")
        self.assertEqual(unauthorized.status_code, 401)

        login_response = self.post_json(
            "/api/auth/login/",
            {
                "email": "john@example.com",
                "password": "SecureTestPassword2026!",
            },
        )

        self.assertEqual(login_response.status_code, 200)

        logout_response = self.post_json(
            "/api/auth/logout/",
            {},
        )

        self.assertEqual(logout_response.status_code, 200)
        self.assertEqual(
            self.client.get("/api/auth/me/").status_code,
            401,
        )

    def test_invalid_password_is_rejected(self):
        self.register_user()

        self.post_json("/api/auth/logout/", {})

        response = self.post_json(
            "/api/auth/login/",
            {
                "email": "john@example.com",
                "password": "incorrect-password",
            },
        )

        self.assertEqual(response.status_code, 401)

    def test_duplicate_email_is_rejected(self):
        self.register_user()

        response = self.register_user()

        self.assertEqual(response.status_code, 409)
        self.assertEqual(User.objects.count(), 1)

    def test_csrf_protection(self):
        client = Client(enforce_csrf_checks=True)

        response = client.post(
            "/api/auth/logout/",
            data=json.dumps({}),
            content_type="application/json",
        )

        self.assertEqual(response.status_code, 403)

        csrf_response = client.get("/api/auth/csrf/")
        self.assertEqual(csrf_response.status_code, 200)
        self.assertIn("csrftoken", client.cookies)

    @override_settings(GOOGLE_CLIENT_ID="test-client-id")
    @patch("accounts.views.id_token.verify_oauth2_token")
    def test_google_registration(self, verify_token):
        verify_token.return_value = {
            "sub": "unique-google-subject-123",
            "email": "googleuser@gmail.com",
            "email_verified": True,
            "given_name": "Google",
            "family_name": "User",
        }

        response = self.post_json(
            "/api/auth/google/",
            {"credential": "mock-google-credential"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertTrue(
            User.objects.filter(
                google_subject="unique-google-subject-123"
            ).exists()
        )
        self.assertEqual(Organization.objects.count(), 1)

    @override_settings(GOOGLE_CLIENT_ID="test-client-id")
    @patch("accounts.views.id_token.verify_oauth2_token")
    def test_google_rejects_existing_password_account(self, verify_token):
        self.register_user()

        verify_token.return_value = {
            "sub": "different-google-subject",
            "email": "john@example.com",
            "email_verified": True,
        }

        response = self.post_json(
            "/api/auth/google/",
            {"credential": "mock-google-credential"},
        )

        self.assertEqual(response.status_code, 409)
        self.assertEqual(User.objects.count(), 1)

    
    @override_settings(GOOGLE_CLIENT_ID="test-client-id")
    @patch("accounts.views.id_token.verify_oauth2_token")
    def test_existing_user_can_link_google(self, verify_token):
        self.register_user()

        verify_token.return_value = {
            "sub": "linked-google-subject-123",
            "email": "john@example.com",
            "email_verified": True,
        }

        response = self.post_json(
            "/api/auth/google/link/",
            {
                "credential": "mock-google-credential",
                "password": "SecureTestPassword2026!",
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertTrue(
            response.json()["user"]["google_connected"]
        )

        user = User.objects.get(email="john@example.com")
        self.assertEqual(
            user.google_subject,
            "linked-google-subject-123",
        )

        self.post_json("/api/auth/logout/", {})

        google_login_response = self.post_json(
            "/api/auth/google/",
            {"credential": "mock-google-credential"},
        )

        self.assertEqual(google_login_response.status_code, 200)
        self.assertEqual(User.objects.count(), 1)
        self.assertEqual(Organization.objects.count(), 1)

    @override_settings(GOOGLE_CLIENT_ID="test-client-id")
    @patch("accounts.views.id_token.verify_oauth2_token")
    def test_google_link_requires_correct_password(self, verify_token):
        self.register_user()

        verify_token.return_value = {
            "sub": "another-google-subject",
            "email": "john@example.com",
            "email_verified": True,
        }

        response = self.post_json(
            "/api/auth/google/link/",
            {
                "credential": "mock-google-credential",
                "password": "wrong-password",
            },
        )

        self.assertEqual(response.status_code, 403)

        user = User.objects.get(email="john@example.com")
        self.assertIsNone(user.google_subject)



class AccountSettingsTests(TestCase):
    def setUp(self):
        self.owner = User.objects.create_user(
            email="owner@example.com",
            password="TestPassword2026!",
            first_name="John",
            last_name="Smith",
        )

        self.company = Organization.objects.create(
            name="CBR Test Construction",
            created_by=self.owner,
        )

        Membership.objects.create(
            user=self.owner,
            organization=self.company,
            role=Membership.Role.OWNER,
        )

        self.client.force_login(self.owner)

    def patch_json(self, url, data):
        return self.client.patch(
            url,
            data=json.dumps(data),
            content_type="application/json",
        )

    def test_profile_update_persists(self):
        response = self.patch_json(
            "/api/auth/profile/",
            {
                "first_name": "Michael",
                "last_name": "Johnson",
                "phone": "+15551234567",
            },
        )

        self.assertEqual(response.status_code, 200)

        self.owner.refresh_from_db()

        self.assertEqual(self.owner.first_name, "Michael")
        self.assertEqual(self.owner.phone, "+15551234567")

    def test_account_email_cannot_be_changed(self):
        response = self.patch_json(
            "/api/auth/profile/",
            {"email": "changed@example.com"},
        )

        self.assertEqual(response.status_code, 400)

        self.owner.refresh_from_db()
        self.assertEqual(self.owner.email, "owner@example.com")

    def test_owner_can_update_company(self):
        response = self.patch_json(
            "/api/auth/company/",
            {
                "name": "CBR Construction LLC",
                "city": "Austin",
                "state": "Texas",
                "timezone": "America/Chicago",
            },
        )

        self.assertEqual(response.status_code, 200)

        self.company.refresh_from_db()

        self.assertEqual(
            self.company.name,
            "CBR Construction LLC",
        )

        self.assertEqual(
            self.company.timezone,
            "America/Chicago",
        )

    def test_crew_cannot_modify_company(self):
        crew_member = User.objects.create_user(
            email="crew@example.com",
            password="TestPassword2026!",
        )

        Membership.objects.create(
            user=crew_member,
            organization=self.company,
            role=Membership.Role.CREW,
        )

        self.client.force_login(crew_member)

        response = self.patch_json(
            "/api/auth/company/",
            {"name": "Unauthorized Update"},
        )

        self.assertEqual(response.status_code, 403)

        self.company.refresh_from_db()

        self.assertEqual(
            self.company.name,
            "CBR Test Construction",
        )

    def test_company_isolation(self):
        other_owner = User.objects.create_user(
            email="other@example.com",
            password="TestPassword2026!",
        )

        other_company = Organization.objects.create(
            name="Another Roofing Company",
            created_by=other_owner,
        )

        Membership.objects.create(
            user=other_owner,
            organization=other_company,
            role=Membership.Role.OWNER,
        )

        self.client.force_login(other_owner)

        response = self.client.get("/api/auth/company/")

        self.assertEqual(response.status_code, 200)

        self.assertEqual(
            response.json()["company"]["name"],
            "Another Roofing Company",
        )


