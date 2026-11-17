"""CBR staff role/deactivation endpoints. Never trust a client-supplied company ID."""
from django.http import JsonResponse
from django.views.decorators.http import require_POST, require_http_methods

from .team_views import membership_for_request
from .team_service import TeamInviteError
from .team_access_service import change_member_role, set_member_active
from .views import error, parse_body


@require_http_methods(["PATCH"])
def update_member_role(request, member_id):
    try:
        manager = membership_for_request(request, manager=True)
        body = parse_body(request)
        member = change_member_role(manager, member_id, body.get("role"))
        return JsonResponse({"member": member})
    except ValueError as exc:
        return error(str(exc), 400)
    except TeamInviteError as exc:
        return error(str(exc), exc.status)


@require_POST
def deactivate_member(request, member_id):
    try:
        manager = membership_for_request(request, manager=True)
        member = set_member_active(manager, member_id, active=False)
        return JsonResponse({"member": member})
    except TeamInviteError as exc:
        return error(str(exc), exc.status)


@require_POST
def reactivate_member(request, member_id):
    try:
        manager = membership_for_request(request, manager=True)
        member = set_member_active(manager, member_id, active=True)
        return JsonResponse({"member": member})
    except TeamInviteError as exc:
        return error(str(exc), exc.status)
