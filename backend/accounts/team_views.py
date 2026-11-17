"""Team invitation HTTP endpoints. All write routes remain CSRF protected."""
import uuid

from django.core.cache import cache
from django.http import JsonResponse
from django.db import transaction
from django.utils import timezone
from django.views.decorators.http import require_GET, require_POST, require_http_methods
from django.contrib.auth import login

from .models import Membership, TeamInvitation
from .team_service import (
    TeamInviteError, accept_team_invitation, lookup_invitation,
    make_invitation, normalize_invited_email, visible_status,
)
from .views import error, parse_body


def membership_for_request(request, *, manager=False):
    if not request.user.is_authenticated or not request.user.is_active:
        raise TeamInviteError("Authentication required.", 401)
    memberships = Membership.objects.select_related("organization").filter(
        user=request.user, is_active=True
    )
    org_id = request.headers.get("X-Organization-ID", "").strip()
    if org_id:
        try:
            uuid.UUID(org_id)
            membership = memberships.get(organization_id=org_id)
        except (ValueError, Membership.DoesNotExist) as exc:
            raise TeamInviteError("You do not belong to that company.", 403) from exc
    else:
        # Fail closed rather than silently acting on the wrong company.
        found = list(memberships[:2])
        if not found:
            raise TeamInviteError("No active company membership.", 403)
        if len(found) > 1:
            raise TeamInviteError("Select a company with the X-Organization-ID header.", 400)
        membership = found[0]
    if manager:
        if membership.role not in [Membership.Role.OWNER, Membership.Role.ADMIN]:
            raise TeamInviteError("Only company owners or administrators can manage invitations.", 403)
        if not request.user.email_verified:
            raise TeamInviteError("Verify your email before inviting staff.", 403)
    return membership


def invitation_data(item):
    return {
        "id": str(item.pk),
        "email": item.email,
        "role": item.role,
        "status": visible_status(item),
        "expires_at": item.expires_at.isoformat(),
        "created_at": item.created_at.isoformat(),
    }


@require_http_methods(["GET", "POST"])
def invitations(request):
    try:
        membership = membership_for_request(request, manager=True)
        if request.method == "GET":
            qs = TeamInvitation.objects.filter(
                organization=membership.organization
            ).order_by("-created_at")[:100]
            return JsonResponse({"invitations": [invitation_data(i) for i in qs]})
        data = parse_body(request)
        email = normalize_invited_email(data.get("email"))
        role = data.get("role")
        # Limit before sending. A shared cache is required in production.
        key = f"cbr:team-invite:{membership.organization_id}:{email}"
        if not cache.add(key, 1, timeout=60):
            raise TeamInviteError("Please wait before sending another invitation.", 429)
        try:
            item = make_invitation(membership, email, role)
        except Exception:
            cache.delete(key)
            raise
        return JsonResponse({"invitation": invitation_data(item)}, status=201)
    except ValueError as exc:
        return error(str(exc))
    except TeamInviteError as exc:
        return error(str(exc), exc.status)


@require_POST
def preview_invitation(request):
    try:
        invitation = lookup_invitation(parse_body(request).get("token"))
        return JsonResponse({"invitation": {
            "company_name": invitation.organization.name,
            "email": invitation.email,
            "role": invitation.role,
            "expires_at": invitation.expires_at.isoformat(),
        }})
    except (ValueError, TeamInviteError) as exc:
        return error(str(exc), getattr(exc, "status", 400))


@require_POST
def accept_invitation(request):
    try:
        data = parse_body(request)
        user, invitation = accept_team_invitation(
            data.get("token"),
            existing_user=request.user if request.user.is_authenticated else None,
            signup=data,
        )
        if not request.user.is_authenticated:
            login(request, user, backend="django.contrib.auth.backends.ModelBackend")
        # Return explicit company: existing users can belong to multiple companies.
        return JsonResponse({"detail": "Invitation accepted.", "organization": {
            "id": str(invitation.organization_id),
            "name": invitation.organization.name,
            "role": invitation.role,
        }})
    except (ValueError, TeamInviteError) as exc:
        return error(str(exc), getattr(exc, "status", 400))


@require_POST
def revoke_invitation(request, invitation_id):
    try:
        membership = membership_for_request(request, manager=True)
        with transaction.atomic():
            item = TeamInvitation.objects.select_for_update().filter(
                pk=invitation_id,
                organization=membership.organization,
            ).first()
            if item is None:
                return error("Invitation not found.", 404)
            if visible_status(item) != "pending":
                return error("Only pending invitations can be revoked.", 409)
            item.revoked_at = timezone.now()
            item.save(update_fields=["revoked_at"])
        return JsonResponse({"detail": "Invitation revoked."})
    except TeamInviteError as exc:
        return error(str(exc), exc.status)


@require_GET
def team_members(request):
    try:
        membership = membership_for_request(request, manager=True)
        qs = Membership.objects.select_related("user").filter(
            organization=membership.organization
        ).order_by("user__first_name", "user__email")
        return JsonResponse({"members": [{
            "id": str(m.pk),
            "email": m.user.email,
            "first_name": m.user.first_name,
            "last_name": m.user.last_name,
            "role": m.role,
            "is_active": m.is_active,
        } for m in qs]})
    except TeamInviteError as exc:
        return error(str(exc), exc.status)
