"""Run: python manage.py test accounts.test_security_audit"""
import json

from django.test import TestCase

from .models import Membership, Organization, SecurityAuditEvent, User


class StaffSecurityAuditTests(TestCase):
    def setUp(self):
        def user(name):
            return User.objects.create_user(
                email=f"{name}-audit@example.com",
                password="SafeTestPassword2026!",
                email_verified=True,
            )

        self.owner = user("owner")
        self.admin = user("admin")
        self.staff = user("staff")
        self.other_owner = user("other-owner")
        self.org = Organization.objects.create(
            name="Audit Test Company", created_by=self.owner
        )
        self.other_org = Organization.objects.create(
            name="Other Audit Company", created_by=self.other_owner
        )
        self.owner_membership = Membership.objects.create(
            user=self.owner, organization=self.org, role=Membership.Role.OWNER
        )
        self.admin_membership = Membership.objects.create(
            user=self.admin, organization=self.org, role=Membership.Role.ADMIN
        )
        self.staff_membership = Membership.objects.create(
            user=self.staff, organization=self.org, role=Membership.Role.CREW
        )
        Membership.objects.create(
            user=self.other_owner, organization=self.other_org,
            role=Membership.Role.OWNER
        )
        self.client.force_login(self.owner)

    def role(self, member, role, org=None):
        return self.client.patch(
            f"/api/auth/team/members/{member.pk}/role/",
            data=json.dumps({"role": role}),
            content_type="application/json",
            HTTP_X_ORGANIZATION_ID=str(org or self.org.pk),
        )

    def active(self, member, *, activate=False, org=None):
        endpoint = "reactivate" if activate else "deactivate"
        return self.client.post(
            f"/api/auth/team/members/{member.pk}/{endpoint}/",
            data="{}", content_type="application/json",
            HTTP_X_ORGANIZATION_ID=str(org or self.org.pk),
        )

    def read(self, org=None, *, send_header=True):
        kwargs = {"HTTP_X_ORGANIZATION_ID": str(org or self.org.pk)} if send_header else {}
        return self.client.get("/api/auth/team/audit/", **kwargs)

    def test_role_update_creates_exact_audit_record(self):
        response = self.role(self.staff_membership, Membership.Role.INSPECTOR)
        self.assertEqual(response.status_code, 200, response.content)
        entry = SecurityAuditEvent.objects.get()
        self.assertEqual(entry.organization_id, self.org.pk)
        self.assertEqual(entry.actor_id, self.owner.pk)
        self.assertEqual(entry.target_user_id, self.staff.pk)
        self.assertEqual(entry.target_membership_id, self.staff_membership.pk)
        self.assertEqual(entry.action, SecurityAuditEvent.Action.ROLE_CHANGED)
        self.assertEqual(entry.changes, {
            "previous_role": "crew", "new_role": "inspector",
        })

    def test_deactivate_and_reactivate_create_two_records(self):
        self.assertEqual(self.active(self.staff_membership).status_code, 200)
        self.assertEqual(self.active(self.staff_membership, activate=True).status_code, 200)
        self.assertEqual(list(SecurityAuditEvent.objects.order_by("created_at").values_list(
            "action", flat=True
        )), [
            SecurityAuditEvent.Action.MEMBER_DEACTIVATED,
            SecurityAuditEvent.Action.MEMBER_REACTIVATED,
        ])
        self.assertTrue(
            SecurityAuditEvent.objects.filter(
                changes={"previous_active": False, "new_active": True}
            ).exists()
        )

    def test_admin_role_change_is_attributed_to_admin(self):
        self.client.force_login(self.admin)
        self.assertEqual(self.role(self.staff_membership, "inspector").status_code, 200)
        self.assertEqual(SecurityAuditEvent.objects.get().actor_id, self.admin.pk)

    def test_rejected_owner_change_does_not_create_event(self):
        self.assertEqual(self.role(self.owner_membership, "crew").status_code, 403)
        self.assertFalse(SecurityAuditEvent.objects.exists())

    def test_rejected_staff_change_does_not_create_event(self):
        self.client.force_login(self.staff)
        self.assertEqual(self.role(self.admin_membership, "crew").status_code, 403)
        self.assertFalse(SecurityAuditEvent.objects.exists())

    def test_rejected_cross_company_change_creates_no_event(self):
        self.client.force_login(self.other_owner)
        self.assertEqual(
            self.role(self.staff_membership, "inspector", org=self.other_org.pk).status_code,
            404,
        )
        self.assertFalse(SecurityAuditEvent.objects.exists())

    def test_owner_reads_event_after_changing_role(self):
        self.assertEqual(self.role(self.staff_membership, "inspector").status_code, 200)
        response = self.read()
        self.assertEqual(response.status_code, 200)
        rows = response.json()["events"]
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["action"], "membership.role_changed")
        self.assertEqual(rows[0]["actor"]["email"], self.owner.email)
        self.assertEqual(rows[0]["target_user"]["email"], self.staff.email)

    def test_admin_can_read_audit_events(self):
        self.assertEqual(self.role(self.staff_membership, "inspector").status_code, 200)
        self.client.force_login(self.admin)
        self.assertEqual(self.read().status_code, 200)

    def test_staff_cannot_read_events(self):
        self.client.force_login(self.staff)
        self.assertEqual(self.read().status_code, 403)

    def test_anonymous_cannot_read_events(self):
        self.client.logout()
        self.assertEqual(self.read().status_code, 401)

    def test_cannot_read_another_company_events(self):
        self.assertEqual(self.role(self.staff_membership, "inspector").status_code, 200)
        self.client.force_login(self.other_owner)
        response = self.read(org=self.other_org.pk)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["events"], [])
        self.assertEqual(self.read(org=self.org.pk).status_code, 403)

    def test_inactive_membership_cannot_read_events(self):
        self.assertEqual(self.active(self.admin_membership).status_code, 200)
        self.client.force_login(self.admin)
        self.assertEqual(self.read().status_code, 403)

    def test_multiple_workspaces_without_header_is_rejected(self):
        Membership.objects.create(
            user=self.owner, organization=self.other_org,
            role=Membership.Role.ADMIN,
        )
        self.assertEqual(self.read(send_header=False).status_code, 400)

    def test_response_limits_events_to_fifty(self):
        for _ in range(55):
            SecurityAuditEvent.objects.create(
                organization=self.org,
                actor=self.owner,
                target_user=self.staff,
                target_membership_id=self.staff_membership.pk,
                action=SecurityAuditEvent.Action.MEMBER_DEACTIVATED,
                changes={"previous_active": True, "new_active": False},
            )
        self.assertEqual(len(self.read().json()["events"]), 50)
