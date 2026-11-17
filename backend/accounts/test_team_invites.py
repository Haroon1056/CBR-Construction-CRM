"""Run: python manage.py test accounts.test_team_invites"""
import hashlib
import json
from datetime import timedelta
from urllib.parse import parse_qs, urlparse

from django.core import mail
from django.core.cache import cache
from django.test import TestCase, override_settings
from django.utils import timezone

from .models import Membership, Organization, TeamInvitation, User


@override_settings(
    EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend",
    FRONTEND_URL="http://127.0.0.1:5173",
    DEFAULT_FROM_EMAIL="CBR <noreply@example.com>",
)
class TeamInvitationTests(TestCase):
    def setUp(self):
        cache.clear()
        self.owner = User.objects.create_user(
            email="owner@example.com", password="SecureOwner2026!",
            first_name="Owner", email_verified=True,
        )
        self.org = Organization.objects.create(name="CBR Roofing", created_by=self.owner)
        Membership.objects.create(user=self.owner, organization=self.org, role=Membership.Role.OWNER)
        self.client.force_login(self.owner)

    def post(self, url, data, **headers):
        return self.client.post(
            url, data=json.dumps(data), content_type="application/json", **headers
        )

    def issue(self, email="staff@example.com", role="sales_rep"):
        with self.captureOnCommitCallbacks(execute=True):
            response = self.post(
                "/api/auth/team/invitations/", {"email": email, "role": role}
            )
        return response

    def token(self):
        body = mail.outbox[-1].body
        url = next(line.strip() for line in body.splitlines() if "/accept-invite?" in line)
        return parse_qs(urlparse(url).query)["token"][0]

    def test_owner_invites_staff_with_hashed_token(self):
        response = self.issue()
        self.assertEqual(response.status_code, 201)
        self.assertEqual(len(mail.outbox), 1)
        token = self.token()
        invite = TeamInvitation.objects.get()
        self.assertEqual(invite.token_hash, hashlib.sha256(token.encode()).hexdigest())
        self.assertNotIn(token, invite.token_hash)
        self.assertEqual(Membership.objects.count(), 1)

    def test_unverified_owner_cannot_invite(self):
        self.owner.email_verified = False
        self.owner.save(update_fields=["email_verified"])
        self.client.force_login(self.owner)
        self.assertEqual(self.post(
            "/api/auth/team/invitations/", {"email": "staff@example.com", "role": "crew"}
        ).status_code, 403)

    def test_crew_cannot_invite_or_list(self):
        crew = User.objects.create_user(email="crew@example.com", password="CrewSecure2026!", email_verified=True)
        Membership.objects.create(user=crew, organization=self.org, role=Membership.Role.CREW)
        self.client.force_login(crew)
        self.assertEqual(self.post("/api/auth/team/invitations/", {"email": "s@example.com", "role": "crew"}).status_code, 403)
        self.assertEqual(self.client.get("/api/auth/team/invitations/").status_code, 403)

    def test_admin_cannot_invite_admin_or_owner(self):
        admin = User.objects.create_user(email="admin@example.com", password="AdminSecure2026!", email_verified=True)
        Membership.objects.create(user=admin, organization=self.org, role=Membership.Role.ADMIN)
        self.client.force_login(admin)
        self.assertEqual(self.post("/api/auth/team/invitations/", {"email": "a@example.com", "role": "admin"}).status_code, 403)
        self.assertEqual(self.post("/api/auth/team/invitations/", {"email": "b@example.com", "role": "owner"}).status_code, 403)

    def test_member_cannot_be_invited_again(self):
        self.assertEqual(self.post(
            "/api/auth/team/invitations/", {"email": "owner@example.com", "role": "crew"}
        ).status_code, 409)

    def test_new_user_accepts_without_creating_extra_company(self):
        self.assertEqual(self.issue().status_code, 201)
        token = self.token()
        self.client.logout()
        response = self.post("/api/auth/team/invitations/accept/", {
            "token": token,
            "first_name": "Sam", "last_name": "Worker",
            "password": "SecureStaff2026!", "confirm_password": "SecureStaff2026!",
        })
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(Organization.objects.count(), 1)
        staff = User.objects.get(email="staff@example.com")
        self.assertTrue(staff.email_verified)
        self.assertEqual(Membership.objects.get(user=staff).organization, self.org)
        self.assertEqual(Membership.objects.get(user=staff).role, Membership.Role.SALES_REP)
        self.assertTrue(self.client.get("/api/auth/me/").json()["user"]["email"] == "staff@example.com")

    def test_existing_matching_user_can_accept(self):
        existing = User.objects.create_user(email="staff@example.com", password="StaffExisting2026!", email_verified=True)
        self.assertEqual(self.issue().status_code, 201)
        token = self.token()
        self.client.force_login(existing)
        response = self.post("/api/auth/team/invitations/accept/", {"token": token})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(User.objects.filter(email="staff@example.com").count(), 1)
        self.assertEqual(Membership.objects.get(user=existing).role, Membership.Role.SALES_REP)

    def test_wrong_signed_in_user_cannot_accept(self):
        self.assertEqual(self.issue().status_code, 201)
        token = self.token()
        response = self.post("/api/auth/team/invitations/accept/", {"token": token})
        self.assertEqual(response.status_code, 403)
        self.assertIsNone(TeamInvitation.objects.get().accepted_at)

    def test_existing_user_must_sign_in_to_accept(self):
        User.objects.create_user(email="staff@example.com", password="StaffExisting2026!", email_verified=True)
        self.assertEqual(self.issue().status_code, 201)
        token = self.token()
        self.client.logout()
        response = self.post("/api/auth/team/invitations/accept/", {"token": token,
            "first_name": "Fake", "last_name": "User", "password": "SecureFake2026!", "confirm_password": "SecureFake2026!"})
        self.assertEqual(response.status_code, 409)

    def test_expired_invitation_is_rejected(self):
        self.issue()
        token = self.token()
        TeamInvitation.objects.update(expires_at=timezone.now() - timedelta(seconds=1))
        self.client.logout()
        self.assertEqual(self.post("/api/auth/team/invitations/preview/", {"token": token}).status_code, 400)

    def test_single_use(self):
        self.issue()
        token = self.token()
        self.client.logout()
        data = {"token": token, "first_name": "Sam", "last_name": "Worker", "password": "SecureStaff2026!", "confirm_password": "SecureStaff2026!"}
        self.assertEqual(self.post("/api/auth/team/invitations/accept/", data).status_code, 200)
        self.assertEqual(self.post("/api/auth/team/invitations/accept/", data).status_code, 400)

    def test_revoke_and_cross_company_isolation(self):
        self.issue()
        token = self.token()
        invite = TeamInvitation.objects.get()
        other = User.objects.create_user(email="other@example.com", password="OtherSecure2026!", email_verified=True)
        other_org = Organization.objects.create(name="Different Company", created_by=other)
        Membership.objects.create(user=other, organization=other_org, role=Membership.Role.OWNER)
        self.client.force_login(other)
        self.assertEqual(self.post(f"/api/auth/team/invitations/{invite.pk}/revoke/", {}).status_code, 404)
        self.assertEqual(self.client.get("/api/auth/team/invitations/").json()["invitations"], [])
        self.client.force_login(self.owner)
        self.assertEqual(self.post(f"/api/auth/team/invitations/{invite.pk}/revoke/", {}).status_code, 200)
        self.client.logout()
        self.assertEqual(self.post("/api/auth/team/invitations/preview/", {"token": token}).status_code, 400)

    def test_rate_limit(self):
        self.assertEqual(self.issue().status_code, 201)
        self.assertEqual(self.issue().status_code, 429)

    def test_multi_company_requires_explicit_selection(self):
        other_org = Organization.objects.create(name="Another Company", created_by=self.owner)
        Membership.objects.create(user=self.owner, organization=other_org, role=Membership.Role.OWNER)
        self.assertEqual(self.client.get("/api/auth/team/invitations/").status_code, 400)
        response = self.client.get("/api/auth/team/invitations/", HTTP_X_ORGANIZATION_ID=str(self.org.pk))
        self.assertEqual(response.status_code, 200)
