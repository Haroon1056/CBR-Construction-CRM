"""Secure, time-limited email verification for CBR Construction accounts."""
import hashlib
from urllib.parse import quote

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core import signing
from django.core.mail import send_mail
from django.db import transaction

SALT = "cbr.accounts.email-verification.v1"


def _fingerprint(user):
    """Invalidate earlier links after a password or account email changes."""
    text = f"{user.password}|{user.email.casefold()}"
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def make_verification_token(user):
    return signing.dumps(
        {"uid": str(user.pk), "fingerprint": _fingerprint(user)},
        salt=SALT,
    )


def send_verification_email(user):
    if user.email_verified or not user.is_active:
        return False

    frontend_url = settings.FRONTEND_URL.rstrip("/")
    token = quote(make_verification_token(user), safe="")
    link = f"{frontend_url}/verify-email?token={token}"
    count = send_mail(
        subject="Verify your CBR Construction email address",
        message=(
            f"Hello {user.first_name or 'there'},\n\n"
            "Please verify your CBR Construction email address by opening:\n"
            f"{link}\n\n"
            "This link expires in 48 hours and can only be used once. "
            "If you did not request this, you can ignore this email.\n\n"
            "CBR Construction & Restoration CRM"
        ),
        from_email=settings.DEFAULT_FROM_EMAIL,
        recipient_list=[user.email],
        fail_silently=False,
    )
    if count != 1:
        raise RuntimeError("Verification email was not accepted by email backend")
    return True


def verify_email_token(token):
    if not isinstance(token, str) or not token or len(token) > 4096:
        return False
    try:
        payload = signing.loads(
            token,
            salt=SALT,
            max_age=getattr(settings, "CBR_EMAIL_VERIFICATION_TIMEOUT", 172800),
        )
        uid = payload["uid"]
        fingerprint = payload["fingerprint"]
        if not isinstance(uid, str) or not isinstance(fingerprint, str):
            return False
    except (signing.BadSignature, KeyError, TypeError, ValueError):
        return False

    User = get_user_model()
    try:
        with transaction.atomic():
            user = User.objects.select_for_update().get(pk=uid, is_active=True)
            if user.email_verified or fingerprint != _fingerprint(user):
                return False
            user.email_verified = True
            user.save(update_fields=["email_verified"])
    except (User.DoesNotExist, ValueError, TypeError):
        return False
    return True
