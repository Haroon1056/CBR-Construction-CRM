"""Read-only, company-scoped staff security event history.

No token, password, session, or request body is ever returned. All read access
is authorized by a CURRENT active, verified owner/admin membership.
"""
from django.http import JsonResponse
from django.views.decorators.http import require_GET

from .models import SecurityAuditEvent
from .team_service import TeamInviteError
from .team_views import membership_for_request
from .views import error


@require_GET
def company_security_events(request):
    try:
        membership = membership_for_request(request, manager=True)
    except TeamInviteError as exc:
        return error(str(exc), exc.status)

    events = (
        SecurityAuditEvent.objects
        .select_related("actor", "target_user")
        .filter(organization_id=membership.organization_id)
        .order_by("-created_at", "-id")[:50]
    )
    return JsonResponse({"events": [
        {
            "id": str(event.pk),
            "action": event.action,
            "actor": (
                {"id": str(event.actor_id), "email": event.actor.email}
                if event.actor_id else None
            ),
            "target_user": (
                {"id": str(event.target_user_id), "email": event.target_user.email}
                if event.target_user_id else None
            ),
            "target_membership_id": str(event.target_membership_id),
            "changes": event.changes,
            "created_at": event.created_at.isoformat(),
        }
        for event in events
    ]})
