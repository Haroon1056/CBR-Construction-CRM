"""Explicit Won Lead -> existing Customer linkage, with no silent merges."""
import json
from django.test import TestCase
from accounts.models import Membership, Organization, User
from apps.customers.models import Customer, CustomerProperty, CustomerEvent
from apps.leads.models import Lead, LeadActivity


class ExplicitCustomerLinkTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.owner = User.objects.create_user(email='link-owner@example.com', password='StrongPass#123', email_verified=True)
        cls.other = User.objects.create_user(email='link-other@example.com', password='StrongPass#123', email_verified=True)
        cls.org = Organization.objects.create(name='Explicit Link Org', created_by=cls.owner)
        cls.other_org = Organization.objects.create(name='Other Link Org', created_by=cls.other)
        Membership.objects.create(user=cls.owner, organization=cls.org, role='owner')
        Membership.objects.create(user=cls.other, organization=cls.other_org, role='owner')

    def setUp(self):
        self.client.force_login(self.owner)
        self.headers = {'HTTP_X_ORGANIZATION_ID': str(self.org.pk)}

    def create_lead(self, status='won', **kwargs):
        values = dict(organization=self.org, created_by=self.owner, first_name='Alice', last_name='Miller',
            phone='5551234567', phone_digits='5551234567', email='alice-link@example.com',
            property_street='123 Oak St', property_city='Austin', property_state='TX',
            property_postal_code='78701', source='website', service_needed='roof_repair', status=status)
        values.update(kwargs)
        return Lead.objects.create(**values)

    def create_customer(self, **kwargs):
        values = dict(organization=self.org, created_by=self.owner, first_name='Alice', last_name='Miller',
            phone='5551234567', phone_digits='5551234567', email='alice-link@example.com',
            email_key='alice-link@example.com')
        values.update(kwargs)
        return Customer.objects.create(**values)

    def convert(self, lead, existing=None):
        payload = {'lead_id': str(lead.pk)}
        if existing is not None:
            payload['existing_customer_id'] = str(existing)
        return self.client.post('/api/customers/convert/', data=json.dumps(payload), content_type='application/json', **self.headers)

    def test_matching_direct_customer_requires_explicit_confirmation(self):
        lead = self.create_lead()
        existing = self.create_customer()
        first = self.convert(lead)
        self.assertEqual(first.status_code, 409, first.content)
        self.assertEqual(first.json()['link_candidate']['id'], str(existing.id))
        self.assertIsNone(Customer.objects.get(pk=existing.pk).lead_id)
        result = self.convert(lead, existing.pk)
        self.assertEqual(result.status_code, 200, result.content)
        existing.refresh_from_db(); lead.refresh_from_db()
        self.assertEqual(existing.lead_id, lead.pk)
        self.assertEqual(lead.status, 'won')
        self.assertEqual(Customer.objects.filter(organization=self.org).count(), 1)
        self.assertEqual(CustomerProperty.objects.filter(customer=existing, source_lead=lead).count(), 1)
        self.assertTrue(CustomerEvent.objects.filter(customer=existing, summary='Existing customer linked to Won lead').exists())
        self.assertTrue(LeadActivity.objects.filter(lead=lead, summary='Converted to existing customer').exists())
        self.assertEqual(self.convert(lead).status_code, 409)

    def test_matching_property_is_reused_instead_of_duplicated(self):
        lead = self.create_lead()
        existing = self.create_customer()
        prop = CustomerProperty.objects.create(customer=existing, street='123 Oak St', city='Austin',
            state='TX', postal_code='78701', is_primary=True)
        response = self.convert(lead, existing.pk)
        self.assertEqual(response.status_code, 200, response.content)
        prop.refresh_from_db()
        self.assertEqual(prop.source_lead_id, lead.pk)
        self.assertEqual(CustomerProperty.objects.filter(customer=existing).count(), 1)

    def test_email_only_or_name_mismatch_requires_manual_review(self):
        lead = self.create_lead()
        existing = self.create_customer(phone='5559999999', phone_digits='5559999999')
        response = self.convert(lead)
        self.assertEqual(response.status_code, 409)
        self.assertNotIn('link_candidate', response.json())
        self.assertEqual(self.convert(lead, existing.pk).status_code, 409)
        self.assertIsNone(Customer.objects.get(pk=existing.pk).lead_id)

    def test_cross_company_customer_cannot_be_selected(self):
        lead = self.create_lead()
        other = self.create_customer(organization=self.other_org)
        response = self.convert(lead, other.pk)
        self.assertEqual(response.status_code, 409)
        self.assertEqual(Customer.objects.filter(lead=lead).count(), 0)

    def test_new_won_lead_still_creates_customer(self):
        lead = self.create_lead()
        response = self.convert(lead)
        self.assertEqual(response.status_code, 201, response.content)
        self.assertEqual(Customer.objects.filter(lead=lead).count(), 1)

    def test_open_lead_cannot_link(self):
        lead = self.create_lead(status='new')
        existing = self.create_customer()
        self.assertEqual(self.convert(lead, existing.pk).status_code, 409)
        existing.refresh_from_db()
        self.assertIsNone(existing.lead_id)
