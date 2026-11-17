"""Module 3C2: browser-client optimistic concurrency and faithful Pipeline history.

These tests augment the existing 285-test suite; they don't rewrite prior tests.
"""
import json
from datetime import date
from decimal import Decimal
from django.test import TestCase
from django.utils import timezone
from accounts.models import User, Organization, Membership
from apps.leads.models import Lead, LeadActivity
from apps.pipeline.models import Opportunity


class PipelineVersionTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.owner = User.objects.create_user(email='hardening-owner@example.com', password='TestPassword123!', email_verified=True)
        cls.rep = User.objects.create_user(email='hardening-rep@example.com', password='TestPassword123!', email_verified=True)
        cls.other = User.objects.create_user(email='hardening-other@example.com', password='TestPassword123!', email_verified=True)
        cls.org = Organization.objects.create(name='Hardening Alpha', created_by=cls.owner)
        cls.foreign = Organization.objects.create(name='Hardening Beta', created_by=cls.other)
        cls.owner_m = Membership.objects.create(user=cls.owner, organization=cls.org, role='owner')
        cls.rep_m = Membership.objects.create(user=cls.rep, organization=cls.org, role='sales_rep')
        cls.other_m = Membership.objects.create(user=cls.other, organization=cls.foreign, role='owner')

    def lead(self, **kwargs):
        attrs = dict(organization=self.org, created_by=self.owner, first_name='Stale', last_name='Client',
                     phone='5550000012', property_street='12 Roof Ave', property_city='Austin',
                     property_state='Texas', property_postal_code='78701',
                     source='website', service_needed='roof_repair', status='new')
        attrs.update(kwargs)
        return Lead.objects.create(**attrs)

    def request(self, method, path, data=None, user=None):
        self.client.force_login(user or self.owner)
        headers = {'HTTP_X_ORGANIZATION_ID': str(self.org.pk)}
        if data is None:
            return getattr(self.client, method)(path, **headers)
        return getattr(self.client, method)(path, data=json.dumps(data), content_type='application/json', **headers)

    def detail(self, lead, payload):
        return self.request('patch', f'/api/pipeline/{lead.pk}/details/', payload)

    def move(self, lead, to, *, expected='new', token=None, reason=''):
        payload = {'status': to, 'expected_status': expected}
        if token is not None:
            payload['expected_updated_at'] = token
        if to == 'lost':
            payload['lost_reason'] = reason
        return self.request('post', f'/api/pipeline/{lead.pk}/move/', payload)

    def versions(self, lead):
        r = self.request('get', f'/api/pipeline/{lead.pk}/details/')
        self.assertEqual(r.status_code, 200, r.content)
        return r.json()['lead']

    def test_01_new_board_card_exposes_none_opportunity_version(self):
        lead = self.lead()
        r = self.request('get', '/api/pipeline/board/')
        self.assertEqual(r.status_code, 200)
        card = r.json()['columns']['new'][0]
        self.assertEqual(card['id'], str(lead.pk))
        self.assertIsNone(card['opportunity_updated_at'])
        self.assertTrue(card['updated_at'])

    def test_02_first_value_save_accepts_null_opportunity_version(self):
        lead = self.lead(); v = self.versions(lead)
        r = self.detail(lead, {'estimated_value': '2000.00',
                                'expected_updated_at': v['updated_at'],
                                'expected_opportunity_updated_at': None})
        self.assertEqual(r.status_code, 200, r.content)
        self.assertEqual(r.json()['lead']['estimated_value'], '2000.00')
        self.assertTrue(r.json()['lead']['opportunity_updated_at'])

    def test_03_value_and_date_with_both_current_versions(self):
        lead = self.lead(); opp = Opportunity.objects.create(lead=lead, estimated_value=Decimal('100.00'))
        v = self.versions(lead)
        r = self.detail(lead, {'estimated_value': '350.00', 'expected_close_date': '2027-01-10',
                               'expected_updated_at': v['updated_at'],
                               'expected_opportunity_updated_at': v['opportunity_updated_at']})
        self.assertEqual(r.status_code, 200, r.content)
        lead.refresh_from_db(); opp.refresh_from_db()
        self.assertEqual(lead.expected_close_date, date(2027, 1, 10))
        self.assertEqual(opp.estimated_value, Decimal('350.00'))

    def test_04_stale_lead_rejected_without_writes(self):
        lead = self.lead(); v = self.versions(lead)
        lead.first_name = 'Edited elsewhere'; lead.save(update_fields=['first_name', 'updated_at'])
        r = self.detail(lead, {'expected_close_date': '2027-02-10',
                               'expected_updated_at': v['updated_at'],
                               'expected_opportunity_updated_at': None})
        self.assertEqual(r.status_code, 409, r.content)
        lead.refresh_from_db(); self.assertIsNone(lead.expected_close_date)
        self.assertEqual(lead.activities.count(), 0)

    def test_05_stale_opportunity_rejected_without_overwriting_value(self):
        lead = self.lead(); opp = Opportunity.objects.create(lead=lead, estimated_value=Decimal('100.00'))
        v = self.versions(lead)
        opp.estimated_value = Decimal('300.00'); opp.save(update_fields=['estimated_value', 'updated_at'])
        r = self.detail(lead, {'estimated_value': '200.00',
                               'expected_updated_at': v['updated_at'],
                               'expected_opportunity_updated_at': v['opportunity_updated_at']})
        self.assertEqual(r.status_code, 409, r.content)
        opp.refresh_from_db(); self.assertEqual(opp.estimated_value, Decimal('300.00'))
        self.assertEqual(lead.activities.count(), 0)

    def test_06_bad_version_shapes_rejected(self):
        lead = self.lead()
        self.assertEqual(self.detail(lead, {'estimated_value': '1', 'expected_updated_at': 999}).status_code, 400)
        self.assertEqual(self.detail(lead, {'estimated_value': '1', 'expected_opportunity_updated_at': []}).status_code, 400)
        self.assertEqual(self.move(lead, 'contacted', token='x'*65).status_code, 400)
        self.assertFalse(Opportunity.objects.filter(lead=lead).exists())

    def test_07_stage_move_using_current_version(self):
        lead = self.lead(); v = self.versions(lead)
        r = self.move(lead, 'contacted', token=v['updated_at'])
        self.assertEqual(r.status_code, 200, r.content)
        lead.refresh_from_db(); self.assertEqual(lead.status, 'contacted')
        activity = lead.activities.get()
        self.assertEqual(activity.changes['status'], {'from':'new', 'to':'contacted'})

    def test_08_same_stage_but_stale_version_rejected(self):
        lead = self.lead(); v = self.versions(lead)
        lead.priority = 'high'; lead.save(update_fields=['priority', 'updated_at'])
        r = self.move(lead, 'contacted', token=v['updated_at'])
        self.assertEqual(r.status_code, 409, r.content)
        lead.refresh_from_db(); self.assertEqual(lead.status, 'new')
        self.assertEqual(lead.activities.count(), 0)

    def test_09_legacy_move_remains_compatible(self):
        lead = self.lead()
        self.assertEqual(self.move(lead, 'contacted').status_code, 200)

    def test_10_lost_closure_preserves_reason(self):
        lead = self.lead(); v = self.versions(lead)
        self.assertEqual(self.move(lead, 'lost', token=v['updated_at'], reason='Price too high').status_code, 200)
        opp = Opportunity.objects.get(lead=lead)
        self.assertEqual(opp.lost_reason, 'Price too high')
        self.assertIsNotNone(opp.closed_at)

    def test_11_activity_records_before_and_after_value_and_date(self):
        lead = self.lead(expected_close_date=date(2027, 1, 1))
        Opportunity.objects.create(lead=lead, estimated_value=Decimal('100.00'))
        v = self.versions(lead)
        self.assertEqual(self.detail(lead, {'estimated_value': '250.00', 'expected_close_date': '2027-02-01',
                                           'expected_updated_at': v['updated_at'],
                                           'expected_opportunity_updated_at': v['opportunity_updated_at']}).status_code, 200)
        entries = list(LeadActivity.objects.filter(lead=lead))
        self.assertEqual(len(entries), 1)
        detail = entries[0].changes['details']
        self.assertEqual(detail['estimated_value'], {'from':'100.00', 'to':'250.00'})
        self.assertEqual(detail['expected_close_date'], {'from':'2027-01-01', 'to':'2027-02-01'})

    def test_12_no_op_save_does_not_write_activity(self):
        lead = self.lead(); opp = Opportunity.objects.create(lead=lead, estimated_value=Decimal('100.00'))
        v = self.versions(lead)
        r = self.detail(lead, {'estimated_value': '100.00', 'expected_updated_at': v['updated_at'],
                               'expected_opportunity_updated_at': v['opportunity_updated_at']})
        self.assertEqual(r.status_code, 200, r.content)
        opp.refresh_from_db(); self.assertEqual(opp.estimated_value, Decimal('100.00'))
        self.assertEqual(lead.activities.count(), 0)

    def test_13_foreign_organization_cannot_read_or_write(self):
        lead = self.lead(organization=self.foreign, created_by=self.other)
        self.assertEqual(self.request('get', f'/api/pipeline/{lead.pk}/details/').status_code, 404)
        self.assertEqual(self.detail(lead, {'estimated_value': '1', 'expected_updated_at': 'anything'}).status_code, 404)

    def test_14_sales_rep_cannot_modify_unassigned_others_lead(self):
        lead = self.lead()
        self.client.force_login(self.rep)
        r = self.request('patch', f'/api/pipeline/{lead.pk}/details/', {'estimated_value':'1'}, user=self.rep)
        self.assertEqual(r.status_code, 404)

    def test_15_archived_lead_cannot_modify_even_with_version(self):
        lead = self.lead(archived_at=timezone.now()); v = lead.updated_at.isoformat()
        self.assertEqual(self.detail(lead, {'estimated_value': '1', 'expected_updated_at': v}).status_code, 404)
        self.assertEqual(self.move(lead, 'contacted', token=v).status_code, 404)
