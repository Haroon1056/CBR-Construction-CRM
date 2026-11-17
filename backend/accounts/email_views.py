"""Account email verification endpoints; separate from the existing auth views."""
import logging

from django.core.cache import cache
from django.http import JsonResponse
from django.views.decorators.http import require_POST

from .email_verification import send_verification_email, verify_email_token
from .views import error, parse_body

logger = logging.getLogger(__name__)


@require_POST
def resend_verification(request):
    if not request.user.is_authenticated or not request.user.is_active:
        return error("Authentication required.", 401)
    if request.user.email_verified:
        return JsonResponse({"detail": "Your email is already verified."})

    # Development limiter. Use a shared cache (e.g. Redis) for multi-worker production.
    key = f"cbr:email-resend:{request.user.pk}"
    if not cache.add(key, 1, timeout=60):
        return error("Please wait 60 seconds before requesting another email.", 429)
    try:
        send_verification_email(request.user)
    except Exception:
        cache.delete(key)
        logger.exception("Could not send verification email for user %s", request.user.pk)
        return error("Email service is temporarily unavailable.", 503)

    return JsonResponse({"detail": "Verification email sent. Check your inbox."})


@require_POST
def confirm_verification(request):
    try:
        data = parse_body(request)
    except ValueError as exc:
        return error(str(exc))
    token = data.get("token")
    if not verify_email_token(token):
        return error("Verification link is invalid, expired, or already used.", 400)
    return JsonResponse({"detail": "Email verified successfully."})
