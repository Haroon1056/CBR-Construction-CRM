"""Module 3B: complete pipeline aggregates (no 500-card cap, no sample forecasts).

Data lives in the existing Lead + Opportunity tables. No new tables.
This is also the authoritative source for the pipeline board KPI cards.
"""
from datetime import timedelta
from decimal import Decimal

from django.db.models import Count, Q, Sum
from django.utils import timezone

from apps.leads.models import Lead

OPEN = ('new', 'contacted', 'inspection_scheduled', 'inspection_completed',
        'estimate_sent', 'negotiation')
ZERO = Decimal('0.00')


def money(value):
    return format(value if value is not None else ZERO, '.2f')


def pipeline_summary(qs):
    """Compute all totals on the FULL authorized queryset, never loaded cards."""
    today = timezone.localdate()
    group = qs.values('status').annotate(
        n=Count('pk'),
        amount=Sum('pipeline_opportunity__estimated_value'),
        valued=Count('pk', filter=Q(pipeline_opportunity__estimated_value__isnull=False)),
    )
    breakdown = {code: {'count': 0, 'amount': '0.00', 'valued': 0}
                 for code, _ in Lead.Status.choices}
    for record in group:
        code = record['status']
        if code in breakdown:
            breakdown[code] = {
                'count': record['n'], 'amount': money(record['amount']),
                'valued': record['valued'],
            }

    open_qs = qs.filter(status__in=OPEN)
    open_agg = open_qs.aggregate(
        total=Count('pk'), valued=Count('pk', filter=Q(pipeline_opportunity__estimated_value__isnull=False)),
        amount=Sum('pipeline_opportunity__estimated_value'),
    )
    open_amount = open_agg['amount'] or ZERO
    valued_count = open_agg['valued']
    won = breakdown['won']['count']
    lost = breakdown['lost']['count']
    # Forecast is unweighted: only open, valued deals with a known expected close date.
    # It is a scheduled-opportunity total, NOT a probability-adjusted revenue forecast.
    def window(days):
        agg = open_qs.filter(
            expected_close_date__gte=today,
            expected_close_date__lte=today + timedelta(days=days),
            pipeline_opportunity__estimated_value__isnull=False,
        ).aggregate(n=Count('pk'), amount=Sum('pipeline_opportunity__estimated_value'))
        return {'count': agg['n'], 'amount': money(agg['amount'])}

    overdue = open_qs.filter(expected_close_date__lt=today).aggregate(
        n=Count('pk'), amount=Sum('pipeline_opportunity__estimated_value'))
    no_date = open_qs.filter(expected_close_date__isnull=True).aggregate(
        n=Count('pk'), amount=Sum('pipeline_opportunity__estimated_value'))

    return {
        'currency': 'USD',
        'total_opportunities': qs.count(),
        'open_count': open_agg['total'],
        'open_valued_count': valued_count,
        'open_unvalued_count': open_agg['total'] - valued_count,
        'open_value': money(open_amount),
        'average_open_value': money(open_amount / valued_count) if valued_count else None,
        'won_count': won, 'lost_count': lost,
        'win_rate': round(100 * won / (won + lost), 1) if won + lost else None,
        'stages': breakdown,
        'forecast': {
            'next_30_days': window(30), 'next_90_days': window(90),
            'overdue': {'count': overdue['n'], 'amount': money(overdue['amount'])},
            'no_expected_close_date': {'count': no_date['n'], 'amount': money(no_date['amount'])},
            'definition': 'Unweighted total of open opportunity estimates with expected close dates. Not booked revenue.',
        },
        'definitions': {
            'scope': 'All accessible, active and unarchived leads matching the current search and assignee filters',
            'pipeline_value': 'Sum of entered estimated values for open pipeline stages, excluding Won and Lost',
            'win_rate': 'Currently Won / (currently Won + currently Lost); not a historical cohort conversion rate',
            'currency': 'USD display assumption matching the existing CRM; organization currency settings are not implemented',
        },
    }
