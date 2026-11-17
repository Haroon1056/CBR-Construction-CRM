"""Transactional company-scoped bulk actions for at most 50 explicitly selected active leads.

No client-provided organization ownership, query-wide updates, silent partial successes,
or Sales Pipeline 'won' transitions. Caller must be a verified manager.
"""
from uuid import UUID

from accounts.models import Membership
from django.db import transaction
from django.http import JsonResponse
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_POST

from .models import Lead, LeadActivity
from .serializers import SALES_ROLES
from .views import (
    LeadError, MANAGER_ROLES, accessible_leads, body_as_json,
    handle_api, log, membership_for_leads,
)

MAX_BULK_LEADS = 50
ACTIONS = {'status', 'priority', 'assign', 'archive'}


def parse_ids(value):
    if not isinstance(value, list) or not 1 <= len(value) <= MAX_BULK_LEADS:
        raise LeadError('Select between 1 and 50 leads for this action.')
    result = []
    for item in value:
        if not isinstance(item, str):
            raise LeadError('Every lead ID must be a UUID string.')
        try:
            normalized = UUID(item)
        except (ValueError, AttributeError):
            raise LeadError('Every lead ID must be a valid UUID.')
        if str(normalized) != item.lower():
            raise LeadError('Every lead ID must be a canonical UUID.')
        result.append(normalized)
    if len(set(result)) != len(result):
        raise LeadError('Selected lead IDs must be unique.')
    return result


def parse_command(data, membership):
    if not isinstance(data, dict) or set(data) != {'ids', 'action', 'value'}:
        raise LeadError('Only ids, action and value are accepted.')
    ids = parse_ids(data['ids'])
    action = data['action']
    value = data['value']
    if not isinstance(action, str) or action not in ACTIONS:
        raise LeadError('Unsupported bulk action.')
    if action == 'status':
        # module3c1: terminal stages require Pipeline closure metadata and a lost reason.
        if not isinstance(value, str) or value not in Lead.Status.values or value in (Lead.Status.WON, Lead.Status.LOST):
            raise LeadError('Won and Lost stages are managed by Sales Pipeline.')
    elif action == 'priority':
        if not isinstance(value, str) or value not in Lead.Priority.values:
            raise LeadError('Choose Low, Medium or High priority.')
    elif action == 'assign':
        if value is not None:
            if not isinstance(value, str):
                raise LeadError('Choose a team member or Unassigned.')
            try:
                person_id = UUID(value)
            except (ValueError, AttributeError):
                raise LeadError('Invalid team member ID.')
            if str(person_id) != value.lower():
                raise LeadError('Invalid team member ID.')
            if not Membership.objects.filter(
                id=person_id, organization_id=membership.organization_id,
                is_active=True, user__is_active=True, role__in=SALES_ROLES,
            ).exists():
                # Don't reveal whether the ID belongs to another company.
                raise LeadError('Team member is unavailable in this workspace.', 400)
            value = person_id
    elif action == 'archive':
        if value is not True:
            raise LeadError('Archiving requires explicit confirmation.')
    return ids, action, value


@require_POST
@never_cache
@handle_api
def lead_bulk(request):
    membership = membership_for_leads(request, write=True)
    if membership.role not in MANAGER_ROLES:
        raise LeadError('Only owners, administrators and sales managers can perform bulk actions.', 403)
    ids, action, value = parse_command(body_as_json(request), membership)

    with transaction.atomic():
        # Resolve and lock *all* IDs before changing any lead. Failed batches
        # cannot partially update other records or expose inaccessible records.
        leads = list(
            accessible_leads(membership).filter(id__in=ids).order_by('id')
            .select_for_update()
        )
        if len(leads) != len(ids):
            raise LeadError('Selection changed or contains an unavailable lead. Refresh and select again.', 409)
        # module3c1: reject the whole status batch if even one lead is closed.
        if action == 'status' and any(lead.status in (Lead.Status.WON, Lead.Status.LOST) for lead in leads):
            raise LeadError('Closed opportunities can only be reopened in Sales Pipeline.', 409)
        updated = 0
        for lead in leads:
            if action == 'status':
                previous = lead.status
                if previous == value:
                    continue
                lead.status = value
                lead.save(update_fields=['status', 'updated_at'])
                from apps.pipeline.workflow import touch_open_stage  # module3c1
                touch_open_stage(lead)
                old_label = Lead.Status(previous).label
                new_label = Lead.Status(value).label
                log(lead, request.user, LeadActivity.Type.STATUS,
                    f'Status changed: {old_label} → {new_label}',
                    {'fields': ['status'], 'status': {'from': previous, 'to': value}, 'bulk': True})
            elif action == 'priority':
                previous = lead.priority
                if previous == value:
                    continue
                lead.priority = value
                lead.save(update_fields=['priority', 'updated_at'])
                log(lead, request.user, LeadActivity.Type.UPDATED,
                    f'Priority changed: {Lead.Priority(previous).label} → {Lead.Priority(value).label}',
                    {'fields': ['priority'], 'bulk': True})
            elif action == 'assign':
                if lead.assigned_to_id == value:
                    continue
                lead.assigned_to_id = value
                lead.save(update_fields=['assigned_to', 'updated_at'])
                # Do not put private team identifiers or customer PII in activity.
                log(lead, request.user, LeadActivity.Type.ASSIGNMENT,
                    'Lead assignment updated in bulk', {'fields': ['assigned_to'], 'bulk': True})
            elif action == 'archive':
                lead.archived_at = timezone.now()
                lead.save(update_fields=['archived_at', 'updated_at'])
                log(lead, request.user, LeadActivity.Type.ARCHIVED,
                    'Lead archived in bulk', {'bulk': True})
            updated += 1

    return JsonResponse({
        'requested': len(ids), 'updated': updated,
        'unchanged': len(ids) - updated, 'action': action,
    })
