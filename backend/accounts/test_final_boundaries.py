"""CBR Module 0.8A: cross-endpoint organization and staff permission tests.

Run: python manage.py test accounts.test_final_boundaries

No existing auth files, models, views, middleware, or migrations are modified.
These tests use Django's isolated test database and synthetic accounts.
"""
import json

from django.test import TestCase

from .models import Membership, Organization, SecurityAuditEvent, User


class FinalBoundaryIntegrationTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        def user(email):
            return User.objects.create_user(
                email=email,
                password="OnlyForAutomatedTests2026!",
                email_verified=True,
            )

        cls.owner_a = user("final-owner-a@example.test")
        cls.owner_b = user("final-owner-b@example.test")
        cls.crew_a = user("final-crew-a@example.test")
        cls.crew_b = user("final-crew-b@example.test")
        cls.outsider = user("final-outsider@example.test")

        cls.org_a = Organization.objects.create(name="QA Company A", created_by=cls.owner_a)
        cls.org_b = Organization.objects.create(name="QA Company B", created_by=cls.owner_b)
        cls.org_c = Organization.objects.create(name="QA Other Company", created_by=cls.outsider)

        Membership.objects.create(
            user=cls.owner_a, organization=cls.org_a, role=Membership.Role.OWNER,
        )
        Membership.objects.create(
            user=cls.owner_b, organization=cls.org_b, role=Membership.Role.OWNER,
        )
        # An administrator of company B must not see company A unless selected.
        Membership.objects.create(
            user=cls.owner_a, organization=cls.org_b, role=Membership.Role.ADMIN,
        )
        cls.member_a = Membership.objects.create(
            user=cls.crew_a, organization=cls.org_a, role=Membership.Role.CREW,
        )
        cls.member_b = Membership.objects.create(
            user=cls.crew_b, organization=cls.org_b, role=Membership.Role.CREW,
        )
        Membership.objects.create(
            user=cls.outsider, organization=cls.org_c, role=Membership.Role.OWNER,
        )

    def setUp(self):
        self.client.force_login(self.owner_a)

    def headers(self, organization):
        return {"HTTP_X_ORGANIZATION_ID": str(organization.pk)}

    def change_role(self, member, organization, role=Membership.Role.INSPECTOR):
        return self.client.patch(
            f"/api/auth/team/members/{member.pk}/role/",
            data=json.dumps({"role": role}),
            content_type="application/json",
            **self.headers(organization),
        )

    def audit(self, organization):
        return self.client.get("/api/auth/team/audit/", **self.headers(organization))

    def test_multicompany_audit_and_team_require_explicit_selection(self):
        for endpoint in ("/api/auth/team/audit/", "/api/auth/team/members/"):
            with self.subTest(endpoint=endpoint):
                response = self.client.get(endpoint)
                self.assertEqual(response.status_code, 400, response.content)

    def test_audit_events_cannot_cross_workspace_boundary(self):
        self.assertEqual(self.change_role(self.member_a, self.org_a).status_code, 200)
        a_events = self.audit(self.org_a)
        b_events = self.audit(self.org_b)
        self.assertEqual(a_events.status_code, 200)
        self.assertEqual(b_events.status_code, 200)
        self.assertEqual(len(a_events.json()["events"]), 1)
        self.assertEqual(b_events.json()["events"], [])

        self.assertEqual(self.change_role(self.member_b, self.org_b).status_code, 200)
        a_ids = {r["id"] for r in self.audit(self.org_a).json()["events"]}
        b_ids = {r["id"] for r in self.audit(self.org_b).json()["events"]}
        self.assertEqual(len(a_ids), 1)
        self.assertEqual(len(b_ids), 1)
        self.assertTrue(a_ids.isdisjoint(b_ids))

    def test_team_members_are_scoped_to_selected_company(self):
        a = self.client.get("/api/auth/team/members/", **self.headers(self.org_a))
        b = self.client.get("/api/auth/team/members/", **self.headers(self.org_b))
        self.assertEqual(a.status_code, 200)
        self.assertEqual(b.status_code, 200)
        emails_a = {row["email"] for row in a.json()["members"]}
        emails_b = {row["email"] for row in b.json()["members"]}
        self.assertIn(self.crew_a.email, emails_a)
        self.assertNotIn(self.crew_b.email, emails_a)
        self.assertIn(self.crew_b.email, emails_b)
        self.assertNotIn(self.crew_a.email, emails_b)

    def test_cannot_change_a_company_a_member_while_acting_in_b(self):
        response = self.change_role(self.member_a, self.org_b)
        self.assertEqual(response.status_code, 404, response.content)
        self.member_a.refresh_from_db()
        self.assertEqual(self.member_a.role, Membership.Role.CREW)
        self.assertFalse(SecurityAuditEvent.objects.exists())

    def test_regular_staff_cannot_read_audit_or_team_management(self):
        self.client.force_login(self.crew_a)
        for endpoint in ("/api/auth/team/audit/", "/api/auth/team/members/"):
            with self.subTest(endpoint=endpoint):
                response = self.client.get(endpoint, **self.headers(self.org_a))
                self.assertEqual(response.status_code, 403, response.content)
                self.assertNotIn("events", response.json())
                self.assertNotIn("members", response.json())

    def test_outsider_cannot_select_any_other_company(self):
        self.client.force_login(self.outsider)
        for endpoint in (
            "/api/auth/me/", "/api/auth/company/",
            "/api/auth/team/audit/", "/api/auth/team/members/",
        ):
            with self.subTest(endpoint=endpoint):
                response = self.client.get(endpoint, **self.headers(self.org_a))
                self.assertEqual(response.status_code, 403, response.content)

    def test_inactive_membership_does_not_disable_other_company(self):
        # Crew A also works at company B, where their membership remains active.
        Membership.objects.create(
            user=self.crew_a, organization=self.org_b, role=Membership.Role.CREW,
        )
        response = self.client.post(
            f"/api/auth/team/members/{self.member_a.pk}/deactivate/",
            data="{}", content_type="application/json",
            **self.headers(self.org_a),
        )
        self.assertEqual(response.status_code, 200, response.content)
        self.client.force_login(self.crew_a)
        workspaces = self.client.get("/api/auth/team/workspaces/")
        self.assertEqual(workspaces.status_code, 200)
        self.assertEqual(
            {row["id"] for row in workspaces.json()["workspaces"]},
            {str(self.org_b.pk)},
        )
        self.assertEqual(
            self.client.get("/api/auth/me/", **self.headers(self.org_a)).status_code,
            403,
        )
        self.assertEqual(
            self.client.get("/api/auth/me/", **self.headers(self.org_b)).status_code,
            200,
        )

    def test_failed_staff_role_change_creates_no_audit_event(self):
        self.client.force_login(self.crew_a)
        forbidden = self.change_role(self.member_a, self.org_a)
        self.assertEqual(forbidden.status_code, 403)
        self.assertEqual(SecurityAuditEvent.objects.count(), 0)

    def test_company_settings_are_selected_and_permission_checked(self):
        a = self.client.get("/api/auth/company/", **self.headers(self.org_a))
        b = self.client.get("/api/auth/company/", **self.headers(self.org_b))
        self.assertEqual(a.status_code, 200)
        self.assertEqual(b.status_code, 200)
        self.assertEqual(a.json()["company"]["id"], str(self.org_a.pk))
        self.assertEqual(b.json()["company"]["id"], str(self.org_b.pk))
        self.assertNotEqual(a.json()["company"]["id"], b.json()["company"]["id"])
