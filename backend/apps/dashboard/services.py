"""Small, real-data dashboard foundation.

Do not synthesize business metrics from account/team records. Each business
module will own and publish its own aggregates in future milestones.
"""
from datetime import timedelta
import logging

from apps.leads.dashboard_insights import lead_insights_for_dashboard

logger = logging.getLogger(__name__)

from django.utils import timezone

from accounts.models import Membership, SecurityAuditEvent, TeamInvitation


MANAGEMENT_ROLES = frozenset({Membership.Role.OWNER, Membership.Role.ADMIN})

# Supported filters are tightly bounded; do not accept arbitrary time ranges
# before their validation and reporting semantics have been designed.
REPORTING_PERIOD_DAYS = {"7d": 7, "30d": 30, "90d": 90}
DEFAULT_REPORTING_PERIOD = "7d"

# Providers are connected only after their owning business modules ship.
from .metric_contracts import build_business_metrics

def build_dashboard_overview(*, membership, period=DEFAULT_REPORTING_PERIOD):
    """Return only data in the user's CURRENT, ACTIVE organization."""
    company = membership.organization
    user = membership.user
    can_manage = bool(user.email_verified and membership.role in MANAGEMENT_ROLES)
    now = timezone.now()
    period_days = REPORTING_PERIOD_DAYS[period]
    period_start = now - timedelta(days=period_days)

    team = {
        "can_manage": can_manage,
        # None means not authorized to see the aggregate, NOT zero.
        "active_members": None,
        "pending_invitations": None,
        "security_events_last_7_days": None,  # Backwards-compatible 1A key.
        "security_events_in_period": None,
    }
    if can_manage:
        team["active_members"] = Membership.objects.filter(
            organization_id=company.pk, is_active=True, user__is_active=True,
        ).count()
        team["pending_invitations"] = TeamInvitation.objects.filter(
            organization_id=company.pk,
            accepted_at__isnull=True,
            revoked_at__isnull=True,
            expires_at__gt=now,
        ).count()
        # "last_7_days" retains its exact historical meaning for existing
        # consumers. Only the new "in_period" count follows the UI filter.
        last_seven = SecurityAuditEvent.objects.filter(
            organization_id=company.pk,
            created_at__gte=now - timedelta(days=7),
            created_at__lte=now,
        ).count()
        team["security_events_last_7_days"] = last_seven
        team["security_events_in_period"] = (
            last_seven if period_days == 7 else SecurityAuditEvent.objects.filter(
                organization_id=company.pk,
                created_at__gte=period_start,
                created_at__lte=now,
            ).count()
        )

    # Only verified owners/admins may view all-company Leads aggregates.
    # The Leads list itself restricts representatives to created/assigned leads.
    leads_insights = {"status": "restricted"}
    if can_manage:
        try:
            leads_insights = lead_insights_for_dashboard(
                organization_id=company.pk, since=period_start, until=now, period=period,
            )
        except Exception:
            logger.exception("Dashboard Leads insights provider failed")
            leads_insights = {"status": "unavailable"}

    return {
        "filters": {
            "period": period,
            "days": period_days,
            "since": period_start.isoformat(),
            "until": now.isoformat(),
        },
        "organization": {"id": str(company.pk), "name": company.name},
        "viewer": {
            "role": membership.role,
            "email_verified": bool(user.email_verified),
            "company_contact_ready": bool(company.business_email and company.phone),
        },
        "team": team,
        "leads_insights": leads_insights,
        "business_metrics": build_business_metrics(
            organization_id=company.pk, can_manage=can_manage,
            period=period, since=period_start, until=now,
        ),
    }
