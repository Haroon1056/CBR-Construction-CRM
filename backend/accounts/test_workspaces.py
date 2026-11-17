"""Run after following the small backend integration edits in INSTALL_CMD.md."""
from django.test import TestCase

from .models import Membership, Organization, User


class WorkspaceSelectionTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(email="both@example.com", password="GoodPassword2026!", email_verified=True)
        self.other = User.objects.create_user(email="other@example.com", password="GoodPassword2026!", email_verified=True)
        self.first = Organization.objects.create(name="First Company", created_by=self.user)
        self.second = Organization.objects.create(name="Second Company", created_by=self.user)
        self.hidden = Organization.objects.create(name="Other Company", created_by=self.other)
        Membership.objects.create(user=self.user, organization=self.first, role=Membership.Role.OWNER)
        Membership.objects.create(user=self.user, organization=self.second, role=Membership.Role.CREW)
        Membership.objects.create(user=self.other, organization=self.hidden, role=Membership.Role.OWNER)

    def test_workspaces_require_login(self):
        self.assertEqual(self.client.get("/api/auth/team/workspaces/").status_code, 401)

    def test_workspaces_list_only_active_memberships(self):
        self.client.force_login(self.user)
        result = self.client.get("/api/auth/team/workspaces/")
        self.assertEqual(result.status_code, 200)
        ids = {row["id"] for row in result.json()["workspaces"]}
        self.assertEqual(ids, {str(self.first.id), str(self.second.id)})
        Membership.objects.filter(user=self.user, organization=self.second).update(is_active=False)
        after = self.client.get("/api/auth/team/workspaces/").json()["workspaces"]
        self.assertEqual([row["id"] for row in after], [str(self.first.id)])

    def test_me_can_select_authorized_company(self):
        self.client.force_login(self.user)
        response = self.client.get("/api/auth/me/", HTTP_X_ORGANIZATION_ID=str(self.second.id))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["organization"]["id"], str(self.second.id))
        self.assertEqual(response.json()["organization"]["role"], Membership.Role.CREW)

    def test_me_rejects_foreign_company(self):
        self.client.force_login(self.user)
        response = self.client.get("/api/auth/me/", HTTP_X_ORGANIZATION_ID=str(self.hidden.id))
        self.assertEqual(response.status_code, 403)

    def test_company_settings_never_edit_foreign_company(self):
        self.client.force_login(self.user)
        bad = self.client.get("/api/auth/company/", HTTP_X_ORGANIZATION_ID=str(self.hidden.id))
        self.assertEqual(bad.status_code, 403)
        permitted = self.client.get("/api/auth/company/", HTTP_X_ORGANIZATION_ID=str(self.second.id))
        self.assertEqual(permitted.status_code, 200)
        self.assertEqual(permitted.json()["company"]["id"], str(self.second.id))
        self.assertFalse(permitted.json()["can_edit"])
