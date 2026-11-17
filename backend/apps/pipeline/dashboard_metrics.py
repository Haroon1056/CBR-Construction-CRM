"""Module 3B providers for already-defined Dashboard contracts.

Caller is the existing Dashboard permission boundary. Metrics are scoped to the
approved organization ID. Won deals are counted only if closed through Pipeline
(with recorded closed_at), not by unverified lead status alone.
"""
from decimal import Decimal
from django.db.models import Sum

from apps.dashboard.metric_contracts import MetricReading
from .models import Opportunity
from .reporting import OPEN


def won_deals_for_dashboard(ctx):
    total = Opportunity.objects.filter(
        lead__organization_id=ctx.organization_id, lead__archived_at__isnull=True,
        lead__status='won', closed_at__gte=ctx.since, closed_at__lte=ctx.until,
    ).count()
    return MetricReading(total)


def pipeline_value_for_dashboard(ctx):
    total = Opportunity.objects.filter(
        lead__organization_id=ctx.organization_id,
        lead__archived_at__isnull=True, lead__status__in=OPEN,
    ).aggregate(n=Sum('estimated_value'))['n'] or Decimal('0.00')
    return MetricReading(total, currency='USD')
