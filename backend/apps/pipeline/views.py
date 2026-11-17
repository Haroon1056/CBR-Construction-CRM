"""Authenticated, tenant-scoped pipeline operating directly on Leads status.

Module 3A: board, stage transitions and lightweight opportunity metadata.
Never trust client-supplied company IDs, never create a second Lead, and log changes.
"""
import json
import re
from datetime import date
from decimal import Decimal, InvalidOperation  # module3c1

from django.db import transaction
from django.db.models import Q
from django.http import JsonResponse
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET, require_POST, require_http_methods

from apps.leads.models import Lead, LeadActivity
from apps.leads.views import (
    LeadError, MANAGER_ROLES, accessible_leads, body_as_json,
    handle_api, log, membership_for_leads,
)
from .models import Opportunity
from .reporting import pipeline_summary

STAGES = [(value, label) for value, label in Lead.Status.choices]
MAX_BOARD = 500


def issue(message, status=400):
    raise LeadError(message, status)


def display(lead):
    opp = getattr(lead, 'pipeline_opportunity', None)
    photo = getattr(lead, 'property_photo', None)
    return {
        'id': str(lead.id), 'name': f'{lead.first_name} {lead.last_name}'.strip(),
        'city': lead.property_city, 'state': lead.property_state,
        'service': lead.service_needed, 'status': lead.status, 'priority': lead.priority,
        'assigned_to': str(lead.assigned_to_id) if lead.assigned_to_id else None,
        'assigned_name': (f'{lead.assigned_to.user.first_name} {lead.assigned_to.user.last_name}'.strip()
                          if lead.assigned_to and lead.assigned_to.user else None),
        'expected_close_date': lead.expected_close_date.isoformat() if lead.expected_close_date else None,
        'estimated_value': str(opp.estimated_value) if opp and opp.estimated_value is not None else None,
        'lost_reason': opp.lost_reason if opp else '',
        'closed_at': opp.closed_at.isoformat() if opp and opp.closed_at else None,
        'updated_at': lead.updated_at.isoformat(),
        'opportunity_updated_at': opp.updated_at.isoformat() if opp else None,  # module3c2: deal version
        'property_photo_attachment_id': str(photo.attachment_id) if photo else None,
    }


def visible(membership):
    # Same visibility as the Leads list; archived leads aren't active opportunities.
    return accessible_leads(membership).select_related('assigned_to__user', 'pipeline_opportunity', 'property_photo')


def _lead(membership, lead_id):
    return get_object_or_404(visible(membership), pk=lead_id)


def _money(value):
    if value is None or value == '':
        return None
    if isinstance(value, bool) or not isinstance(value, (str, int)):
        issue('Estimated value must be a non-negative amount with at most two decimals.')
    text = str(value)
    if not text or len(text) > 15 or text.startswith('+') or 'e' in text.lower():
        issue('Invalid estimated value.')
    try:
        amount = Decimal(text)
    except (InvalidOperation, ValueError):
        issue('Invalid estimated value.')
    if not amount.is_finite() or amount < 0 or amount >= Decimal('10000000000') or amount.as_tuple().exponent < -2:
        issue('Estimated value must be 0–9,999,999,999.99 with at most two decimals.')
    return amount


@require_GET
@never_cache
@handle_api
def board(request):
    membership = membership_for_leads(request)
    search = (request.GET.get('q') or '').strip()
    if len(search) > 120:
        issue('Search is too long.')
    assignee = request.GET.get('assigned_to') or ''
    qs = visible(membership)
    if search:
        qs = qs.filter(Q(first_name__icontains=search) | Q(last_name__icontains=search)
                       | Q(property_city__icontains=search) | Q(property_street__icontains=search))
    if assignee:
        if assignee == 'unassigned':
            qs = qs.filter(assigned_to__isnull=True)
        else:
            from uuid import UUID
            try:
                assignee_id = UUID(assignee)
            except (ValueError, TypeError):
                issue('Invalid salesperson filter.')
            qs = qs.filter(assigned_to_id=assignee_id)
    total = qs.count()
    summary = pipeline_summary(qs)  # full authorized queryset, before 500-card slice
    rows = list(qs.order_by('-updated_at', '-id')[:MAX_BOARD])
    columns = {code: [] for code, _ in STAGES}
    for lead in rows:
        columns[lead.status].append(display(lead))
    # Never claim the displayed 500 cards represent all accessible leads.
    return JsonResponse({
        'stages': [{'value': code, 'label': label} for code, label in STAGES],
        'columns': columns, 'total': total, 'shown': len(rows),
        'truncated': total > MAX_BOARD, 'can_move': bool(membership.user.email_verified),
        'summary': summary,
    })


@require_POST
@never_cache
@handle_api
def move(request, lead_id):
    membership = membership_for_leads(request, write=True)
    payload = body_as_json(request)
    # module3c2: optional for legacy clients; new Pipeline always sends this version.
    if set(payload) - {'status', 'expected_status', 'lost_reason', 'expected_updated_at'} or not {'status', 'expected_status'} <= set(payload):
        issue('Provide status and expected_status only, with lost_reason for Lost.')
    status, expected = payload['status'], payload['expected_status']
    version = payload.get('expected_updated_at')
    if 'expected_updated_at' in payload and (not isinstance(version, str) or not version or len(version) > 64):
        issue('Invalid lead version.')
    if not isinstance(status, str) or status not in Lead.Status.values:
        issue('Invalid pipeline stage.')
    if not isinstance(expected, str) or expected not in Lead.Status.values:
        issue('Invalid expected pipeline stage.')
    reason = payload.get('lost_reason', '')
    if not isinstance(reason, str) or len(reason.strip()) > 250:
        issue('Lost reason must be a short description (up to 250 characters).')
    reason = reason.strip()
    if status == 'lost' and not reason:
        issue('A lost reason is required when marking a lead Lost.')
    if status != 'lost' and reason:
        issue('Lost reason is only valid when moving to Lost.')

    with transaction.atomic():
        lead = _lead(membership, lead_id)
        lead = Lead.objects.select_for_update().get(pk=lead.pk)
        if lead.archived_at:
            issue('Archived leads are read-only. Restore the lead first.', 409)
        if lead.status != expected:
            issue('This lead moved since it was loaded. Refresh the pipeline.', 409)
        if version is not None and lead.updated_at.isoformat() != version:  # module3c2: stale same-stage write
            issue('This opportunity changed since it was opened. Refresh before moving it.', 409)
        if lead.status == status:
            issue('Lead is already in this stage.', 409)
        # Won/Lost are terminal until a manager explicitly reopens them.
        if lead.status in ('won', 'lost') and membership.role not in MANAGER_ROLES:
            issue('Only a manager can reopen a closed opportunity.', 403)
        previous = lead.status
        lead.status = status
        lead.save(update_fields=['status', 'updated_at'])
        opp, _ = Opportunity.objects.get_or_create(lead=lead)
        opp.stage_changed_at = timezone.now()
        opp.closed_at = timezone.now() if status in ('won', 'lost') else None
        opp.lost_reason = reason if status == 'lost' else ''
        opp.save(update_fields=['stage_changed_at', 'closed_at', 'lost_reason', 'updated_at'])
        log(lead, request.user, LeadActivity.Type.STATUS,
            f'Pipeline stage: {Lead.Status(previous).label} → {Lead.Status(status).label}',
            {'fields': ['status'], 'status': {'from': previous, 'to': status}, 'pipeline': True})
    return JsonResponse({'lead': display(_lead(membership, lead_id))})


@require_http_methods(['GET', 'PATCH'])
@never_cache
@handle_api
def details(request, lead_id):
    membership = membership_for_leads(request, write=request.method == 'PATCH')
    if request.method == 'GET':
        return JsonResponse({'lead': display(_lead(membership, lead_id))})
    # module3c1: one transaction updates the existing Lead close date and Opportunity value.
    data = body_as_json(request)
    # module3c2: preserve old API payloads, but guard both versions when supplied.
    if not ({'estimated_value', 'expected_close_date'} & set(data)) or set(data) - {
        'estimated_value', 'expected_close_date', 'expected_updated_at', 'expected_opportunity_updated_at'
    }:
        issue('Only estimated_value and expected_close_date may be changed here.')
    lead_version = data.get('expected_updated_at')
    if 'expected_updated_at' in data and (not isinstance(lead_version, str) or not lead_version or len(lead_version) > 64):
        issue('Invalid lead version.')
    if 'expected_opportunity_updated_at' in data:
        ov = data['expected_opportunity_updated_at']
        if ov is not None and (not isinstance(ov, str) or not ov or len(ov) > 64):
            issue('Invalid opportunity version.')
    has_value = 'estimated_value' in data
    amount = _money(data['estimated_value']) if has_value else None
    has_date = 'expected_close_date' in data
    close_date = None
    if has_date:
        raw_date = data['expected_close_date']
        if raw_date is not None:
            if not isinstance(raw_date, str) or not re.fullmatch(r'\d{4}-\d{2}-\d{2}', raw_date):
                issue('Expected close date must be YYYY-MM-DD or null.')
            try:
                close_date = date.fromisoformat(raw_date)
            except ValueError:
                issue('Invalid expected close date.')
    with transaction.atomic():
        lead = _lead(membership, lead_id)
        lead = Lead.objects.select_for_update().get(pk=lead.pk)
        if lead.archived_at:
            issue('Archived leads are read-only.', 409)
        if lead_version is not None and lead.updated_at.isoformat() != lead_version:
            issue('This lead has changed. Refresh the record before saving.', 409)
        existing_opp = Opportunity.objects.select_for_update().filter(lead_id=lead.pk).first()
        if 'expected_opportunity_updated_at' in data:
            actual_version = existing_opp.updated_at.isoformat() if existing_opp else None
            if actual_version != data['expected_opportunity_updated_at']:
                issue('Opportunity value has changed. Refresh before saving.', 409)
        changed = []  # module3c2: capture only actual field changes
        value_changes = {}
        if has_date and lead.expected_close_date != close_date:
            value_changes['expected_close_date'] = {
                'from': lead.expected_close_date.isoformat() if lead.expected_close_date else None,
                'to': close_date.isoformat() if close_date else None,
            }
            lead.expected_close_date = close_date
            lead.save(update_fields=['expected_close_date', 'updated_at'])
            changed.append('expected_close_date')
        if has_value:
            opp = existing_opp
            if opp is None:
                opp, _ = Opportunity.objects.get_or_create(lead=lead)
            if opp.estimated_value != amount:
                value_changes['estimated_value'] = {
                    'from': str(opp.estimated_value) if opp.estimated_value is not None else None,
                    'to': str(amount) if amount is not None else None,
                }
                opp.estimated_value = amount
                opp.save(update_fields=['estimated_value', 'updated_at'])
                changed.append('estimated_value')
        if changed:
            log(lead, request.user, LeadActivity.Type.UPDATED,
                'Pipeline opportunity details updated', {
                    'fields': changed, 'details': value_changes, 'pipeline': True
                })  # module3c2: before/after, without duplicating customer PII
    return JsonResponse({'lead': display(_lead(membership, lead_id))})
