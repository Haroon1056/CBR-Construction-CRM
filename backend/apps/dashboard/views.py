"""Read-only, authorization-checked dashboard endpoint."""
from django.http import JsonResponse
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET

from accounts.team_service import TeamInviteError
from accounts.team_views import membership_for_request
from accounts.views import error

from .services import (
    DEFAULT_REPORTING_PERIOD, REPORTING_PERIOD_DAYS, build_dashboard_overview,
)


@require_GET
@never_cache
def overview(request):
    # A single, supported period is mandatory when supplied. Avoid ambiguous
    # duplicated query values or silently accepting an unintended filter.
    requested_periods = request.GET.getlist("period")
    period = requested_periods[0] if requested_periods else DEFAULT_REPORTING_PERIOD
    if len(requested_periods) > 1 or period not in REPORTING_PERIOD_DAYS:
        return error("Invalid period. Use 7d, 30d, or 90d.", 400)
    try:
        # This existing, tested helper rejects unauthenticated and inactive
        # users, foreign company IDs, and ambiguous multiple memberships.
        membership = membership_for_request(request, manager=False)
    except TeamInviteError as exc:
        return error(str(exc), exc.status)
    return JsonResponse(build_dashboard_overview(membership=membership, period=period))
