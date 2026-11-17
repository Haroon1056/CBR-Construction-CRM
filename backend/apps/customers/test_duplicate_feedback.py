"""Regression checks: exact duplicate field, not an indiscriminate 409 message."""
import json
from django.test import TestCase
from accounts.models import Membership, Organization, User
from apps.customers.models import Customer


class CustomerDuplicateFeedbackTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.owner = User.objects.create_user(email='dupfix-owner@example.com', password='StrongPass#123', email_verified=True)
        cls.owner2 = User.objects.create_user(email='dupfix-owner2@example.com', password='StrongPass#123', email_verified=True)
        cls.org = Organization.objects.create(name='Duplicate Test Workspace A', created_by=cls.owner)
        cls.org2 = Organization.objects.create(name='Duplicate Test Workspace B', created_by=cls.owner2)
        Membership.objects.create(user=cls.owner, organization=cls.org, role='owner')
        Membership.objects.create(user=cls.owner2, organization=cls.org2, role='owner')

    def payload(self, *, email, phone):
        return {'customer': {
            'first_name': 'Test', 'last_name': 'Customer', 'phone': phone,
            'email': email, 'customer_type': 'residential',
            'preferred_contact_methods': ['phone'], 'tags': [], 'status': 'active',
        }, 'primary_property': None, 'source': 'Referral', 'assigned_to': None, 'note': ''}

    def create(self, *, email, phone, other_org=False):
        user, org = (self.owner2, self.org2) if other_org else (self.owner, self.org)
        self.client.force_login(user)
        return self.client.post('/api/customers/create-full/',
            data=json.dumps(self.payload(email=email, phone=phone)),
            content_type='application/json', HTTP_X_ORGANIZATION_ID=str(org.pk))

    def test_new_unique_email_and_phone_creates_customer(self):
        response = self.create(email='first-dupfix@example.com', phone='+1-512-555-0111')
        self.assertEqual(response.status_code, 201, response.content)
        self.assertEqual(Customer.objects.filter(organization=self.org).count(), 1)

    def test_new_email_existing_phone_reports_phone_not_email(self):
        self.assertEqual(self.create(email='first-dupfix@example.com', phone='+1-512-555-0111').status_code, 201)
        response = self.create(email='brand-new-dupfix@example.com', phone='(1512) 555-0111')
        self.assertEqual(response.status_code, 409, response.content)
        message = response.json()['detail'].lower()
        self.assertIn('phone number', message)
        self.assertNotIn('email address', message)
        self.assertEqual(Customer.objects.filter(organization=self.org).count(), 1)

    def test_existing_email_new_phone_reports_email_not_phone(self):
        self.assertEqual(self.create(email='first-dupfix@example.com', phone='+1-512-555-0111').status_code, 201)
        response = self.create(email='FIRST-DUPFIX@example.com', phone='+1-512-555-0222')
        self.assertEqual(response.status_code, 409, response.content)
        message = response.json()['detail'].lower()
        self.assertIn('email address', message)
        self.assertNotIn('phone number', message)

    def test_both_matching_reports_both(self):
        self.assertEqual(self.create(email='first-dupfix@example.com', phone='+1-512-555-0111').status_code, 201)
        response = self.create(email='first-dupfix@example.com', phone='+1-512-555-0111')
        self.assertEqual(response.status_code, 409, response.content)
        message = response.json()['detail'].lower()
        self.assertIn('phone number', message)
        self.assertIn('email address', message)

    def test_identical_contact_in_different_workspace_is_allowed(self):
        self.assertEqual(self.create(email='first-dupfix@example.com', phone='+1-512-555-0111').status_code, 201)
        response = self.create(email='first-dupfix@example.com', phone='+1-512-555-0111', other_org=True)
        self.assertEqual(response.status_code, 201, response.content)
        self.assertEqual(Customer.objects.count(), 2)

    def test_empty_email_only_phone_duplicates_are_checked(self):
        self.assertEqual(self.create(email='', phone='+1-512-555-0111').status_code, 201)
        self.assertEqual(self.create(email='', phone='+1-512-555-0222').status_code, 201)
        response = self.create(email='', phone='+1-512-555-0111')
        self.assertEqual(response.status_code, 409, response.content)
        self.assertIn('phone number', response.json()['detail'].lower())
        self.assertNotIn('email address', response.json()['detail'].lower())
