"""Module 2D3: bulk actions must be atomic, authorized and company-isolated."""
import json
from uuid import uuid4

from django.test import TestCase
from accounts.models import User, Organization, Membership
from .models import Lead, LeadActivity


class BulkLeadsTests(TestCase):
    URL = '/api/leads/bulk/'

    @classmethod
    def setUpTestData(cls):
        cls.owner = User.objects.create_user(email='bulk-owner@example.com', password='SafePass2026!', email_verified=True)
        cls.rep = User.objects.create_user(email='bulk-rep@example.com', password='SafePass2026!', email_verified=True)
        cls.outsider = User.objects.create_user(email='bulk-outside@example.com', password='SafePass2026!', email_verified=True)
        cls.unverified = User.objects.create_user(email='bulk-notverified@example.com', password='SafePass2026!', email_verified=False)
        cls.org = Organization.objects.create(name='Bulk East', created_by=cls.owner)
        cls.other_org = Organization.objects.create(name='Bulk West', created_by=cls.outsider)
        cls.owner_m = Membership.objects.create(user=cls.owner, organization=cls.org, role='owner')
        cls.rep_m = Membership.objects.create(user=cls.rep, organization=cls.org, role='sales_rep')
        cls.outside_m = Membership.objects.create(user=cls.outsider, organization=cls.other_org, role='owner')
        cls.unverified_m = Membership.objects.create(user=cls.unverified, organization=cls.org, role='admin')
        cls.first = cls.make_lead('Alpha', cls.org, cls.owner)
        cls.second = cls.make_lead('Beta', cls.org, cls.owner)
        cls.foreign = cls.make_lead('Foreign', cls.other_org, cls.outsider)

    @staticmethod
    def make_lead(name, org, actor):
        return Lead.objects.create(
            organization=org, created_by=actor, first_name=name, last_name='Sample',
            phone='+1 555 012 3456', phone_digits='15550123456',
            property_street='11 Demo Road', property_city='Austin',
            property_state='TX', property_postal_code='78701',
            source='website', service_needed='roof_repair',
        )

    def submit(self, action='priority', value='high', ids=None, *, user=None, org=None, extra=None):
        self.client.force_login(user or self.owner)
        payload = {'ids': ids if ids is not None else [str(self.first.pk), str(self.second.pk)],
                   'action': action, 'value': value}
        if extra:
            payload.update(extra)
        return self.client.post(self.URL, data=json.dumps(payload),
                                content_type='application/json',
                                HTTP_X_ORGANIZATION_ID=str((org or self.org).pk))

    def test_01_priority_updates_and_activity(self):
        response = self.submit()
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(response.json()['updated'], 2)
        self.assertEqual(Lead.objects.filter(organization=self.org, priority='high').count(), 2)
        self.assertEqual(LeadActivity.objects.filter(event_type='updated').count(), 2)

    def test_02_status_transition_logs_real_values(self):
        response = self.submit('status', 'contacted')
        self.assertEqual(response.status_code, 200, response.content)
        event = LeadActivity.objects.get(lead=self.first)
        self.assertEqual(event.event_type, 'status_changed')
        self.assertEqual(event.changes['status'], {'from': 'new', 'to': 'contacted'})
        self.assertIn('Contacted', event.summary)

    def test_03_reject_won_without_mutation(self):
        response = self.submit('status', 'won')
        self.assertEqual(response.status_code, 400)
        self.assertFalse(LeadActivity.objects.exists())
        self.first.refresh_from_db()
        self.assertEqual(self.first.status, 'new')

    def test_04_assignment_to_company_member_and_unassigned(self):
        assigned = self.submit('assign', str(self.rep_m.pk))
        self.assertEqual(assigned.status_code, 200, assigned.content)
        self.first.refresh_from_db()
        self.assertEqual(self.first.assigned_to_id, self.rep_m.pk)
        cleared = self.submit('assign', None)
        self.assertEqual(cleared.status_code, 200, cleared.content)
        self.first.refresh_from_db()
        self.assertIsNone(self.first.assigned_to_id)

    def test_05_foreign_assignee_denied(self):
        response = self.submit('assign', str(self.outside_m.pk))
        self.assertEqual(response.status_code, 400)
        self.assertEqual(LeadActivity.objects.count(), 0)

    def test_06_foreign_lead_rolls_back_entire_batch(self):
        response = self.submit(ids=[str(self.first.pk), str(self.foreign.pk)])
        self.assertEqual(response.status_code, 409)
        self.first.refresh_from_db()
        self.assertEqual(self.first.priority, 'medium')
        self.assertFalse(LeadActivity.objects.exists())

    def test_07_archived_lead_rejects_entire_batch(self):
        from django.utils import timezone
        self.second.archived_at = timezone.now()
        self.second.save(update_fields=['archived_at'])
        response = self.submit()
        self.assertEqual(response.status_code, 409)
        self.first.refresh_from_db()
        self.assertEqual(self.first.priority, 'medium')

    def test_08_rep_cannot_bulk_update(self):
        response = self.submit(user=self.rep)
        self.assertEqual(response.status_code, 403)

    def test_09_unverified_manager_cannot_bulk_update(self):
        response = self.submit(user=self.unverified)
        self.assertEqual(response.status_code, 403)

    def test_10_foreign_org_header_rejected(self):
        response = self.submit(org=self.other_org)
        self.assertEqual(response.status_code, 403)

    def test_11_invalid_ids_duplicate_and_limit_rejected(self):
        for ids in ([], [str(self.first.pk)]*2, ['not-a-uuid'], [str(uuid4())]*51):
            with self.subTest(size=len(ids)):
                self.assertEqual(self.submit(ids=ids).status_code, 400)
        self.assertFalse(LeadActivity.objects.exists())

    def test_12_unknown_payload_key_rejected(self):
        response = self.submit(extra={'organization_id': str(self.other_org.pk)})
        self.assertEqual(response.status_code, 400)

    def test_13_archive_requires_true_and_logs(self):
        self.assertEqual(self.submit('archive', False).status_code, 400)
        response = self.submit('archive', True)
        self.assertEqual(response.status_code, 200, response.content)
        self.first.refresh_from_db()
        self.assertIsNotNone(self.first.archived_at)
        self.assertEqual(LeadActivity.objects.filter(event_type='archived').count(), 2)

    def test_14_noop_does_not_create_fake_activity(self):
        response = self.submit('priority', 'medium')
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(response.json()['updated'], 0)
        self.assertEqual(response.json()['unchanged'], 2)
        self.assertFalse(LeadActivity.objects.exists())

    def test_15_no_query_wide_selection(self):
        response = self.submit(ids=None, extra={'select_all': True})
        self.assertEqual(response.status_code, 400)

    def test_16_reject_unsupported_methods(self):
        self.client.force_login(self.owner)
        self.assertEqual(self.client.get(self.URL, HTTP_X_ORGANIZATION_ID=str(self.org.pk)).status_code, 405)
