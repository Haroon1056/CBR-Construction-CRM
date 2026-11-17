"""CBR Construction — secure, organization-scoped staff invitations.

Keep all token and membership decisions on the server. This is Module 0.6A;
role modification, deactivation, and workspace switching are subsequent tasks.
"""
import hashlib
import secrets
from datetime import timedelta
from urllib.parse import urlencode

from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.core.mail import send_mail
from django.core.validators import validate_email
from django.db import IntegrityError, transaction
from django.utils import timezone

from .models import Membership, Organization, TeamInvitation


class TeamInviteError(Exception):
    def __init__(self, message, status=400):
        super().__init__(message)
        self.status = status


def normalize_invited_email(raw):
    if not isinstance(raw, str):
        raise TeamInviteError("Enter a valid email address.")
    email = raw.strip().lower()
    try:
        validate_email(email)
    except ValidationError as exc:
        raise TeamInviteError("Enter a valid email address.") from exc
    if len(email) > 254:
        raise TeamInviteError("Email address is too long.")
    return email


def _digest(token):
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def visible_status(invitation):
    if invitation.accepted_at:
        return "accepted"
    if invitation.revoked_at:
        return "revoked"
    if invitation.expires_at <= timezone.now():
        return "expired"
    return "pending"


def _allowed_role(role, inviter_role):
    if role not in Membership.Role.values or role == Membership.Role.OWNER:
        return False
    # Admins cannot create peer admins or owners.
    if inviter_role == Membership.Role.ADMIN and role == Membership.Role.ADMIN:
        return False
    return True


def make_invitation(membership, raw_email, role):
    """Create an invitation and email its *raw* token only after DB commit.

    The DB stores SHA-256 token hashes, never the bearer token itself.
    Caller must require a verified, active owner/admin and rate-limit sends.
    """
    email = normalize_invited_email(raw_email)
    if not _allowed_role(role, membership.role):
        raise TeamInviteError("You cannot invite a user with that role.", 403)
    if membership.user.email.lower() == email:
        raise TeamInviteError("You already belong to this company.", 409)

    now = timezone.now()
    raw_token = secrets.token_urlsafe(32)
    with transaction.atomic():
        # Lock organization so concurrent invites for one company serialize.
        Organization.objects.select_for_update().get(pk=membership.organization_id)
        if Membership.objects.filter(
            organization_id=membership.organization_id,
            user__email__iexact=email,
        ).exists():
            raise TeamInviteError("This email already has a membership. Manage that member instead.", 409)

        TeamInvitation.objects.filter(
            organization_id=membership.organization_id,
            email__iexact=email,
            accepted_at__isnull=True,
            revoked_at__isnull=True,
        ).update(revoked_at=now)

        invitation = TeamInvitation.objects.create(
            organization_id=membership.organization_id,
            email=email,
            role=role,
            invited_by=membership.user,
            token_hash=_digest(raw_token),
            expires_at=now + timedelta(days=7),
        )

        url = settings.FRONTEND_URL.rstrip("/") + "/accept-invite?" + urlencode({"token": raw_token})
        def send_invitation():
            send_mail(
                subject="You're invited to CBR Construction",
                message=(
                    f"You have been invited to {invitation.organization.name} "
                    f"as {invitation.get_role_display()}.\n\n"
                    f"Accept your invitation: {url}\n\n"
                    "This invitation expires after seven days and can be used only once. "
                    "If you didn't expect it, ignore this email.\n\n"
                    "CBR Construction & Restoration CRM"
                ),
                from_email=settings.DEFAULT_FROM_EMAIL,
                recipient_list=[email],
                fail_silently=False,
            )
        transaction.on_commit(send_invitation)

    return invitation


def lookup_invitation(raw_token, *, lock=False):
    if not isinstance(raw_token, str) or not (20 <= len(raw_token) <= 300):
        raise TeamInviteError("Invitation link is invalid or expired.")
    qs = TeamInvitation.objects.select_related("organization", "invited_by")
    if lock:
        qs = qs.select_for_update()
    try:
        invitation = qs.get(token_hash=_digest(raw_token))
    except TeamInvitation.DoesNotExist as exc:
        raise TeamInviteError("Invitation link is invalid or expired.") from exc
    if visible_status(invitation) != "pending":
        raise TeamInviteError("Invitation link is invalid, expired, or already used.")
    if not Membership.objects.filter(
        organization=invitation.organization,
        user=invitation.invited_by,
        is_active=True,
        role__in=[Membership.Role.OWNER, Membership.Role.ADMIN],
    ).exists():
        raise TeamInviteError("This invitation is no longer active.", 403)
    return invitation


def accept_team_invitation(raw_token, *, existing_user=None, signup=None):
    """Accept for a signed-in matching user, or safely create an invited staff user.

    Never create an extra organization during the invited-user signup flow.
    """
    User = get_user_model()
    try:
        with transaction.atomic():
            invitation = lookup_invitation(raw_token, lock=True)
            email = invitation.email

            if existing_user is not None and existing_user.is_authenticated:
                if not existing_user.is_active:
                    raise TeamInviteError("This account is disabled.", 403)
                if existing_user.email.casefold() != email.casefold():
                    raise TeamInviteError("Sign in with the invited email address.", 403)
                user = existing_user
            else:
                if User.objects.filter(email__iexact=email).exists():
                    raise TeamInviteError("This account exists. Sign in before accepting the invitation.", 409)
                signup = signup or {}
                first_name = signup.get("first_name")
                last_name = signup.get("last_name")
                password = signup.get("password")
                confirm = signup.get("confirm_password")
                if not isinstance(first_name, str) or not first_name.strip() or len(first_name.strip()) > 150:
                    raise TeamInviteError("A valid first name is required.")
                if not isinstance(last_name, str) or not last_name.strip() or len(last_name.strip()) > 150:
                    raise TeamInviteError("A valid last name is required.")
                if not isinstance(password, str) or not password or password != confirm:
                    raise TeamInviteError("Password and confirmation must match.")
                candidate = User(email=email, first_name=first_name.strip(), last_name=last_name.strip())
                try:
                    validate_password(password, candidate)
                except ValidationError as exc:
                    raise TeamInviteError(" ".join(exc.messages)) from exc
                user = User.objects.create_user(
                    email=email,
                    password=password,
                    first_name=candidate.first_name,
                    last_name=candidate.last_name,
                    email_verified=True,  # Proof is possession of the email invitation token.
                )

            if Membership.objects.filter(organization=invitation.organization, user=user).exists():
                raise TeamInviteError("This account already has a company membership.", 409)
            Membership.objects.create(
                user=user,
                organization=invitation.organization,
                role=invitation.role,
                is_active=True,
            )
            invitation.accepted_by = user
            invitation.accepted_at = timezone.now()
            invitation.save(update_fields=["accepted_by", "accepted_at"])
            return user, invitation
    except IntegrityError as exc:
        raise TeamInviteError("Invitation could not be accepted. Please try again.", 409) from exc
