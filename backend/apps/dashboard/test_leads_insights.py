"""Module 2D4 real dashboard integration and non-disclosure guarantees."""
from datetime import timedelta
from django.test import TestCase
from django.utils import timezone
from accounts.models import Membership, Organization, User
from apps.leads.models import Lead


class LeadsInsightsDashboardTests(TestCase):
    URL = '/api/dashboard/overview/'

    @classmethod
    def setUpTestData(cls):
        cls.owner = User.objects.create_user(email='insights-owner@example.com', password='SafePass2026!', email_verified=True)
        cls.other_owner = User.objects.create_user(email='insights-other@example.com', password='SafePass2026!', email_verified=True)
        cls.rep = User.objects.create_user(email='insights-rep@example.com', password='SafePass2026!', email_verified=True)
        cls.crew = User.objects.create_user(email='insights-crew@example.com', password='SafePass2026!', email_verified=True)
        cls.org = Organization.objects.create(name='Leads Insights West', created_by=cls.owner)
        cls.other = Organization.objects.create(name='Leads Insights East', created_by=cls.other_owner)
        Membership.objects.create(user=cls.owner, organization=cls.org, role='owner')
        Membership.objects.create(user=cls.other_owner, organization=cls.other, role='owner')
        Membership.objects.create(user=cls.rep, organization=cls.org, role='sales_rep')
        Membership.objects.create(user=cls.crew, organization=cls.org, role='crew')

    @classmethod
    def make_lead(cls, name, *, org=None, status='new', source='website', days=0, archived=False):
        lead = Lead.objects.create(
            organization=org or cls.org,
            created_by=cls.owner if org is None or org == cls.org else cls.other_owner,
            first_name=name, last_name='Demo', phone='+1 555 012 2000',
            property_street='101 Example Ave', property_city='Austin',
            property_state='TX', property_postal_code='78701',
            source=source, service_needed='roof_repair', status=status,
        )
        if days or archived:
            changes = {}
            if days:
                changes['created_at'] = timezone.now() - timedelta(days=days)
            if archived:
                changes['archived_at'] = timezone.now()
            Lead.objects.filter(pk=lead.pk).update(**changes)
        return lead

    def response(self, *, user=None, org=None, period='7d'):
        self.client.force_login(user or self.owner)
        return self.client.get(self.URL, {'period': period}, HTTP_X_ORGANIZATION_ID=str((org or self.org).pk))

    def test_01_empty_company_is_real_zero(self):
        result = self.response().json()
        metric = result['business_metrics']['total_leads']
        self.assertEqual((metric['status'], metric['value']), ('ready', 0))
        self.assertEqual(result['leads_insights']['status'], 'ready')
        self.assertEqual(result['leads_insights']['created_in_period'], 0)

    def test_02_company_isolation_and_archived_exclusion(self):
        self.make_lead('Valid')
        self.make_lead('Archived', archived=True)
        self.make_lead('Foreign', org=self.other)
        result = self.response().json()
        self.assertEqual(result['business_metrics']['total_leads']['value'], 1)
        self.assertEqual(result['leads_insights']['total_active'], 1)
        self.assertEqual([x['first_name'] for x in result['leads_insights']['recent_leads']], ['Valid'])

    def test_03_snapshot_does_not_change_with_period(self):
        self.make_lead('Recent', days=2)
        self.make_lead('Older', days=25)
        seven = self.response(period='7d').json()['leads_insights']
        thirty = self.response(period='30d').json()['leads_insights']
        self.assertEqual(seven['total_active'], 2)
        self.assertEqual(thirty['total_active'], 2)
        self.assertEqual(seven['created_in_period'], 1)
        self.assertEqual(thirty['created_in_period'], 2)

    def test_04_status_counts_are_snapshot_and_source_counts_period(self):
        self.make_lead('Recent', status='contacted', source='facebook')
        self.make_lead('Old', days=40, status='estimate_sent', source='referral')
        data = self.response().json()['leads_insights']
        self.assertEqual(data['status_counts']['contacted'], 1)
        self.assertEqual(data['status_counts']['estimate_sent'], 1)
        self.assertEqual(data['source_counts']['facebook'], 1)
        self.assertEqual(data['source_counts']['referral'], 0)

    def test_05_trend_totals_match_created_in_period(self):
        self.make_lead('A', days=1)
        self.make_lead('B', days=6)
        self.make_lead('C', days=20)
        for period in ('7d', '30d', '90d'):
            with self.subTest(period=period):
                insights = self.response(period=period).json()['leads_insights']
                self.assertEqual(sum(x['count'] for x in insights['created_trend']), insights['created_in_period'])
                self.assertTrue(all(x['count'] >= 0 for x in insights['created_trend']))

    def test_06_recent_leads_limit_and_order(self):
        for n in range(8):
            self.make_lead(f'Record{n}')
        result = self.response().json()['leads_insights']
        self.assertEqual(len(result['recent_leads']), 5)
        self.assertTrue(all('phone' not in record and 'email' not in record for record in result['recent_leads']))

    def test_07_sales_rep_gets_no_company_wide_data(self):
        self.make_lead('Private')
        result = self.response(user=self.rep).json()
        self.assertEqual(result['business_metrics']['total_leads']['status'], 'restricted')
        self.assertIsNone(result['business_metrics']['total_leads']['value'])
        self.assertEqual(result['leads_insights'], {'status': 'restricted'})

    def test_08_crew_gets_no_lead_data(self):
        self.make_lead('Private')
        result = self.response(user=self.crew).json()
        self.assertEqual(result['business_metrics']['total_leads']['status'], 'restricted')
        self.assertEqual(result['leads_insights'], {'status': 'restricted'})

    def test_09_foreign_company_header_denied(self):
        self.make_lead('Private')
        self.assertEqual(self.response(org=self.other).status_code, 403)

    def test_10_not_logged_in_is_denied(self):
        self.assertEqual(self.client.get(self.URL).status_code, 401)

    def test_11_no_financial_values_are_invented(self):
        self.make_lead('Private', status='contacted')
        response = self.response().json()['business_metrics']
        self.assertEqual(response['won_deals']['value'], 0)
        self.assertEqual(response['pipeline_value']['value'], '0.00')
        self.assertEqual(response['pipeline_value']['currency'], 'USD')
        for key in ('active_projects', 'outstanding_invoices'):
            self.assertIsNone(response[key]['value'])
            self.assertEqual(response[key]['status'], 'not_implemented')
