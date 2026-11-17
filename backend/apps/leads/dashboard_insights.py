"""Real Leads dashboard aggregates: selected organization and bounded reporting period.

Never includes customer contact details, archived records, or another company's data.
This module is only called after the Dashboard authorizes a verified OWNER/ADMIN.
"""
from __future__ import annotations

from datetime import timedelta, timezone as datetime_timezone

from django.db.models import Count
from django.db.models.functions import TruncDate

from .models import Lead


def active_leads(organization_id):
    return Lead.objects.filter(organization_id=organization_id, archived_at__isnull=True)


def total_leads_for_dashboard(context):
    from apps.dashboard.metric_contracts import MetricReading
    return MetricReading(active_leads(context.organization_id).count())


def lead_insights_for_dashboard(*, organization_id, since, until, period):
    qs = active_leads(organization_id)
    in_window = qs.filter(created_at__gte=since, created_at__lte=until)

    statuses = {code: 0 for code, _ in Lead.Status.choices}
    for item in qs.values('status').annotate(n=Count('id')):
        if item['status'] in statuses:
            statuses[item['status']] = item['n']

    sources = {code: 0 for code, _ in Lead.Source.choices}
    for item in in_window.values('source').annotate(n=Count('id')):
        if item['source'] in sources:
            sources[item['source']] = item['n']

    # Bounded aggregates, never load every Lead object to Python.
    grouped = {
        item['day']: item['n']
        for item in in_window.annotate(day=TruncDate('created_at', tzinfo=datetime_timezone.utc))
        .values('day').annotate(n=Count('id'))
    }
    days = (until.date() - since.date()).days + 1
    step = 1 if period == '7d' else (5 if period == '30d' else 10)
    buckets = []
    for start_index in range(0, days, step):
        a = since.date() + timedelta(days=start_index)
        b = min(a + timedelta(days=step - 1), until.date())
        count = sum(n for day, n in grouped.items() if day is not None and a <= day <= b)
        buckets.append({'label': a.strftime('%b %d'), 'end': b.isoformat(), 'count': count})

    recent = list(qs.order_by('-created_at', '-id').values(
        'id', 'first_name', 'last_name', 'property_city', 'status', 'service_needed', 'created_at'
    )[:5])
    for lead in recent:
        lead['id'] = str(lead['id'])
        lead['created_at'] = lead['created_at'].isoformat()

    return {
        'status': 'ready',
        'total_active': qs.count(),                 # snapshot: excludes archived
        'created_in_period': in_window.count(),     # chosen 7/30/90-day period
        'status_counts': statuses,                 # snapshot
        'source_counts': sources,                 # chosen period
        'created_trend': buckets,                  # chosen period, calendar-day buckets
        'recent_leads': recent,                    # snapshot, most recent five
        'definitions': {
            'total_active': 'Active, unarchived leads now',
            'status_counts': 'Current status of active, unarchived leads',
            'period': 'Leads created during the selected reporting period',
            'conversion': 'Pending Sales Pipeline integration; not calculated from lead status',
        },
    }
