"""Password recovery/change endpoints; independent of the existing auth views."""

from django.contrib.auth import update_session_auth_hash
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.db import transaction
from django.http import JsonResponse
from django.views.decorators.http import require_POST

from .password_service import lookup_reset_user, send_password_reset_if_eligible
from .views import error, parse_body

GENERIC_REPLY = (
    "If this address has an eligible account, a password reset link "
    "will be sent. Check your email."
)


def _password_inputs(data):
    password = data.get("new_password")
    confirm = data.get("confirm_password")
    if not isinstance(password, str) or not isinstance(confirm, str):
        return None, "New password and confirmation are required."
    if password != confirm:
        return None, "The passwords do not match."
    return password, None


@require_POST
def forgot_password(request):
    try:
        data = parse_body(request)
    except ValueError as exc:
        return error(str(exc))

    email = data.get("email")
    if not isinstance(email, str) or not email.strip() or len(email) > 254:
        return error("Enter a valid email address.")

    send_password_reset_if_eligible(email)
    return JsonResponse({"detail": GENERIC_REPLY})


@require_POST
def reset_password(request):
    try:
        data = parse_body(request)
    except ValueError as exc:
        return error(str(exc))

    uid = data.get("uid")
    token = data.get("token")
    password, message = _password_inputs(data)
    if message:
        return error(message)

    with transaction.atomic():
        user = lookup_reset_user(uid, token)
        if user is None:
            return error("This password reset link is invalid or expired.", 400)

        # Lock the row, then validate token again to guard concurrent reset use.
        user = type(user).objects.select_for_update().get(pk=user.pk)
        user = lookup_reset_user(uid, token)
        if user is None:
            return error("This password reset link is invalid or expired.", 400)
        if user.check_password(password):
            return error("Choose a new password different from your current one.")
        try:
            validate_password(password, user=user)
        except ValidationError as exc:
            return error(" ".join(exc.messages))

        user.set_password(password)
        user.save(update_fields=["password"])

    # Existing sessions invalidate automatically because their password hash changed.
    return JsonResponse({"detail": "Password changed. You can now sign in."})


@require_POST
def change_password(request):
    if not request.user.is_authenticated or not request.user.is_active:
        return error("Authentication required.", 401)

    user = request.user
    if not user.has_usable_password():
        return error(
            "This account uses Google Sign-In only. "
            "Password setup requires a separate Google reauthentication step.",
            409,
        )

    try:
        data = parse_body(request)
    except ValueError as exc:
        return error(str(exc))

    current = data.get("current_password")
    if not isinstance(current, str) or not user.check_password(current):
        return error("Current password is incorrect.", 403)

    password, message = _password_inputs(data)
    if message:
        return error(message)

    if user.check_password(password):
        return error("Choose a new password different from your current one.")
    try:
        validate_password(password, user=user)
    except ValidationError as exc:
        return error(" ".join(exc.messages))

    user.set_password(password)
    user.save(update_fields=["password"])
    update_session_auth_hash(request, user)  # Keep this browser signed in only.
    return JsonResponse({"detail": "Password updated successfully."})
