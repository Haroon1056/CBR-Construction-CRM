"""Module 1A: company-scoped live foundation, no invented business data."""
from datetime import timedelta

from django.test import TestCase
from django.utils import timezone

from accounts.models import (
    Membership, Organization, SecurityAuditEvent, TeamInvitation, User,
)


class DashboardOverviewTests(TestCase):
    URL = "/api/dashboard/overview/"

    def setUp(self):
        self.owner = User.objects.create_user(
            email="dash-owner@example.com", password="StrongPass2026!", email_verified=True,
        )
        self.staff = User.objects.create_user(
            email="dash-staff@example.com", password="StrongPass2026!", email_verified=True,
        )
        self.other_owner = User.objects.create_user(
            email="dash-other@example.com", password="StrongPass2026!", email_verified=True,
        )
        self.org = Organization.objects.create(
            name="CBR Test Construction", created_by=self.owner,
            business_email="office@example.com", phone="+15555550100",
        )
        self.other_org = Organization.objects.create(
            name="Other Tenant", created_by=self.other_owner,
        )
        self.owner_membership = Membership.objects.create(
            user=self.owner, organization=self.org, role=Membership.Role.OWNER,
        )
        self.staff_membership = Membership.objects.create(
            user=self.staff, organization=self.org, role=Membership.Role.SALES_REP,
        )
        Membership.objects.create(
            user=self.other_owner, organization=self.other_org, role=Membership.Role.OWNER,
        )

    def get_overview(self, org=None):
        kwargs = {"HTTP_X_ORGANIZATION_ID": str(org)} if org else {}
        return self.client.get(self.URL, **kwargs)

    def make_invitation(self, org, email, *, suffix, expires=None, accepted=False, revoked=False):
        return TeamInvitation.objects.create(
            organization=org, email=email, role=Membership.Role.CREW,
            invited_by=self.owner,
            token_hash=suffix * 64,
            expires_at=expires or timezone.now() + timedelta(days=3),
            accepted_at=timezone.now() if accepted else None,
            revoked_at=timezone.now() if revoked else None,
        )

    def test_requires_login(self):
        self.assertEqual(self.get_overview().status_code, 401)

    def test_owner_sees_real_company_counts(self):
        self.client.force_login(self.owner)
        self.make_invitation(self.org, "invitee@example.com", suffix="a")
        response = self.get_overview()
        self.assertEqual(response.status_code, 200, response.content)
        data = response.json()
        self.assertEqual(data["organization"]["id"], str(self.org.pk))
        self.assertEqual(data["team"]["active_members"], 2)
        self.assertEqual(data["team"]["pending_invitations"], 1)
        self.assertTrue(data["viewer"]["company_contact_ready"])

    def test_business_kpis_are_explicitly_unavailable_not_zero(self):
        self.client.force_login(self.owner)
        data = self.get_overview().json()
        metrics = data["business_metrics"]
        self.assertEqual(metrics["total_leads"]["value"], 0)
        self.assertEqual(metrics["total_leads"]["status"], "ready")
        self.assertEqual(metrics["won_deals"]["value"], 0)
        self.assertEqual(metrics["pipeline_value"]["value"], "0.00")
        for key, metric in metrics.items():
            if key not in ("total_leads", "won_deals", "pipeline_value"):
                self.assertIsNone(metric["value"])
                self.assertEqual(metric["status"], "not_implemented")

    def test_staff_cannot_receive_management_aggregates(self):
        self.client.force_login(self.staff)
        data = self.get_overview().json()
        self.assertEqual(data["viewer"]["role"], "sales_rep")
        self.assertFalse(data["team"]["can_manage"])
        self.assertIsNone(data["team"]["active_members"])
        self.assertIsNone(data["team"]["pending_invitations"])
        self.assertIsNone(data["team"]["security_events_last_7_days"])

    def test_foreign_company_id_rejected(self):
        self.client.force_login(self.owner)
        self.assertEqual(self.get_overview(self.other_org.pk).status_code, 403)

    def test_inactive_membership_rejected(self):
        self.staff_membership.is_active = False
        self.staff_membership.save(update_fields=["is_active"])
        self.client.force_login(self.staff)
        self.assertEqual(self.get_overview(self.org.pk).status_code, 403)

    def test_multiple_memberships_require_workspace_selection(self):
        Membership.objects.create(
            user=self.owner, organization=self.other_org, role=Membership.Role.CREW,
        )
        self.client.force_login(self.owner)
        self.assertEqual(self.get_overview().status_code, 400)
        self.assertEqual(self.get_overview(self.org.pk).status_code, 200)
        data = self.get_overview(self.other_org.pk).json()
        self.assertEqual(data["organization"]["id"], str(self.other_org.pk))
        self.assertIsNone(data["team"]["active_members"])

    def test_invitation_count_excludes_used_revoked_expired_and_foreign(self):
        self.make_invitation(self.org, "open@example.com", suffix="b")
        self.make_invitation(self.org, "used@example.com", suffix="c", accepted=True)
        self.make_invitation(self.org, "revoked@example.com", suffix="d", revoked=True)
        self.make_invitation(
            self.org, "expired@example.com", suffix="e",
            expires=timezone.now() - timedelta(days=1),
        )
        self.make_invitation(self.other_org, "foreign@example.com", suffix="f")
        self.client.force_login(self.owner)
        self.assertEqual(self.get_overview().json()["team"]["pending_invitations"], 1)

    def test_recent_security_counts_are_company_scoped(self):
        SecurityAuditEvent.objects.create(
            organization=self.org, actor=self.owner,
            target_user=self.staff, target_membership_id=self.staff_membership.pk,
            action=SecurityAuditEvent.Action.ROLE_CHANGED,
            changes={"previous_role": "crew", "new_role": "sales_rep"},
        )
        foreign_membership = Membership.objects.get(
            user=self.other_owner, organization=self.other_org,
        )
        SecurityAuditEvent.objects.create(
            organization=self.other_org, actor=self.other_owner,
            target_user=self.other_owner, target_membership_id=foreign_membership.pk,
            action=SecurityAuditEvent.Action.ROLE_CHANGED,
            changes={"previous_role": "admin", "new_role": "owner"},
        )
        self.client.force_login(self.owner)
        self.assertEqual(self.get_overview().json()["team"]["security_events_last_7_days"], 1)

    def test_post_not_allowed(self):
        self.client.force_login(self.owner)
        self.assertEqual(self.client.post(self.URL, data={}).status_code, 405)

    def test_reporting_filter_defaults_to_seven_days(self):
        self.client.force_login(self.owner)
        data = self.get_overview().json()
        self.assertEqual(data["filters"]["period"], "7d")
        self.assertEqual(data["filters"]["days"], 7)
        self.assertIn("since", data["filters"])
        self.assertIn("until", data["filters"])
        self.assertEqual(data["team"]["security_events_in_period"], 0)

    def test_thirty_day_period_counts_only_that_company_events(self):
        def event_for(org, actor, member_id, days_ago):
            event = SecurityAuditEvent.objects.create(
                organization=org, actor=actor,
                target_user=actor, target_membership_id=member_id,
                action=SecurityAuditEvent.Action.ROLE_CHANGED, changes={},
            )
            SecurityAuditEvent.objects.filter(pk=event.pk).update(
                created_at=timezone.now() - timedelta(days=days_ago),
            )

        event_for(self.org, self.owner, self.owner_membership.pk, 2)
        event_for(self.org, self.owner, self.owner_membership.pk, 14)
        event_for(self.org, self.owner, self.owner_membership.pk, 45)
        foreign_member = Membership.objects.get(user=self.other_owner)
        event_for(self.other_org, self.other_owner, foreign_member.pk, 3)

        self.client.force_login(self.owner)
        seven = self.get_overview().json()
        self.assertEqual(seven["team"]["security_events_in_period"], 1)
        response = self.client.get(self.URL, {"period": "30d"})
        self.assertEqual(response.status_code, 200)
        thirty = response.json()
        self.assertEqual(thirty["filters"]["period"], "30d")
        self.assertEqual(thirty["team"]["security_events_in_period"], 2)
        self.assertEqual(thirty["team"]["security_events_last_7_days"], 1)
        self.assertEqual(thirty["business_metrics"]["total_leads"]["value"], 0)

    def test_ninety_day_period_includes_older_event(self):
        event = SecurityAuditEvent.objects.create(
            organization=self.org, actor=self.owner,
            target_user=self.owner, target_membership_id=self.owner_membership.pk,
            action=SecurityAuditEvent.Action.ROLE_CHANGED, changes={},
        )
        SecurityAuditEvent.objects.filter(pk=event.pk).update(
            created_at=timezone.now() - timedelta(days=45),
        )
        self.client.force_login(self.owner)
        response = self.client.get(self.URL, {"period": "90d"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["team"]["security_events_in_period"], 1)
        self.assertEqual(response.json()["team"]["security_events_last_7_days"], 0)

    def test_rejects_unknown_reporting_period(self):
        self.client.force_login(self.owner)
        for period in ("", "all", "1d", "365d", "30d;drop"):
            with self.subTest(period=period):
                response = self.client.get(self.URL, {"period": period})
                self.assertEqual(response.status_code, 400)

    def test_rejects_duplicate_reporting_period_parameters(self):
        self.client.force_login(self.owner)
        response = self.client.get(f"{self.URL}?period=7d&period=90d")
        self.assertEqual(response.status_code, 400)

    def test_staff_filtered_counts_are_not_disclosed(self):
        self.client.force_login(self.staff)
        response = self.client.get(self.URL, {"period": "90d"})
        self.assertEqual(response.status_code, 200)
        self.assertIsNone(response.json()["team"]["security_events_in_period"])
        self.assertIsNone(response.json()["team"]["security_events_last_7_days"])

    def test_foreign_company_still_forbidden_with_filter(self):
        self.client.force_login(self.owner)
        response = self.client.get(
            self.URL, {"period": "90d"},
            HTTP_X_ORGANIZATION_ID=str(self.other_org.pk),
        )
        self.assertEqual(response.status_code, 403)

    # Module 1C — provider contracts; no fictional Leads/Finance models.
    # Patch only the provider registry for the duration of each test.
    def test_metric_contract_catalog_metadata(self):
        self.client.force_login(self.owner)
        data = self.get_overview().json()
        business = data["business_metrics"]
        self.assertEqual(business["total_leads"]["unit"], "count")
        self.assertEqual(business["total_leads"]["time_basis"], "snapshot")
        self.assertEqual(business["won_deals"]["time_basis"], "period")
        self.assertEqual(business["pipeline_value"]["unit"], "money")
        self.assertEqual(business["outstanding_invoices"]["module"], "finance")
        self.assertEqual(business["total_leads"]["status"], "ready")
        self.assertEqual(business["total_leads"]["value"], 0)
        self.assertEqual(business["won_deals"]["value"], 0)
        self.assertEqual(business["pipeline_value"]["value"], "0.00")
        self.assertTrue(all(m["status"] == "not_implemented" and m["value"] is None
                            for key, m in business.items()
                            if key not in ("total_leads", "won_deals", "pipeline_value")))

    def test_registered_count_provider_can_report_real_zero(self):
        from unittest.mock import patch
        from .metric_contracts import MetricReading

        self.client.force_login(self.owner)
        with patch.dict("apps.dashboard.metric_providers.METRIC_PROVIDERS",
                        {"total_leads": lambda ctx: MetricReading(0)}, clear=True):
            result = self.get_overview().json()["business_metrics"]
        self.assertEqual(result["total_leads"]["status"], "ready")
        self.assertEqual(result["total_leads"]["value"], 0)
        self.assertEqual(result["won_deals"]["status"], "not_implemented")

    def test_registered_provider_uses_selected_company_and_period(self):
        from unittest.mock import patch
        from .metric_contracts import MetricReading

        observed = []
        def provider(context):
            observed.append(context)
            return MetricReading(3)

        self.client.force_login(self.owner)
        with patch.dict("apps.dashboard.metric_providers.METRIC_PROVIDERS",
                        {"won_deals": provider}, clear=True):
            response = self.client.get(self.URL, {"period": "30d"},
                                       HTTP_X_ORGANIZATION_ID=str(self.org.pk))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["business_metrics"]["won_deals"]["value"], 3)
        self.assertEqual(len(observed), 1)
        self.assertEqual(observed[0].organization_id, self.org.pk)
        self.assertEqual(observed[0].period, "30d")
        self.assertLessEqual(29, (observed[0].until - observed[0].since).days)
        self.assertLessEqual((observed[0].until - observed[0].since).days, 30)

    def test_money_provider_uses_decimal_string_and_currency(self):
        from decimal import Decimal
        from unittest.mock import patch
        from .metric_contracts import MetricReading

        self.client.force_login(self.owner)
        with patch.dict("apps.dashboard.metric_providers.METRIC_PROVIDERS",
                        {"pipeline_value": lambda ctx: MetricReading(
                            Decimal("1234567890123456.90"), "USD")}, clear=True):
            business = self.get_overview().json()["business_metrics"]
        self.assertEqual(business["pipeline_value"]["status"], "ready")
        self.assertEqual(business["pipeline_value"]["value"], "1234567890123456.90")
        self.assertEqual(business["pipeline_value"]["currency"], "USD")

    def test_money_providers_are_not_invoked_for_non_managers(self):
        from unittest.mock import Mock, patch
        from .metric_contracts import MetricReading

        provider = Mock(return_value=MetricReading(1))
        self.client.force_login(self.staff)
        with patch.dict("apps.dashboard.metric_providers.METRIC_PROVIDERS",
                        {"pipeline_value": provider}, clear=True):
            result = self.get_overview().json()["business_metrics"]["pipeline_value"]
        self.assertEqual(result["status"], "restricted")
        self.assertIsNone(result["value"])
        provider.assert_not_called()

    def test_provider_error_does_not_break_other_dashboard_metrics(self):
        from unittest.mock import patch
        from .metric_contracts import MetricReading

        def failing(context):
            raise RuntimeError("Example internal database error")
        self.client.force_login(self.owner)
        with patch.dict("apps.dashboard.metric_providers.METRIC_PROVIDERS",
                        {"total_leads": failing,
                         "won_deals": lambda ctx: MetricReading(2)}, clear=True):
            with self.assertLogs("apps.dashboard.metric_contracts", level="ERROR"):
                response = self.get_overview()
        self.assertEqual(response.status_code, 200)
        metrics = response.json()["business_metrics"]
        self.assertEqual(metrics["total_leads"]["status"], "unavailable")
        self.assertNotIn("Example internal database error", str(metrics))
        self.assertEqual(metrics["won_deals"]["value"], 2)

    def test_invalid_count_results_rejected_without_leaking(self):
        from unittest.mock import patch
        from .metric_contracts import MetricReading

        self.client.force_login(self.owner)
        for invalid in (True, -1, 3.2, "17", None):
            with self.subTest(invalid=invalid):
                with patch.dict("apps.dashboard.metric_providers.METRIC_PROVIDERS",
                                {"total_leads": lambda ctx: MetricReading(invalid)},
                                clear=True):
                    with self.assertLogs("apps.dashboard.metric_contracts", level="ERROR"):
                        result = self.get_overview().json()["business_metrics"]["total_leads"]
                self.assertEqual(result["status"], "unavailable")
                self.assertIsNone(result["value"])

    def test_invalid_money_results_rejected_without_leaking(self):
        from decimal import Decimal
        from unittest.mock import patch
        from .metric_contracts import MetricReading

        self.client.force_login(self.owner)
        invalids = [
            MetricReading(3.25, "USD"),
            MetricReading(Decimal("2.001"), "USD"),
            MetricReading(Decimal("-1.00"), "USD"),
            MetricReading(Decimal("NaN"), "USD"),
            MetricReading(Decimal("5.00"), None),
            MetricReading(Decimal("5.00"), "usd"),
        ]
        for invalid in invalids:
            with self.subTest(invalid=invalid):
                with patch.dict("apps.dashboard.metric_providers.METRIC_PROVIDERS",
                                {"outstanding_invoices": lambda ctx: invalid},
                                clear=True):
                    with self.assertLogs("apps.dashboard.metric_contracts", level="ERROR"):
                        result = self.get_overview().json()["business_metrics"]["outstanding_invoices"]
                self.assertEqual(result["status"], "unavailable")
                self.assertIsNone(result["value"])

    def test_foreign_company_is_rejected_before_provider_runs(self):
        from unittest.mock import Mock, patch
        from .metric_contracts import MetricReading

        provider = Mock(return_value=MetricReading(7))
        self.client.force_login(self.owner)
        with patch.dict("apps.dashboard.metric_providers.METRIC_PROVIDERS",
                        {"total_leads": provider}, clear=True):
            response = self.client.get(
                self.URL, HTTP_X_ORGANIZATION_ID=str(self.other_org.pk)
            )
        self.assertEqual(response.status_code, 403)
        provider.assert_not_called()

    def test_metric_results_are_not_shared_between_requests(self):
        from unittest.mock import patch
        from .metric_contracts import MetricReading

        self.client.force_login(self.owner)
        with patch.dict("apps.dashboard.metric_providers.METRIC_PROVIDERS",
                        {"total_leads": lambda ctx: MetricReading(11)}, clear=True):
            ready = self.get_overview().json()["business_metrics"]["total_leads"]
        pending = self.get_overview().json()["business_metrics"]["total_leads"]
        self.assertEqual(ready["status"], "ready")
        self.assertEqual(ready["value"], 11)
        self.assertEqual(pending["status"], "ready")
        self.assertEqual(pending["value"], 0)
