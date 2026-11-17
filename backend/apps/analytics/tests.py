"""Module 14: role scoping, zero-state, accounting definitions, date filters and CSV export."""
from datetime import date, timedelta
from decimal import Decimal
from django.test import TestCase
from rest_framework.test import APIRequestFactory, force_authenticate
from accounts.models import Organization, Membership, User
from apps.billing.models import Invoice, Payment
from apps.customers.models import Customer, CustomerProperty
from apps.projects.models import Project, ProjectExpense
from .views import dashboard, export_csv, report_data


class ReportingTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user(email='m14owner@example.com', password='pass', email_verified=True)
        cls.org = Organization.objects.create(name='Analytics Test', created_by=cls.user)
        cls.member = Membership.objects.create(organization=cls.org, user=cls.user, role='owner', is_active=True)
        cls.other = User.objects.create_user(email='m14other@example.com', password='pass', email_verified=True)
        cls.other_org = Organization.objects.create(name='Private Analytics', created_by=cls.other)
        cls.other_member = Membership.objects.create(organization=cls.other_org, user=cls.other, role='owner', is_active=True)
        cls.customer = Customer.objects.create(organization=cls.org, created_by=cls.user, first_name='Test', last_name='Customer', phone='555-1020')
        cls.property = CustomerProperty.objects.create(customer=cls.customer, street='101 Example St')
        cls.project = Project.objects.create(organization=cls.org, customer=cls.customer, property=cls.property, created_by=cls.user, title='Sample Roof', value=Decimal('1200'))

    def request(self, params=None, user=None, org=None):
        req = APIRequestFactory().get('/api/analytics/overview/', params or {}, HTTP_X_ORGANIZATION_ID=str((org or self.org).pk))
        force_authenticate(req, user=user or self.user)
        return req

    def test_empty_period_contains_no_invented_revenue(self):
        result = report_data(self.org, date.today()-timedelta(days=10), date.today())
        self.assertEqual(result['kpis']['billed'], '0.00')
        self.assertEqual(result['kpis']['collected'], '0.00')
        self.assertEqual(len(result['trend']), 6)

    def test_overview_api(self):
        response = dashboard(self.request())
        self.assertEqual(response.status_code, 200)
        self.assertIn('lead_sources', response.data)
        self.assertIn('project_statuses', response.data)

    def test_csv_export(self):
        response = export_csv(self.request({'section':'projects'}))
        self.assertEqual(response.status_code, 200)
        self.assertIn('text/csv', response['Content-Type'])
        self.assertIn('Sample Roof', response.content.decode())

    def test_invalid_date_rejected(self):
        response = dashboard(self.request({'from':'invalid','to':date.today().isoformat()}))
        self.assertEqual(response.status_code, 400)

    def test_future_date_rejected(self):
        response = dashboard(self.request({'from':date.today().isoformat(),'to':(date.today()+timedelta(days=1)).isoformat()}))
        self.assertEqual(response.status_code, 400)

    def test_export_section_rejected(self):
        response = export_csv(self.request({'section':'private_data'}))
        self.assertEqual(response.status_code, 400)

    def test_foreign_org_rows_not_disclosed(self):
        other = report_data(self.other_org, date.today()-timedelta(days=10), date.today())
        self.assertEqual(other['projects'], [])
        self.assertEqual(other['kpis']['active_projects'], 0)

    def test_invoiced_and_posted_payments_separately(self):
        today = date.today()
        invoice = Invoice.objects.create(organization=self.org, number='INV-M14', customer=self.customer, property=self.property, project=self.project, status='issued', invoice_date=today, due_date=today+timedelta(days=30), customer_name_snapshot='Test Customer', project_title_snapshot='Sample Roof', total=Decimal('200.00'), created_by=self.user)
        Payment.objects.create(organization=self.org, invoice=invoice, amount=Decimal('50.00'), payment_date=today, created_by=self.user)
        ProjectExpense.objects.create(project=self.project, amount=Decimal('25.00'), expense_date=today, category='Travel', created_by=self.user)
        result=report_data(self.org, today-timedelta(days=2), today)
        self.assertEqual(result['kpis']['billed'], '200.00')
        self.assertEqual(result['kpis']['collected'], '50.00')
        self.assertEqual(result['kpis']['recorded_expenses'], '25.00')
        self.assertEqual(result['kpis']['cash_less_recorded_expenses'], '25.00')
        self.assertEqual(result['kpis']['current_receivables'], '150.00')

    def test_reversed_payments_not_collected(self):
        today=date.today()
        invoice=Invoice.objects.create(organization=self.org, number='INV-M14-B', customer=self.customer, property=self.property, project=self.project, status='issued', invoice_date=today, due_date=today+timedelta(days=30), customer_name_snapshot='Test Customer', project_title_snapshot='Sample Roof', total=Decimal('100'), created_by=self.user)
        from django.utils import timezone
        Payment.objects.create(organization=self.org,invoice=invoice,amount=Decimal('10'),payment_date=today,created_by=self.user,reversed_at=timezone.now())
        result=report_data(self.org,today,today)
        self.assertEqual(result['kpis']['collected'],'0.00')
        self.assertEqual(result['kpis']['current_receivables'],'100.00')

    def test_lead_cohort_conversion_is_zero_when_no_leads(self):
        today = date.today()
        result = report_data(self.org, today-timedelta(days=2), today)
        self.assertEqual(result['kpis']['lead_cohort_conversion_rate'], 0)
        self.assertEqual(result['kpis']['won_leads'], 0)
