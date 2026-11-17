"""Membership access changes; organization-scoped, permission-checked, atomic.

This does NOT deactivate the global User record (users may belong to other companies).
Owner transfers and durable access audit events are deliberately out of scope.
"""
from django.db import transaction

from .models import Membership
from .team_service import TeamInviteError
from .audit_service import record_membership_audit
from .models import SecurityAuditEvent


STAFF_ROLES = frozenset({
    Membership.Role.ADMIN,
    Membership.Role.SALES_MANAGER,
    Membership.Role.SALES_REP,
    Membership.Role.INSPECTOR,
    Membership.Role.PROJECT_MANAGER,
    Membership.Role.CREW,
    Membership.Role.ACCOUNTANT,
})


def member_data(member):
    return {
        "id": str(member.pk),
        "email": member.user.email,
        "first_name": member.user.first_name,
        "last_name": member.user.last_name,
        "role": member.role,
        "is_active": member.is_active,
    }


def _locked_membership(actor_membership):
    """Re-check authorization while holding the transaction's manager row lock."""
    actor = (
        Membership.objects.select_for_update().select_related("user")
        .filter(pk=actor_membership.pk, organization_id=actor_membership.organization_id)
        .first()
    )
    if not actor or not actor.is_active or not actor.user.is_active:
        raise TeamInviteError("You do not have active company access.", 403)
    if actor.role not in (Membership.Role.OWNER, Membership.Role.ADMIN):
        raise TeamInviteError("You cannot manage company members.", 403)
    if not actor.user.email_verified:
        raise TeamInviteError("Verify your email before managing staff.", 403)
    return actor


def _locked_target(actor, target_id):
    member = (
        Membership.objects.select_for_update().select_related("user")
        .filter(pk=target_id, organization_id=actor.organization_id)
        .first()
    )
    if member is None:
        raise TeamInviteError("Member not found in this company.", 404)
    if member.user_id == actor.user_id:
        raise TeamInviteError("You cannot change your own company access.", 403)
    if member.role == Membership.Role.OWNER:
        # Owners cannot be modified here, preserving the company owner.
        raise TeamInviteError("Owner access cannot be changed here.", 403)
    if actor.role == Membership.Role.ADMIN and member.role == Membership.Role.ADMIN:
        raise TeamInviteError("Administrators cannot manage other administrators.", 403)
    return member


def change_member_role(actor_membership, target_id, requested_role):
    if not isinstance(requested_role, str) or requested_role not in STAFF_ROLES:
        raise TeamInviteError("Choose a valid staff role. Owner transfer is unavailable.", 400)
    with transaction.atomic():
        actor = _locked_membership(actor_membership)
        member = _locked_target(actor, target_id)
        if not member.is_active:
            raise TeamInviteError("Reactivate the member before changing their role.", 409)
        if actor.role == Membership.Role.ADMIN and requested_role == Membership.Role.ADMIN:
            raise TeamInviteError("Administrators cannot assign administrator access.", 403)
        if member.role == requested_role:
            raise TeamInviteError("This member already has that role.", 409)
        previous_role = member.role
        member.role = requested_role
        member.save(update_fields=["role"])
        record_membership_audit(
            actor=actor,
            member=member,
            action=SecurityAuditEvent.Action.ROLE_CHANGED,
            previous=previous_role,
            current=requested_role,
        )
        return member_data(member)


def set_member_active(actor_membership, target_id, *, active):
    if not isinstance(active, bool):
        raise TeamInviteError("Invalid membership status.", 400)
    with transaction.atomic():
        actor = _locked_membership(actor_membership)
        member = _locked_target(actor, target_id)
        if active and not member.user.is_active:
            raise TeamInviteError("The user account is disabled and cannot be reactivated here.", 409)
        if member.is_active is active:
            raise TeamInviteError("This membership already has that status.", 409)
        previous_active = member.is_active
        member.is_active = active
        member.save(update_fields=["is_active"])
        record_membership_audit(
            actor=actor,
            member=member,
            action=(
                SecurityAuditEvent.Action.MEMBER_REACTIVATED
                if active else SecurityAuditEvent.Action.MEMBER_DEACTIVATED
            ),
            previous=previous_active,
            current=active,
        )
        return member_data(member)
