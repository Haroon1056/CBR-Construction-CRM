"""Read-only organization-scoped reports on existing CRM entities.

Definitions:
* Billed = issued invoice totals dated by invoice_date.
* Collected = posted (not reversed) payments dated by payment_date.
* Costs = recorded ProjectExpense amounts dated by expense_date; NOT comprehensive COGS.
* Pipeline / project value are NOT recognized revenue.
* No invented historical data or external analytics services.
"""
import calendar
import csv
from collections import Counter, defaultdict
from datetime import date, timedelta
from decimal import Decimal
from io import StringIO

from django.http import HttpResponse
from django.db.models import Sum
from django.utils import timezone
from rest_framework.decorators import api_view
from rest_framework.exceptions import APIException, NotAuthenticated, PermissionDenied, ValidationError
from rest_framework.response import Response
from accounts.team_views import membership_for_request
from accounts.team_service import TeamInviteError
from apps.leads.models import Lead
from apps.projects.models import Project, ProjectExpense
from apps.crews.models import Crew, CrewAssignment, CrewTimeEntry
from apps.billing.models import Invoice, Payment
from apps.materials.models import Material, PurchaseOrder

READ_ROLES = {'owner', 'admin', 'accountant', 'sales_manager', 'project_manager'}
EXPORT_ROLES = {'owner', 'admin', 'accountant', 'sales_manager', 'project_manager'}
MAX_DAYS = 366


def identity(request, export=False):
    try:
        m = membership_for_request(request, manager=False)
    except TeamInviteError as exc:
        if exc.status == 401:
            raise NotAuthenticated(str(exc))
        err = APIException(str(exc))
        err.status_code = exc.status
        raise err
    if m.role not in (EXPORT_ROLES if export else READ_ROLES):
        raise PermissionDenied('Your workspace role cannot access financial analytics.')
    return m


def period(request):
    today = timezone.localdate()
    try:
        start = date.fromisoformat(request.query_params.get('from', today.replace(day=1).isoformat()))
        end = date.fromisoformat(request.query_params.get('to', today.isoformat()))
    except ValueError:
        raise ValidationError({'date': 'Use ISO format YYYY-MM-DD.'})
    if end < start or (end - start).days > MAX_DAYS:
        raise ValidationError({'date': 'Choose a valid date range no longer than 367 calendar days.'})
    if end > today:
        raise ValidationError({'date': 'The report end date cannot be in the future.'})
    return start, end


def money(value):
    return str((value or Decimal('0')).quantize(Decimal('.01')))


def number(value):
    return Decimal(str(value or 0))


def add_months(d, offset):
    index = d.year * 12 + d.month - 1 + offset
    year, month = divmod(index, 12)
    month += 1
    return date(year, month, min(d.day, calendar.monthrange(year, month)[1]))


def report_data(org, start, end):
    # Querysets ALWAYS scoped by verified organization, not by IDs supplied by the browser.
    leads = Lead.objects.filter(organization=org, created_at__date__gte=start, created_at__date__lte=end, archived_at__isnull=True)
    projects = Project.objects.filter(organization=org)
    projects_started = projects.filter(created_at__date__gte=start, created_at__date__lte=end)
    invoices = Invoice.objects.filter(organization=org, status='issued')
    period_invoices = invoices.filter(invoice_date__gte=start, invoice_date__lte=end)
    period_payments = Payment.objects.filter(organization=org, reversed_at__isnull=True, payment_date__gte=start, payment_date__lte=end)
    period_expenses = ProjectExpense.objects.filter(project__organization=org, expense_date__gte=start, expense_date__lte=end)
    crew_entries = CrewTimeEntry.objects.filter(crew__organization=org, start_at__date__gte=start, start_at__date__lte=end)
    assigned = CrewAssignment.objects.filter(crew__organization=org, start_at__date__lte=end, end_at__date__gte=start, status__in=['scheduled', 'in_progress', 'completed'])
    bill_total = sum((x.total for x in period_invoices.only('total')), Decimal('0'))
    paid_total = sum((x.amount for x in period_payments.only('amount')), Decimal('0'))
    expense_total = sum((x.amount for x in period_expenses.only('amount')), Decimal('0'))
    active = projects.filter(status__in=['scheduled', 'in_progress', 'on_hold']).count()
    completed = projects.filter(status='completed', completed_at__date__gte=start, completed_at__date__lte=end).count()
    won_leads = leads.filter(status='won').count()
    source_counts = Counter((x.source or 'unspecified') for x in leads.only('source'))
    source_chart = [{'name': k.replace('_', ' ').title(), 'value': v} for k, v in source_counts.most_common()]
    statuses = Counter(x.status for x in projects)
    status_chart = [{'name': label, 'value': statuses.get(key, 0)} for key, label in Project.STATUSES if statuses.get(key, 0)]
    job_type = defaultdict(Decimal)
    for p in projects_started.only('project_type', 'value'):
        job_type[p.get_project_type_display()] += p.value
    job_chart = [{'name': k, 'value': float(v)} for k, v in sorted(job_type.items(), key=lambda item: -item[1])]
    
    # Exactly six calendar months terminating in selected report end month.
    months = [add_months(end.replace(day=1), i - 5) for i in range(6)]
    trend = []
    for first in months:
        last = add_months(first, 1) - timedelta(days=1)
        lo, hi = max(start, first), min(end, last)
        if hi < lo:
            billed = paid = expenses = new_leads = converted = 0
        else:
            billed = sum((x.total for x in invoices.filter(invoice_date__range=(lo, hi)).only('total')), Decimal('0'))
            paid = sum((x.amount for x in Payment.objects.filter(organization=org, reversed_at__isnull=True, payment_date__range=(lo, hi)).only('amount')), Decimal('0'))
            expenses = sum((x.amount for x in ProjectExpense.objects.filter(project__organization=org, expense_date__range=(lo, hi)).only('amount')), Decimal('0'))
            new_leads = leads.filter(created_at__date__range=(lo, hi)).count()
            converted = leads.filter(created_at__date__range=(lo, hi), status='won').count()
        trend.append({'month': first.strftime('%b %Y'), 'billed': float(billed), 'collected': float(paid), 'expenses': float(expenses), 'leads': new_leads, 'converted': converted})
    
    crews = Crew.objects.filter(organization=org).prefetch_related('members')
    crew_chart = []
    for crew in crews:
        assignments = assigned.filter(crew=crew)
        entries = list(crew_entries.filter(crew=crew))
        hours = sum(max(0, (e.end_at - e.start_at).total_seconds() / 3600 - e.break_minutes / 60) for e in entries)
        labor = sum(number(e.hourly_rate_snapshot) * number(max(0, (e.end_at - e.start_at).total_seconds() / 3600 - e.break_minutes / 60)) for e in entries)
        crew_chart.append({'name': crew.name, 'members': crew.members.count(), 'assignments': assignments.count(), 'hours': round(hours, 2), 'labor_cost': float(labor)})
    crew_chart.sort(key=lambda x: (-x['hours'], x['name']))
    
    project_rows = []
    for p in projects_started.order_by('-created_at')[:12]:
        cost = sum((e.amount for e in p.expenses.filter(expense_date__range=(start, end))), Decimal('0'))
        project_rows.append({'id': str(p.pk), 'name': p.title, 'customer': p.customer_name_snapshot or f'{p.customer.first_name} {p.customer.last_name}'.strip(), 'status': p.status, 'value': money(p.value), 'recorded_expenses': money(cost)})
    inventory = Material.objects.filter(organization=org, active=True)
    low = sum(1 for x in inventory.only('qty_on_hand', 'reorder_level', 'track_inventory') if x.track_inventory and x.qty_on_hand <= x.reorder_level)
    open_orders = PurchaseOrder.objects.filter(organization=org, status__in=['submitted', 'approved', 'ordered', 'part_received']).count()
    # Receivables as-of today: don't represent it as a historical snapshot for arbitrary selected periods.
    paid_by_invoice = {row['invoice_id']: row['total'] for row in Payment.objects.filter(organization=org, invoice__status='issued', reversed_at__isnull=True).values('invoice_id').annotate(total=Sum('amount'))}
    current_receivables = sum((max(Decimal('0'), i.total - paid_by_invoice.get(i.pk, Decimal('0'))) for i in invoices.only('id', 'total')), Decimal('0'))
    return {
        'period': {'from': start.isoformat(), 'to': end.isoformat()},
        'kpis': {'billed': money(bill_total), 'collected': money(paid_total), 'recorded_expenses': money(expense_total), 'cash_less_recorded_expenses': money(paid_total-expense_total), 'leads': leads.count(), 'won_leads': won_leads, 'lead_cohort_conversion_rate': round(won_leads / leads.count() * 100, 1) if leads.count() else 0, 'active_projects': active, 'completed_projects': completed, 'average_new_project_value': money(sum((p.value for p in projects_started), Decimal('0')) / projects_started.count() if projects_started.count() else Decimal('0')), 'current_receivables': money(current_receivables), 'low_stock': low, 'open_purchase_orders': open_orders},
        'trend': trend,
        'lead_sources': source_chart,
        'project_statuses': status_chart,
        'job_types': job_chart,
        'crews': crew_chart,
        'projects': project_rows,
        'notes': {'billed': 'Invoice date of issued invoices; not cash receipts.', 'collected': 'Received payments excluding reversals, by payment date.', 'recorded_expenses': 'Project expenses recorded in Module 10; may exclude inventory cost, payroll, overhead and tax.', 'project_value': 'Contracted/entered project value; not recognized revenue.', 'current_receivables': 'Current outstanding balance as of today, regardless of selected period.', 'lead_cohort_conversion_rate': 'Share of leads created within the period that are currently in Won status; not a historical as-of conversion rate.', 'six_months': 'Six months ending in the selected end month; months outside the filter are zero.'},
    }


@api_view(['GET'])
def dashboard(request):
    m = identity(request)
    start, end = period(request)
    return Response(report_data(m.organization, start, end))


@api_view(['GET'])
def export_csv(request):
    m = identity(request, export=True)
    start, end = period(request)
    data = report_data(m.organization, start, end)
    section = request.query_params.get('section', 'overview')
    if section not in {'overview', 'monthly', 'projects', 'crews', 'lead_sources', 'project_statuses', 'job_types'}:
        raise ValidationError({'section': 'Unsupported report section.'})
    table = {
        'overview': [{'metric': key, 'value': value} for key, value in data['kpis'].items()],
        'monthly': data['trend'], 'projects': data['projects'], 'crews': data['crews'],
        'lead_sources': data['lead_sources'], 'project_statuses': data['project_statuses'], 'job_types': data['job_types'],
    }[section]
    output = StringIO()
    keys = list(table[0].keys()) if table else ['no_records']
    writer = csv.DictWriter(output, fieldnames=keys)
    writer.writeheader()
    for row in table:
        writer.writerow({k: '\'' + str(v) if str(v).startswith(('=', '+', '-', '@')) and k not in ('value', 'billed', 'collected', 'expenses', 'recorded_expenses') else v for k, v in row.items()})
    response = HttpResponse(output.getvalue(), content_type='text/csv; charset=utf-8')
    response['Content-Disposition'] = f'attachment; filename="CBR-{section}-{start}-{end}.csv"'
    response['Cache-Control'] = 'private, no-store'
    return response
