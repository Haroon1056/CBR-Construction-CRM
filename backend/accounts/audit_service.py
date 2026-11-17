"""Append-only audit entry creation for sensitive company membership changes.

Call this inside the SAME transaction as the associated membership update.
Never send arbitrary request body, invitation tokens, or passwords to this service.
"""
from .models import SecurityAuditEvent


def record_membership_audit(*, actor, member, action, previous, current):
    """Only callers in trusted authorization-checked services should use this."""
    if action not in {
        SecurityAuditEvent.Action.ROLE_CHANGED,
        SecurityAuditEvent.Action.MEMBER_DEACTIVATED,
        SecurityAuditEvent.Action.MEMBER_REACTIVATED,
    }:
        raise ValueError("Unsupported membership audit action.")
    if actor.organization_id != member.organization_id:
        raise ValueError("Cannot audit a member outside the actor company.")

    if action == SecurityAuditEvent.Action.ROLE_CHANGED:
        changes = {"previous_role": previous, "new_role": current}
    else:
        changes = {"previous_active": previous, "new_active": current}

    return SecurityAuditEvent.objects.create(
        organization_id=actor.organization_id,
        actor_id=actor.user_id,
        target_user_id=member.user_id,
        target_membership_id=member.pk,
        action=action,
        changes=changes,
    )
