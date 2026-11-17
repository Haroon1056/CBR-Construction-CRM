
import uuid

from django.http import JsonResponse
from django.views.decorators.http import require_http_methods

from .models import Membership
from .serializers import ProfileSerializer, CompanySerializer
from .views import error, parse_body


@require_http_methods(["GET", "PATCH"])
def profile_settings(request):
    if not request.user.is_authenticated:
        return error("Authentication required.", 401)

    if not request.user.is_active:
        return error("Account disabled.", 403)

    user = request.user

    if request.method == "GET":
        return JsonResponse({
            "profile": ProfileSerializer(user).data
        })

    try:
        data = parse_body(request)
    except ValueError as exc:
        return error(str(exc))

    allowed = {"first_name", "last_name", "phone"}

    if set(data) - allowed:
        return error("One or more profile fields cannot be changed.")

    serializer = ProfileSerializer(
        user,
        data=data,
        partial=True,
    )

    if not serializer.is_valid():
        return JsonResponse(
            {"errors": serializer.errors},
            status=400,
        )

    updated = serializer.save()

    return JsonResponse({
        "profile": ProfileSerializer(updated).data,
        "detail": "Profile updated successfully.",
    })


@require_http_methods(["GET", "PATCH"])
def company_settings(request):
    if not request.user.is_authenticated:
        return error("Authentication required.", 401)

    if not request.user.is_active:
        return error("Account disabled.", 403)

    memberships = (
        Membership.objects.select_related("organization")
        .filter(user=request.user, is_active=True)
    )
    requested_org = request.headers.get("X-Organization-ID", "").strip()
    if requested_org:
        try:
            requested_org = str(uuid.UUID(requested_org))
        except ValueError:
            return error("Invalid company selection.", 400)
        membership = memberships.filter(organization_id=requested_org).first()
        if membership is None:
            return error("You do not belong to this company.", 403)
    else:
        membership = memberships.order_by("joined_at", "pk").first()

    if membership is None:
        return error("No active company membership found.", 403)

    company = membership.organization

    if request.method == "GET":
        return JsonResponse({
            "company": CompanySerializer(company).data,
            "can_edit": membership.role in [
                Membership.Role.OWNER,
                Membership.Role.ADMIN,
            ],
        })

    if membership.role not in [
        Membership.Role.OWNER,
        Membership.Role.ADMIN,
    ]:
        return error(
            "You do not have permission to edit company settings.",
            403,
        )

    try:
        data = parse_body(request)
    except ValueError as exc:
        return error(str(exc))

    allowed = {
        "name",
        "business_email",
        "phone",
        "website",
        "street_address",
        "city",
        "state",
        "postal_code",
        "country",
        "timezone",
    }

    if set(data) - allowed:
        return error("One or more company fields cannot be changed.")

    serializer = CompanySerializer(
        company,
        data=data,
        partial=True,
    )

    if not serializer.is_valid():
        return JsonResponse(
            {"errors": serializer.errors},
            status=400,
        )

    updated = serializer.save()

    return JsonResponse({
        "company": CompanySerializer(updated).data,
        "detail": "Company settings updated successfully.",
    })
