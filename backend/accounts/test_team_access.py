"""Run: python manage.py test accounts.test_team_access

Tests require the three Module 0.6C routes to be installed in accounts/urls.py.
"""
import json
from django.test import TestCase

from .models import Membership, Organization, User


class TeamMemberAccessTests(TestCase):
    def setUp(self):
        self.owner = User.objects.create_user(email="owner-access@example.com", password="SecureOwner2026!", email_verified=True)
        self.admin = User.objects.create_user(email="admin-access@example.com", password="SecureAdmin2026!", email_verified=True)
        self.crew = User.objects.create_user(email="crew-access@example.com", password="SecureCrew2026!", email_verified=True)
        self.peer_admin = User.objects.create_user(email="peer-access@example.com", password="SecurePeer2026!", email_verified=True)
        self.other_owner = User.objects.create_user(email="other-access@example.com", password="SecureOther2026!", email_verified=True)
        self.org = Organization.objects.create(name="Main Company", created_by=self.owner)
        self.other_org = Organization.objects.create(name="Another Company", created_by=self.other_owner)
        self.owner_membership = Membership.objects.create(user=self.owner, organization=self.org, role="owner")
        self.admin_membership = Membership.objects.create(user=self.admin, organization=self.org, role="admin")
        self.crew_membership = Membership.objects.create(user=self.crew, organization=self.org, role="crew")
        self.peer_membership = Membership.objects.create(user=self.peer_admin, organization=self.org, role="admin")
        Membership.objects.create(user=self.other_owner, organization=self.other_org, role="owner")
        self.other_crew = Membership.objects.create(user=self.crew, organization=self.other_org, role="sales_rep")
        self.client.force_login(self.owner)

    def path(self, member, operation):
        return f"/api/auth/team/members/{member.pk}/{operation}/"

    def patch_role(self, member, role, org=None):
        return self.client.patch(
            self.path(member, "role"),
            data=json.dumps({"role": role}),
            content_type="application/json",
            HTTP_X_ORGANIZATION_ID=str(org or self.org.pk),
        )

    def post_action(self, member, action, org=None):
        return self.client.post(
            self.path(member, action), data="{}",
            content_type="application/json",
            HTTP_X_ORGANIZATION_ID=str(org or self.org.pk),
        )

    def test_owner_changes_staff_role(self):
        response = self.patch_role(self.crew_membership, "inspector")
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(response.json()["member"]["role"], "inspector")
        self.crew_membership.refresh_from_db()
        self.assertEqual(self.crew_membership.role, "inspector")

    def test_owner_may_promote_staff_to_admin(self):
        self.assertEqual(self.patch_role(self.crew_membership, "admin").status_code, 200)
        self.crew_membership.refresh_from_db()
        self.assertEqual(self.crew_membership.role, "admin")

    def test_no_owner_promotion_using_role_editor(self):
        self.assertEqual(self.patch_role(self.crew_membership, "owner").status_code, 400)
        self.crew_membership.refresh_from_db()
        self.assertEqual(self.crew_membership.role, "crew")

    def test_owner_is_immutable_through_staff_endpoints(self):
        self.assertEqual(self.patch_role(self.owner_membership, "crew").status_code, 403)
        self.assertEqual(self.post_action(self.owner_membership, "deactivate").status_code, 403)
        self.owner_membership.refresh_from_db()
        self.assertTrue(self.owner_membership.is_active)
        self.assertEqual(self.owner_membership.role, "owner")

    def test_admin_may_update_nonadmin_staff(self):
        self.client.force_login(self.admin)
        self.assertEqual(self.patch_role(self.crew_membership, "sales_manager").status_code, 200)

    def test_admin_cannot_promote_to_admin(self):
        self.client.force_login(self.admin)
        self.assertEqual(self.patch_role(self.crew_membership, "admin").status_code, 403)

    def test_admin_cannot_modify_another_admin(self):
        self.client.force_login(self.admin)
        self.assertEqual(self.patch_role(self.peer_membership, "crew").status_code, 403)
        self.assertEqual(self.post_action(self.peer_membership, "deactivate").status_code, 403)

    def test_admin_cannot_change_own_company_membership(self):
        self.client.force_login(self.admin)
        self.assertEqual(self.patch_role(self.admin_membership, "crew").status_code, 403)
        self.assertEqual(self.post_action(self.admin_membership, "deactivate").status_code, 403)

    def test_staff_cannot_manage_staff(self):
        self.client.force_login(self.crew)
        self.assertEqual(self.patch_role(self.admin_membership, "crew").status_code, 403)
        self.assertEqual(self.post_action(self.admin_membership, "deactivate").status_code, 403)

    def test_deactivate_and_reactivate_without_disabling_global_user(self):
        self.assertEqual(self.post_action(self.crew_membership, "deactivate").status_code, 200)
        self.crew_membership.refresh_from_db()
        self.crew.refresh_from_db()
        self.assertFalse(self.crew_membership.is_active)
        self.assertTrue(self.crew.is_active)
        self.assertTrue(Membership.objects.get(pk=self.other_crew.pk).is_active)
        self.assertEqual(self.post_action(self.crew_membership, "reactivate").status_code, 200)
        self.crew_membership.refresh_from_db()
        self.assertTrue(self.crew_membership.is_active)

    def test_inactive_member_loses_selected_workspace(self):
        self.assertEqual(self.post_action(self.crew_membership, "deactivate").status_code, 200)
        self.client.force_login(self.crew)
        response = self.client.get("/api/auth/team/workspaces/")
        self.assertEqual(response.status_code, 200)
        ids = [item["id"] for item in response.json()["workspaces"]]
        self.assertNotIn(str(self.org.pk), ids)
        self.assertIn(str(self.other_org.pk), ids)

    def test_cross_organization_id_cannot_modify_member(self):
        self.client.force_login(self.other_owner)
        response = self.patch_role(self.crew_membership, "inspector", org=self.other_org.pk)
        self.assertEqual(response.status_code, 404)
        self.crew_membership.refresh_from_db()
        self.assertEqual(self.crew_membership.role, "crew")

    def test_multi_company_requires_selected_workspace(self):
        second = Organization.objects.create(name="Owner Second Org", created_by=self.owner)
        Membership.objects.create(user=self.owner, organization=second, role="owner")
        response = self.client.post(self.path(self.crew_membership, "deactivate"), data="{}", content_type="application/json")
        self.assertEqual(response.status_code, 400)
        self.crew_membership.refresh_from_db()
        self.assertTrue(self.crew_membership.is_active)

    def test_invalid_role_and_duplicate_requests(self):
        self.assertEqual(self.patch_role(self.crew_membership, "invalid_role").status_code, 400)
        self.assertEqual(self.patch_role(self.crew_membership, "crew").status_code, 409)
        self.assertEqual(self.post_action(self.crew_membership, "reactivate").status_code, 409)

    def test_must_reactivate_before_changing_role(self):
        self.assertEqual(self.post_action(self.crew_membership, "deactivate").status_code, 200)
        self.assertEqual(self.patch_role(self.crew_membership, "inspector").status_code, 409)

    def test_unverified_admin_cannot_change_access(self):
        self.admin.email_verified = False
        self.admin.save(update_fields=["email_verified"])
        self.client.force_login(self.admin)
        self.assertEqual(self.post_action(self.crew_membership, "deactivate").status_code, 403)

    def test_disabled_global_user_cannot_be_reactivated_here(self):
        self.assertEqual(self.post_action(self.crew_membership, "deactivate").status_code, 200)
        self.crew.is_active = False
        self.crew.save(update_fields=["is_active"])
        self.assertEqual(self.post_action(self.crew_membership, "reactivate").status_code, 409)

    def test_unknown_member_returns_404(self):
        import uuid
        url = f"/api/auth/team/members/{uuid.uuid4()}/deactivate/"
        self.assertEqual(self.client.post(url, data="{}", content_type="application/json", HTTP_X_ORGANIZATION_ID=str(self.org.pk)).status_code, 404)
