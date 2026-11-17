
import json
import uuid

from django.conf import settings
from django.contrib.auth import (
    authenticate,
    get_user_model,
    login,
    logout,
)
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.db import IntegrityError, transaction
from django.http import JsonResponse
from django.views.decorators.csrf import ensure_csrf_cookie
from django.views.decorators.http import require_GET, require_POST

from google.auth.transport import requests as google_requests
from google.oauth2 import id_token

from .models import Membership, Organization
from .avatar_utils import avatar_url

import logging
from .email_verification import send_verification_email
logger = logging.getLogger(__name__)


User = get_user_model()


def error(message, status=400):
    return JsonResponse({"detail": message}, status=status)


def parse_body(request):
    if request.content_type != "application/json":
        raise ValueError("Content-Type must be application/json.")

    try:
        data = json.loads(request.body)
    except (json.JSONDecodeError, UnicodeDecodeError):
        raise ValueError("Invalid JSON request.") from None

    if not isinstance(data, dict):
        raise ValueError("Expected a JSON object.")

    return data


def read_string(data, field):
    value = data.get(field, "")
    return value.strip() if isinstance(value, str) else ""


def session_response(user, status=200):
    membership = (
        Membership.objects
        .select_related("organization")
        .filter(user=user, is_active=True)
        .order_by("joined_at")
        .first()
    )

    organization = None

    if membership:
        organization = {
            "id": str(membership.organization.id),
            "name": membership.organization.name,
            "role": membership.role,
        }

    return JsonResponse(
        {
            "user": {
                "id": str(user.id),
                "email": user.email,
                "first_name": user.first_name,
                "last_name": user.last_name,
                "avatar_url": avatar_url(user),
                "is_staff": user.is_staff,
                "google_connected": bool(user.google_subject),
                "email_verified": user.email_verified,
            },
            "organization": organization,
        },
        status=status,
    )


@require_GET
@ensure_csrf_cookie
def csrf_cookie(request):
    return JsonResponse({"detail": "CSRF cookie ready."})


@require_POST
def register(request):
    try:
        data = parse_body(request)
    except ValueError as exc:
        return error(str(exc))

    first_name = read_string(data, "first_name")
    last_name = read_string(data, "last_name")
    email = read_string(data, "email").lower()
    company_name = read_string(data, "company_name")

    password = data.get("password", "")
    confirm_password = data.get("confirm_password", "")

    if not all([first_name, last_name, email, company_name]):
        return error("All account and company fields are required.")

    if len(first_name) > 150 or len(last_name) > 150:
        return error("Name fields must be 150 characters or fewer.")

    if not 2 <= len(company_name) <= 180:
        return error("Company name must be 2–180 characters.")

    try:
        validate_email(email)
    except ValidationError:
        return error("Enter a valid email address.")

    if not isinstance(password, str) or not isinstance(confirm_password, str):
        return error("Invalid password format.")

    if password != confirm_password:
        return error("Passwords do not match.")

    if User.objects.filter(email__iexact=email).exists():
        return error("An account with this email already exists.", 409)

    candidate = User(
        email=email,
        first_name=first_name,
        last_name=last_name,
    )

    try:
        validate_password(password, user=candidate)
    except ValidationError as exc:
        return error(" ".join(exc.messages))

    try:
        with transaction.atomic():
            user = User.objects.create_user(
                email=email,
                password=password,
                first_name=first_name,
                last_name=last_name,
            )

            organization = Organization.objects.create(
                name=company_name,
                created_by=user,
            )

            Membership.objects.create(
                user=user,
                organization=organization,
                role=Membership.Role.OWNER,
            )

    except IntegrityError:
        return error("Account registration could not be completed.", 409)

    login(request, user)

    try:
        send_verification_email(user)
    except Exception:
        logger.exception("Registration email could not be sent for user %s", user.pk)

    return session_response(user, status=201)


@require_POST
def email_login(request):
    try:
        data = parse_body(request)
    except ValueError as exc:
        return error(str(exc))

    email = read_string(data, "email").lower()
    password = data.get("password", "")

    if not email or not isinstance(password, str) or not password:
        return error("Email and password are required.")

    user = authenticate(
        request,
        username=email,
        password=password,
    )

    if user is None:
        return error("Invalid email or password.", 401)

    login(request, user)

    return session_response(user)


@require_POST
def google_login(request):
    if not settings.GOOGLE_CLIENT_ID:
        return error("Google authentication is not configured.", 503)

    try:
        data = parse_body(request)
    except ValueError as exc:
        return error(str(exc))

    credential = read_string(data, "credential")

    if not credential:
        return error("Google credential is required.")

    try:
        claims = id_token.verify_oauth2_token(
            credential,
            google_requests.Request(),
            settings.GOOGLE_CLIENT_ID,
        )
    except ValueError:
        return error("Invalid or expired Google credential.", 401)
    except Exception:
        return error("Google verification is temporarily unavailable.", 503)

    subject = claims.get("sub")
    email = str(claims.get("email", "")).strip().lower()

    if not subject or not email or claims.get("email_verified") is not True:
        return error("Google account verification failed.", 401)

    user = User.objects.filter(google_subject=subject).first()

    if user is None:
        # Do not silently link Google to an existing password account.
        # Explicit account linking will be implemented in Account Settings.
        if User.objects.filter(email__iexact=email).exists():
            return error(
                "This email already has an account. "
                "Please sign in using your password.",
                409,
            )

        first_name = str(claims.get("given_name", ""))[:150]
        last_name = str(claims.get("family_name", ""))[:150]

        try:
            with transaction.atomic():
                user = User.objects.create_user(
                    email=email,
                    password=None,
                    first_name=first_name,
                    last_name=last_name,
                    google_subject=subject,
                    email_verified=True,
                )

                company = Organization.objects.create(
                    name="My Construction Company",
                    created_by=user,
                )

                Membership.objects.create(
                    user=user,
                    organization=company,
                    role=Membership.Role.OWNER,
                )
        except IntegrityError:
            return error(
                "Account creation conflict. Please try again.",
                409,
            )

    if not user.is_active:
        return error("This account has been disabled.", 403)

    if not user.email_verified and user.email.lower() == email:
        user.email_verified = True
        user.save(update_fields=["email_verified"])

    login(request, user)

    return session_response(user)


@require_GET
def current_user(request):
    if not request.user.is_authenticated:
        return error("Authentication required.", 401)

    response = session_response(request.user)
    requested_org = request.headers.get("X-Organization-ID", "").strip()
    if not requested_org:
        return response

    try:
        requested_org = str(uuid.UUID(requested_org))
    except ValueError:
        return error("Invalid company selection.", 400)

    membership = (
        Membership.objects.select_related("organization")
        .filter(
            user=request.user,
            is_active=True,
            organization_id=requested_org,
        )
        .first()
    )
    if not membership:
        return error("You do not belong to this company.", 403)

    payload = json.loads(response.content)
    payload["organization"] = {
        "id": str(membership.organization_id),
        "name": membership.organization.name,
        "role": membership.role,
    }
    return JsonResponse(payload)


@require_POST
def email_logout(request):
    logout(request)

    return JsonResponse({"detail": "Signed out successfully."})


@require_POST
def link_google(request):
    """
    Explicitly connect Google to an existing password account.

    Requires:
    - An authenticated Django session
    - The account's current password
    - A valid Google ID token
    - The same verified email address
    - An unclaimed Google subject identifier
    """

    if not request.user.is_authenticated:
        return error("Authentication required.", 401)

    if not request.user.is_active:
        return error("Account is disabled.", 403)

    if not settings.GOOGLE_CLIENT_ID:
        return error(
            "Google authentication is not configured.",
            503,
        )

    try:
        data = parse_body(request)
    except ValueError as exc:
        return error(str(exc))

    credential = read_string(data, "credential")
    password = data.get("password", "")

    if not credential:
        return error("Google credential is required.")

    if not isinstance(password, str):
        return error("A valid password is required.")

    if not request.user.has_usable_password():
        return error(
            "This account does not support password confirmation.",
            400,
        )

    if not request.user.check_password(password):
        return error("Incorrect account password.", 403)

    try:
        claims = id_token.verify_oauth2_token(
            credential,
            google_requests.Request(),
            settings.GOOGLE_CLIENT_ID,
        )
    except ValueError:
        return error(
            "Invalid or expired Google credential.",
            401,
        )
    except Exception:
        return error(
            "Google verification is temporarily unavailable.",
            503,
        )

    google_subject = str(claims.get("sub", "")).strip()
    google_email = str(
        claims.get("email", "")
    ).strip().lower()

    if (
        not google_subject
        or not google_email
        or claims.get("email_verified") is not True
    ):
        return error(
            "Google account verification failed.",
            401,
        )

    if google_email != request.user.email.lower():
        return error(
            "Your Google account email must match "
            "your CBR Construction account email.",
            409,
        )

    try:
        with transaction.atomic():
            user = User.objects.select_for_update().get(
                pk=request.user.pk,
            )

            if (
                user.google_subject
                and user.google_subject != google_subject
            ):
                return error(
                    "A different Google account is already connected.",
                    409,
                )

            already_used = (
                User.objects
                .filter(google_subject=google_subject)
                .exclude(pk=user.pk)
                .exists()
            )

            if already_used:
                return error(
                    "This Google account is connected "
                    "to another user.",
                    409,
                )

            if user.google_subject != google_subject or not user.email_verified:
                user.google_subject = google_subject
                user.email_verified = True  # verified email claim matches existing account
                user.save(update_fields=["google_subject", "email_verified"])

    except IntegrityError:
        return error(
            "Google account linking conflict. Try again.",
            409,
        )

    return session_response(user)
