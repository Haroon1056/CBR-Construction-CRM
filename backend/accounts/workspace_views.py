"""List the active organizations of the signed-in user (never arbitrary organizations)."""
from django.http import JsonResponse
from django.views.decorators.http import require_GET

from .models import Membership
from .views import error


@require_GET
def my_workspaces(request):
    if not request.user.is_authenticated:
        return error("Authentication required.", 401)
    if not request.user.is_active:
        return error("Account disabled.", 403)

    memberships = (
        Membership.objects.select_related("organization")
        .filter(user=request.user, is_active=True)
        .order_by("joined_at", "pk")
    )
    return JsonResponse({
        "workspaces": [
            {
                "id": str(m.organization_id),
                "name": m.organization.name,
                "role": m.role,
            }
            for m in memberships
        ]
    })
