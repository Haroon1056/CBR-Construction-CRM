"""Module 3A: pipeline correctness, race protection and workspace isolation."""
import json
from decimal import Decimal
from django.test import TestCase
from accounts.models import User, Organization, Membership
from apps.leads.models import Lead, LeadActivity
from .models import Opportunity


class PipelineTests(TestCase):
    BASE = '/api/pipeline/'

    @classmethod
    def setUpTestData(cls):
        cls.owner = User.objects.create_user(email='pipe-owner@example.com', password='Test-Pass123!', email_verified=True)
        cls.rep = User.objects.create_user(email='pipe-rep@example.com', password='Test-Pass123!', email_verified=True)
        cls.other = User.objects.create_user(email='pipe-other@example.com', password='Test-Pass123!', email_verified=True)
        cls.crew = User.objects.create_user(email='pipe-crew@example.com', password='Test-Pass123!', email_verified=True)
        cls.org = Organization.objects.create(name='Pipeline Alpha', created_by=cls.owner)
        cls.foreign = Organization.objects.create(name='Pipeline Beta', created_by=cls.other)
        cls.owner_m = Membership.objects.create(user=cls.owner, organization=cls.org, role='owner')
        cls.rep_m = Membership.objects.create(user=cls.rep, organization=cls.org, role='sales_rep')
        cls.other_m = Membership.objects.create(user=cls.other, organization=cls.foreign, role='owner')
        cls.crew_m = Membership.objects.create(user=cls.crew, organization=cls.org, role='crew')

    def lead(self, *, org=None, created_by=None, assigned_to=None, status='new', archived=False):
        from django.utils import timezone
        return Lead.objects.create(
            organization=org or self.org, created_by=created_by or self.owner,
            assigned_to=assigned_to, first_name='Demo', last_name='Roof',
            phone='5550000022', property_street='12 Street', property_city='Austin',
            property_state='TX', property_postal_code='78701', source='website',
            service_needed='roof_repair', status=status,
            archived_at=timezone.now() if archived else None,
        )

    def req(self, method, url, user=None, org=None, data=None):
        if user is not None:
            self.client.force_login(user)
        kwargs = {'HTTP_X_ORGANIZATION_ID': str((org or self.org).pk)}
        if data is None:
            return getattr(self.client, method)(url, **kwargs)
        return getattr(self.client, method)(url, data=json.dumps(data), content_type='application/json', **kwargs)

    def move(self, lead, *, user=None, expected='new', status='contacted', reason=None):
        data={'status':status,'expected_status':expected}
        if reason is not None:
            data['lost_reason']=reason
        return self.req('post', f'{self.BASE}{lead.pk}/move/', user or self.owner, data=data)

    def test_01_board_requires_login(self):
        self.assertEqual(self.req('get', self.BASE+'board/').status_code, 401)

    def test_02_board_uses_leads_not_duplicate_records(self):
        lead = self.lead()
        result = self.req('get', self.BASE+'board/', self.owner)
        self.assertEqual(result.status_code, 200, result.content)
        self.assertEqual(result.json()['total'], 1)
        self.assertEqual(result.json()['columns']['new'][0]['id'], str(lead.pk))
        self.assertIsNone(result.json()['columns']['new'][0]['estimated_value'])
        self.assertEqual(Opportunity.objects.count(), 0)

    def test_03_company_isolation_in_board_and_move(self):
        other = self.lead(org=self.foreign, created_by=self.other)
        self.assertEqual(self.req('get', self.BASE+'board/', self.owner).json()['total'], 0)
        self.assertEqual(self.move(other).status_code, 404)
        self.assertEqual(other.status, 'new')

    def test_04_representative_only_sees_owned_or_assigned(self):
        self.lead()
        ours=self.lead(assigned_to=self.rep_m)
        result=self.req('get', self.BASE+'board/', self.rep)
        self.assertEqual(result.json()['total'], 1)
        self.assertEqual(result.json()['columns']['new'][0]['id'], str(ours.pk))

    def test_05_crew_role_denied(self):
        self.assertEqual(self.req('get', self.BASE+'board/', self.crew).status_code, 403)

    def test_06_move_changes_same_lead_and_logs_activity(self):
        lead=self.lead()
        r=self.move(lead)
        self.assertEqual(r.status_code, 200, r.content)
        lead.refresh_from_db()
        self.assertEqual(lead.status, 'contacted')
        self.assertEqual(Lead.objects.count(), 1)
        act=LeadActivity.objects.get(lead=lead)
        self.assertEqual(act.changes['status'], {'from':'new','to':'contacted'})

    def test_07_stale_stage_fails_without_second_activity(self):
        lead=self.lead()
        self.assertEqual(self.move(lead).status_code, 200)
        self.assertEqual(self.move(lead).status_code, 409)
        self.assertEqual(lead.activities.count(), 1)

    def test_08_lost_requires_reason_and_records_closed_at(self):
        lead=self.lead()
        self.assertEqual(self.move(lead,status='lost').status_code, 400)
        self.assertEqual(self.move(lead,status='lost',reason='Price too high').status_code, 200)
        opp=Opportunity.objects.get(lead=lead)
        self.assertEqual(opp.lost_reason, 'Price too high')
        self.assertIsNotNone(opp.closed_at)

    def test_09_won_is_pipeline_only_and_records_close(self):
        lead=self.lead()
        self.assertEqual(self.move(lead,status='won').status_code, 200)
        self.assertEqual(lead.pipeline_opportunity.lost_reason, '')
        self.assertIsNotNone(lead.pipeline_opportunity.closed_at)

    def test_10_closed_reopen_manager_only(self):
        lead=self.lead(assigned_to=self.rep_m,status='won')
        self.assertEqual(self.move(lead,user=self.rep,expected='won').status_code, 403)
        self.assertEqual(self.move(lead,user=self.owner,expected='won').status_code, 200)
        self.assertIsNone(Opportunity.objects.get(lead=lead).closed_at)

    def test_11_unverified_cannot_write(self):
        lead=self.lead()
        self.owner.email_verified=False
        self.owner.save(update_fields=['email_verified'])
        self.assertEqual(self.move(lead).status_code, 403)

    def test_12_value_is_optional_and_validated(self):
        lead=self.lead()
        url=f'{self.BASE}{lead.pk}/details/'
        self.assertEqual(self.req('patch',url,self.owner,data={'estimated_value':'12000.50'}).status_code,200)
        self.assertEqual(Opportunity.objects.get(lead=lead).estimated_value,Decimal('12000.50'))
        for value in ['-1','12.345','NaN','1e5',[],True]:
            self.assertEqual(self.req('patch',url,self.owner,data={'estimated_value':value}).status_code,400)
        self.assertEqual(Opportunity.objects.get(lead=lead).estimated_value,Decimal('12000.50'))

    def test_13_archived_hidden_and_cannot_mutate(self):
        lead=self.lead(archived=True)
        self.assertEqual(self.req('get',self.BASE+'board/',self.owner).json()['total'],0)
        self.assertEqual(self.move(lead).status_code,404)
        self.assertEqual(self.req('patch', f'{self.BASE}{lead.pk}/details/', self.owner,
                                  data={'estimated_value':'1'}).status_code,404)

    def test_14_assignee_filter_does_not_cross_company(self):
        self.lead(assigned_to=self.rep_m)
        other=self.lead(org=self.foreign,created_by=self.other,assigned_to=self.other_m)
        url=self.BASE+'board/?assigned_to='+str(self.other_m.pk)
        self.assertEqual(self.req('get',url,self.owner).json()['total'],0)
        self.assertEqual(self.req('get',self.BASE+'board/?assigned_to=bad',self.owner).status_code,400)
        self.assertTrue(other.pk)

    def test_15_representative_cannot_edit_someone_elses_value(self):
        lead=self.lead()
        self.assertEqual(self.req('patch',f'{self.BASE}{lead.pk}/details/',self.rep,
                                  data={'estimated_value':'250'}).status_code,404)

    def test_16_stage_input_strict_and_no_unknown_fields(self):
        lead=self.lead()
        self.assertEqual(self.move(lead,status='unknown').status_code,400)
        self.assertEqual(self.req('post',f'{self.BASE}{lead.pk}/move/',self.owner,
                                  data={'status':'won','expected_status':'new','organization_id':'x'}).status_code,400)
        self.assertEqual(lead.activities.count(),0)
