"""Module 9 final API-boundary regression tests. No production records are changed.

Copy to backend/apps/contracts/tests_security.py and run:
python manage.py test apps.contracts.tests_security --keepdb
"""
import hashlib
import secrets
from datetime import date, timedelta
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import patch

from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIRequestFactory, force_authenticate
from rest_framework.parsers import MultiPartParser
from django.core.files.uploadedfile import SimpleUploadedFile

from accounts.models import User, Organization
from apps.customers.models import Customer, CustomerProperty
from apps.contracts.models import Contract, ContractAttachment
from apps.contracts import views


class ContractsFinalSecurityTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.owner = User.objects.create_user(
            email='m9-security-owner@example.com',
            password='test-password-123', email_verified=True,
        )
        cls.other = User.objects.create_user(
            email='m9-security-other@example.com',
            password='test-password-123', email_verified=True,
        )
        cls.org = Organization.objects.create(
            name='Module 9 Test Organization', created_by=cls.owner,
        )
        cls.other_org = Organization.objects.create(
            name='Module 9 Other Organization', created_by=cls.other,
        )
        cls.customer = Customer.objects.create(
            organization=cls.org, created_by=cls.owner,
            first_name='Casey', last_name='Rivers', phone='555-0123',
        )
        cls.prop = CustomerProperty.objects.create(
            customer=cls.customer, street='7 Test Avenue',
            city='Austin', state='TX',
        )

    def setUp(self):
        self.factory = APIRequestFactory()
        self.contract = Contract.objects.create(
            organization=self.org, customer=self.customer,
            property=self.prop, created_by=self.owner,
            title='Security Test Roofing Contract',
            contract_date=date.today(),
            valid_until=date.today() + timedelta(days=30),
            scope_of_work='Repair roof', amount=Decimal('1000.00'),
            customer_name_snapshot='Casey Rivers',
        )
        # A dummy file-path reference creates DB metadata without writing to disk.
        self.attachment = ContractAttachment.objects.create(
            contract=self.contract,
            file='contracts/test/security-check.pdf',
            filename='security-check.pdf', uploaded_by=self.owner,
        )

    def member(self, other=False):
        user = self.other if other else self.owner
        org = self.other_org if other else self.org
        return SimpleNamespace(
            role='owner', user=user, organization=org,
            organization_id=org.pk,
        )

    def private_request(self, method, url, *, other=False, data=None, format='json'):
        request = getattr(self.factory, method)(url, data=data, format=format)
        force_authenticate(request, user=self.other if other else self.owner)
        return request

    def test_other_workspace_cannot_get_contract_detail(self):
        req = self.private_request('get', '/api/contracts/test/', other=True)
        with patch('apps.contracts.views.membership', return_value=self.member(other=True)):
            response = views.detail(req, contract_id=self.contract.id)
        self.assertEqual(response.status_code, 404)

    def test_other_workspace_cannot_list_attachments(self):
        req = self.private_request('get', '/api/contracts/test/attachments/', other=True)
        with patch('apps.contracts.views.membership', return_value=self.member(other=True)):
            response = views.attachments(req, contract_id=self.contract.id)
        self.assertEqual(response.status_code, 404)

    def test_other_workspace_cannot_download_attachment(self):
        req = self.private_request('get', '/api/contracts/test/attachments/test/', other=True)
        with patch('apps.contracts.views.membership', return_value=self.member(other=True)):
            response = views.attachment_detail(
                req, contract_id=self.contract.id, attachment_id=self.attachment.id,
            )
        self.assertEqual(response.status_code, 404)

    def test_authorized_workspace_can_list_attachment_metadata(self):
        req = self.private_request('get', '/api/contracts/test/attachments/')
        with patch('apps.contracts.views.membership', return_value=self.member()):
            response = views.attachments(req, contract_id=self.contract.id)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.data), 1)
        self.assertEqual(response.data[0]['filename'], 'security-check.pdf')

    def test_expired_signing_token_returns_410(self):
        self.contract.status = 'sent'
        token = secrets.token_urlsafe(32)
        self.contract.signing_token_hash = hashlib.sha256(token.encode('ascii')).hexdigest()
        self.contract.signing_token_expires_at = timezone.now() - timedelta(minutes=1)
        self.contract.save()
        req = self.factory.get(f'/api/contracts/sign/{token}/')
        response = views.public_sign(req, token=token)
        self.assertEqual(response.status_code, 410)
        self.contract.refresh_from_db()
        self.assertIsNone(self.contract.customer_signed_at)

    def test_signing_token_is_single_use(self):
        self.contract.status = 'sent'
        token = secrets.token_urlsafe(32)
        self.contract.signing_token_hash = hashlib.sha256(token.encode('ascii')).hexdigest()
        self.contract.signing_token_expires_at = timezone.now() + timedelta(hours=1)
        self.contract.save()
        first = self.factory.post(
            f'/api/contracts/sign/{token}/',
            {'name': 'Test Customer', 'consent': True}, format='json',
        )
        response = views.public_sign(first, token=token)
        self.assertEqual(response.status_code, 200)
        self.contract.refresh_from_db()
        self.assertEqual(self.contract.customer_signer_name, 'Test Customer')
        self.assertEqual(self.contract.signing_token_hash, '')
        second = self.factory.post(
            f'/api/contracts/sign/{token}/',
            {'name': 'Another Person', 'consent': True}, format='json',
        )
        repeat_response = views.public_sign(second, token=token)
        self.assertEqual(repeat_response.status_code, 404)

    def test_signed_contract_cannot_be_edited(self):
        self.contract.status = 'signed'
        self.contract.customer_signed_at = timezone.now()
        self.contract.contractor_signed_at = timezone.now()
        self.contract.save()
        req = self.private_request(
            'patch', '/api/contracts/test/',
            data={'title': 'Unauthorized alteration'},
        )
        with patch('apps.contracts.views.membership', return_value=self.member()):
            response = views.detail(req, contract_id=self.contract.id)
        self.assertEqual(response.status_code, 400)
        self.contract.refresh_from_db()
        self.assertEqual(self.contract.title, 'Security Test Roofing Contract')

    def test_signed_contract_rejects_attachment_upload(self):
        self.contract.status = 'signed'
        self.contract.save()
        file = SimpleUploadedFile(
            'test.pdf', b'%PDF-1.4\n%%EOF\n', content_type='application/pdf',
        )
        req = self.private_request(
            'post', '/api/contracts/test/attachments/',
            data={'file': file}, format='multipart',
        )
        with patch('apps.contracts.views.membership', return_value=self.member()):
            response = views.attachments(req, contract_id=self.contract.id)
        self.assertEqual(response.status_code, 400)
        self.assertEqual(self.contract.attachments.count(), 1)

    def test_signed_contract_cannot_be_voided(self):
        self.contract.status = 'signed'
        self.contract.save()
        req = self.private_request(
            'post', '/api/contracts/test/status/',
            data={'status': 'void'},
        )
        with patch('apps.contracts.views.membership', return_value=self.member()):
            response = views.status(req, contract_id=self.contract.id)
        self.assertEqual(response.status_code, 400)
        self.contract.refresh_from_db()
        self.assertEqual(self.contract.status, 'signed')
