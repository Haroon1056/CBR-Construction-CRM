"""Cross-company reporting, accurate full-query KPIs and Dashboard contracts."""
from datetime import timedelta
from decimal import Decimal
from django.test import TestCase
from django.utils import timezone

from accounts.models import User, Organization, Membership
from apps.leads.models import Lead
from .models import Opportunity


class PipelineReportingTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.owner = User.objects.create_user(email='pipeline-report-owner@example.com', password='TestPassword123!', email_verified=True)
        cls.other = User.objects.create_user(email='pipeline-report-other@example.com', password='TestPassword123!', email_verified=True)
        cls.rep = User.objects.create_user(email='pipeline-report-rep@example.com', password='TestPassword123!', email_verified=True)
        cls.org = Organization.objects.create(name='Reporting A', created_by=cls.owner)
        cls.foreign = Organization.objects.create(name='Reporting B', created_by=cls.other)
        Membership.objects.create(user=cls.owner, organization=cls.org, role='owner')
        Membership.objects.create(user=cls.other, organization=cls.foreign, role='owner')
        cls.rep_m = Membership.objects.create(user=cls.rep, organization=cls.org, role='sales_rep')

    def lead(self, name='Lead', *, status='new', org=None, creator=None, assignee=None, value=None, close_days=None, archived=False):
        lead = Lead.objects.create(
            organization=org or self.org, created_by=creator or self.owner,
            assigned_to=assignee, first_name=name, last_name='Roof',
            phone='5551002000', property_street='101 Test Rd', property_city='Austin',
            property_state='TX', property_postal_code='78701',
            source='website', service_needed='roof_repair', status=status,
            expected_close_date=(timezone.localdate() + timedelta(days=close_days)) if close_days is not None else None,
            archived_at=timezone.now() if archived else None,
        )
        if value is not None or status in ('won', 'lost'):
            Opportunity.objects.create(
                lead=lead, estimated_value=value,
                closed_at=timezone.now() if status in ('won', 'lost') else None,
            )
        return lead

    def board(self, user=None, **params):
        self.client.force_login(user or self.owner)
        return self.client.get('/api/pipeline/board/', data=params, HTTP_X_ORGANIZATION_ID=str(self.org.pk))

    def dashboard(self, user=None, period='7d'):
        self.client.force_login(user or self.owner)
        return self.client.get('/api/dashboard/overview/', {'period':period}, HTTP_X_ORGANIZATION_ID=str(self.org.pk))

    def test_01_empty_snapshot_zero_and_missing_average(self):
        s = self.board().json()['summary']
        self.assertEqual(s['total_opportunities'], 0)
        self.assertEqual(s['open_value'], '0.00')
        self.assertIsNone(s['average_open_value'])
        self.assertIsNone(s['win_rate'])

    def test_02_values_exclude_won_and_lost(self):
        self.lead(value=Decimal('50.00'))
        self.lead(status='won', value=Decimal('900.00'))
        self.lead(status='lost', value=Decimal('400.00'))
        s = self.board().json()['summary']
        self.assertEqual((s['open_value'], s['won_count'], s['lost_count']), ('50.00',1,1))
        self.assertEqual(s['win_rate'], 50.0)

    def test_03_unvalued_not_treated_as_a_valued_deal(self):
        self.lead()
        self.lead(value=Decimal('100.00'))
        s = self.board().json()['summary']
        self.assertEqual((s['open_count'],s['open_valued_count'],s['open_unvalued_count']), (2,1,1))
        self.assertEqual(s['average_open_value'], '100.00')

    def test_04_stage_total_correct(self):
        self.lead(status='contacted',value=Decimal('30.50'))
        self.lead(status='contacted',value=Decimal('19.50'))
        self.assertEqual(self.board().json()['summary']['stages']['contacted'], {'count':2,'amount':'50.00','valued':2})

    def test_05_forecast_requires_date_and_value(self):
        self.lead(value=Decimal('200.00'),close_days=15)
        self.lead(value=Decimal('300.00'),close_days=50)
        self.lead(value=Decimal('70.00'),close_days=-3)
        self.lead(value=Decimal('40.00'))
        self.lead(close_days=5)
        forecast = self.board().json()['summary']['forecast']
        self.assertEqual(forecast['next_30_days'], {'count':1,'amount':'200.00'})
        self.assertEqual(forecast['next_90_days'], {'count':2,'amount':'500.00'})
        self.assertEqual(forecast['overdue']['count'],1)
        self.assertEqual(forecast['no_expected_close_date']['count'],1)

    def test_06_forecast_excludes_closed(self):
        self.lead(status='won',value=Decimal('1000.00'),close_days=4)
        self.assertEqual(self.board().json()['summary']['forecast']['next_30_days']['amount'],'0.00')

    def test_07_company_and_archive_isolation(self):
        self.lead(value=Decimal('100.00'))
        self.lead(org=self.foreign,creator=self.other,value=Decimal('2000.00'))
        self.lead(archived=True,value=Decimal('300.00'))
        self.assertEqual(self.board().json()['summary']['open_value'],'100.00')

    def test_08_sales_rep_sees_only_accessible(self):
        self.lead(value=Decimal('100.00'))
        self.lead(assignee=self.rep_m,value=Decimal('25.00'))
        self.assertEqual(self.board(user=self.rep).json()['summary']['open_value'],'25.00')

    def test_09_search_filter_applies_to_report(self):
        self.lead(name='Abigail',value=Decimal('10.00'))
        self.lead(name='Benjamin',value=Decimal('40.00'))
        self.assertEqual(self.board(q='Abigail').json()['summary']['open_value'],'10.00')

    def test_10_summary_not_truncated_at_card_limit(self):
        from unittest.mock import patch
        for n in range(3): self.lead(name=f'Lead{n}',value=Decimal('10.00'))
        with patch('apps.pipeline.views.MAX_BOARD', 1):
            result = self.board().json()
        self.assertEqual(result['shown'], 1)
        self.assertEqual(result['summary']['total_opportunities'],3)
        self.assertEqual(result['summary']['open_value'],'30.00')

    def test_11_dashboard_period_wins_and_pipeline_snapshot(self):
        self.lead(status='won',value=Decimal('900.00'))
        self.lead(value=Decimal('90.00'))
        m=self.dashboard().json()['business_metrics']
        self.assertEqual(m['won_deals']['value'],1)
        self.assertEqual(m['pipeline_value']['value'],'90.00')
        self.assertEqual(m['pipeline_value']['currency'],'USD')

    def test_12_dashboard_excludes_closed_outside_period(self):
        lead=self.lead(status='won',value=Decimal('20.00'))
        Opportunity.objects.filter(pk=lead.pk).update(closed_at=timezone.now()-timedelta(days=35))
        m=self.dashboard().json()['business_metrics']
        self.assertEqual(m['won_deals']['value'],0)

    def test_13_dashboard_company_isolation(self):
        self.lead(org=self.foreign,creator=self.other,value=Decimal('999.00'))
        self.lead(value=Decimal('5.00'))
        self.assertEqual(self.dashboard().json()['business_metrics']['pipeline_value']['value'],'5.00')

    def test_14_dashboard_sales_rep_restricted_money(self):
        self.lead(value=Decimal('5.00'))
        m=self.dashboard(user=self.rep).json()['business_metrics']
        self.assertEqual(m['pipeline_value']['status'],'restricted')
        self.assertEqual(m['won_deals']['status'],'restricted')

    def test_15_dashboard_archived_excluded(self):
        self.lead(value=Decimal('100.00'),archived=True)
        self.assertEqual(self.dashboard().json()['business_metrics']['pipeline_value']['value'],'0.00')

    def test_16_dashboard_won_without_close_at_not_counted(self):
        lead = self.lead(status='won',value=Decimal('100.00'))
        Opportunity.objects.filter(pk=lead.pk).update(closed_at=None)
        self.assertEqual(self.dashboard().json()['business_metrics']['won_deals']['value'],0)
