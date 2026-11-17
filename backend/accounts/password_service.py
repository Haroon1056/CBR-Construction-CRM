"""Password recovery helpers for CBR Construction (Module 0.5B)."""
import hashlib
import logging
from urllib.parse import urlencode

from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.tokens import default_token_generator
from django.core.cache import cache
from django.core.exceptions import ValidationError
from django.core.mail import send_mail
from django.utils.encoding import force_bytes, force_str
from django.utils.http import urlsafe_base64_decode, urlsafe_base64_encode

logger = logging.getLogger(__name__)


def lookup_reset_user(uidb64, token):
    """Return eligible user for a valid token; never trust user data from URLs."""
    if not all(isinstance(v, str) and v and len(v) <= 512 for v in (uidb64, token)):
        return None
    try:
        uid = force_str(urlsafe_base64_decode(uidb64))
        user = get_user_model().objects.get(pk=uid, is_active=True)
    except (ValueError, TypeError, OverflowError, UnicodeDecodeError, ValidationError, get_user_model().DoesNotExist):
        return None
    if not user.has_usable_password():
        return None
    return user if default_token_generator.check_token(user, token) else None


def send_password_reset_if_eligible(email):
    """Send a reset email if allowed; return no account-existence information.

    The one-minute limiter applies equally to known/unknown addresses. Replace the
    Django local cache with Redis in production. The caller returns the same JSON
    response for unknown, inactive, Google-only, and throttled addresses.
    """
    normalized = email.strip().casefold()
    hashed = hashlib.sha256(f"{settings.SECRET_KEY}:{normalized}".encode()).hexdigest()
    if not cache.add(f"cbr:pwreset:{hashed}", 1, timeout=60):
        return

    User = get_user_model()
    user = User.objects.filter(email__iexact=normalized, is_active=True).first()
    if user is None or not user.has_usable_password():
        return

    uidb64 = urlsafe_base64_encode(force_bytes(user.pk))
    token = default_token_generator.make_token(user)
    query = urlencode({"uid": uidb64, "token": token})
    link = f"{settings.FRONTEND_URL.rstrip('/')}/reset-password?{query}"

    try:
        send_mail(
            subject="Reset your CBR Construction password",
            message=(
                f"Hello {user.first_name or 'there'},\n\n"
                "A password reset was requested for your CBR Construction account.\n\n"
                f"Open this link to choose a new password:\n{link}\n\n"
                "This link expires in 30 minutes and stops working once your "
                "password changes. If you did not request it, ignore this email.\n\n"
                "CBR Construction & Restoration CRM"
            ),
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[user.email],
            fail_silently=False,
        )
    except Exception:
        logger.exception("Password reset delivery failed for user ID %s", user.pk)
        # Do not re-raise: the response must not reveal whether the email exists.
