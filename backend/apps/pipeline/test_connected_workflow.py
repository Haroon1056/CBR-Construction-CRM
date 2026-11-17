"""Module 3C1: real workflows across Leads, Pipeline and Dashboard."""
import json
from datetime import timedelta
from decimal import Decimal
from django.test import TestCase
from django.utils import timezone

from accounts.models import User, Organization, Membership
from apps.leads.models import Lead, LeadActivity
from apps.pipeline.models import Opportunity


class ConnectedWorkflowTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.owner=User.objects.create_user(email='workflow-owner@example.com',password='TestPassword123!',email_verified=True)
        cls.other=User.objects.create_user(email='workflow-other@example.com',password='TestPassword123!',email_verified=True)
        cls.rep=User.objects.create_user(email='workflow-rep@example.com',password='TestPassword123!',email_verified=True)
        cls.org=Organization.objects.create(name='Workflows A',created_by=cls.owner)
        cls.foreign=Organization.objects.create(name='Workflows B',created_by=cls.other)
        cls.owner_m=Membership.objects.create(user=cls.owner,organization=cls.org,role='owner')
        cls.other_m=Membership.objects.create(user=cls.other,organization=cls.foreign,role='owner')
        cls.rep_m=Membership.objects.create(user=cls.rep,organization=cls.org,role='sales_rep')

    def lead(self,*,org=None,by=None,assignee=None,status='new',date=None):
        return Lead.objects.create(organization=org or self.org,created_by=by or self.owner,assigned_to=assignee,
            first_name='Workflow',last_name='Demo',phone='5552223344',
            property_street='101 Example Way',property_city='Austin',property_state='Texas',
            property_postal_code='78701',source='website',service_needed='roof_repair',
            status=status,expected_close_date=date)

    def req(self,method,url,data=None,*,user=None,org=None):
        self.client.force_login(user or self.owner)
        kwargs={'HTTP_X_ORGANIZATION_ID':str((org or self.org).pk)}
        if data is None:return getattr(self.client,method)(url,**kwargs)
        return getattr(self.client,method)(url,data=json.dumps(data),content_type='application/json',**kwargs)

    def lead_patch(self,lead,data,**kwargs):return self.req('patch',f'/api/leads/{lead.pk}/',data,**kwargs)
    def details(self,lead,data,**kwargs):return self.req('patch',f'/api/pipeline/{lead.pk}/details/',data,**kwargs)
    def move(self,lead,to,expected='new',reason=None,**kwargs):
        payload={'status':to,'expected_status':expected}
        if reason is not None:payload['lost_reason']=reason
        return self.req('post',f'/api/pipeline/{lead.pk}/move/',payload,**kwargs)

    def bulk(self,leads,value):
        return self.req('post','/api/leads/bulk/',{
            'ids':[str(x.pk) for x in leads], 'action':'status','value':value})

    def test_01_lead_open_stage_syncs_existing_opportunity(self):
        lead=self.lead()
        opp=Opportunity.objects.create(lead=lead,estimated_value=Decimal('350.00'))
        before=opp.stage_changed_at
        r=self.lead_patch(lead,{'status':'contacted'})
        self.assertEqual(r.status_code,200,r.content)
        opp.refresh_from_db();lead.refresh_from_db()
        self.assertEqual(lead.status,'contacted')
        self.assertGreaterEqual(opp.stage_changed_at,before)
        self.assertEqual(opp.estimated_value,Decimal('350.00'))
        board=self.req('get','/api/pipeline/board/').json()
        self.assertEqual(board['summary']['stages']['contacted']['count'],1)
        self.assertEqual(board['summary']['open_value'],'350.00')

    def test_02_lead_cannot_close_lost_without_reason(self):
        lead=self.lead()
        r=self.lead_patch(lead,{'status':'lost'})
        self.assertEqual(r.status_code,400,r.content)
        lead.refresh_from_db();self.assertEqual(lead.status,'new')
        self.assertFalse(Opportunity.objects.filter(lead=lead).exists())

    def test_03_lead_cannot_close_won(self):
        lead=self.lead()
        self.assertEqual(self.lead_patch(lead,{'status':'won'}).status_code,400)

    def test_04_lead_cannot_reopen_won(self):
        lead=self.lead(status='won')
        Opportunity.objects.create(lead=lead,closed_at=timezone.now())
        self.assertEqual(self.lead_patch(lead,{'status':'contacted'}).status_code,400)
        self.assertEqual(self.lead_patch(lead,{'first_name':'Updated','status':'won'}).status_code,200)
        lead.refresh_from_db();self.assertEqual(lead.status,'won')

    def test_05_bulk_rejects_lost_target(self):
        lead=self.lead()
        self.assertEqual(self.bulk([lead],'lost').status_code,400)
        lead.refresh_from_db();self.assertEqual(lead.status,'new')

    def test_06_bulk_rejects_all_when_any_closed(self):
        open_lead=self.lead()
        closed=self.lead(status='lost')
        r=self.bulk([open_lead,closed],'contacted')
        self.assertEqual(r.status_code,409,r.content)
        open_lead.refresh_from_db();closed.refresh_from_db()
        self.assertEqual(open_lead.status,'new')
        self.assertEqual(closed.status,'lost')

    def test_07_bulk_stage_updates_pipeline_metadata(self):
        lead=self.lead()
        opp=Opportunity.objects.create(lead=lead,estimated_value=Decimal('12.00'))
        result=self.bulk([lead],'inspection_scheduled')
        self.assertEqual(result.status_code,200,result.content)
        opp.refresh_from_db();lead.refresh_from_db()
        self.assertEqual(lead.status,'inspection_scheduled')
        self.assertIsNone(opp.closed_at)
        self.assertEqual(self.req('get','/api/pipeline/board/').json()['summary']['stages']['inspection_scheduled']['count'],1)

    def test_08_pipeline_update_value_and_date_reflects_dashboard_and_leads(self):
        lead=self.lead()
        due=(timezone.localdate()+timedelta(days=18)).isoformat()
        r=self.details(lead,{'estimated_value':'1200.50','expected_close_date':due})
        self.assertEqual(r.status_code,200,r.content)
        lead.refresh_from_db();self.assertEqual(str(lead.expected_close_date),due)
        opp=Opportunity.objects.get(lead=lead)
        self.assertEqual(opp.estimated_value,Decimal('1200.50'))
        self.assertEqual(self.req('get',f'/api/leads/{lead.pk}/').json()['lead']['expected_close_date'],due)
        board=self.req('get','/api/pipeline/board/').json()['summary']
        self.assertEqual(board['open_value'],'1200.50')
        self.assertEqual(board['forecast']['next_30_days']['amount'],'1200.50')
        dashboard=self.req('get','/api/dashboard/overview/?period=7d').json()['business_metrics']
        self.assertEqual(dashboard['pipeline_value']['value'],'1200.50')
        logs=list(LeadActivity.objects.filter(lead=lead))
        self.assertEqual(len(logs),1)
        self.assertEqual(set(logs[0].changes['fields']),{'estimated_value','expected_close_date'})

    def test_09_bad_date_no_partial_value_writes(self):
        lead=self.lead()
        for date in ['2026-13-02','21/10/2026','2026-02-30',23,True]:
            r=self.details(lead,{'estimated_value':'99.00','expected_close_date':date})
            self.assertEqual(r.status_code,400,r.content)
        self.assertFalse(Opportunity.objects.filter(lead=lead).exists())

    def test_10_clear_date_without_changing_saved_value(self):
        lead=self.lead(date=timezone.localdate()+timedelta(days=10))
        Opportunity.objects.create(lead=lead,estimated_value=Decimal('100.00'))
        r=self.details(lead,{'expected_close_date':None})
        self.assertEqual(r.status_code,200,r.content)
        lead.refresh_from_db();self.assertIsNone(lead.expected_close_date)
        self.assertEqual(lead.pipeline_opportunity.estimated_value,Decimal('100.00'))

    def test_11_pipeline_closed_with_reason_updates_lead_and_history(self):
        lead=self.lead()
        r=self.move(lead,'lost',reason='Customer selected another contractor')
        self.assertEqual(r.status_code,200,r.content)
        lead.refresh_from_db();self.assertEqual(lead.status,'lost')
        self.assertIsNotNone(lead.pipeline_opportunity.closed_at)
        self.assertEqual(lead.pipeline_opportunity.lost_reason,'Customer selected another contractor')
        self.assertEqual(self.req('get','/api/pipeline/board/').json()['summary']['lost_count'],1)
        self.assertEqual(self.req('get',f'/api/leads/{lead.pk}/activity/').status_code,200)

    def test_12_no_cross_tenant_or_unassigned_rep_edit(self):
        lead=self.lead(org=self.foreign,by=self.other)
        self.assertEqual(self.details(lead,{'expected_close_date':'2027-01-01'}).status_code,404)
        own=self.lead()
        self.assertEqual(self.details(own,{'estimated_value':'100'},user=self.rep).status_code,404)
        self.assertFalse(Opportunity.objects.exists())
