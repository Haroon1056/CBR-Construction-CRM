from django.test import TestCase
from django.utils import timezone
from datetime import timedelta
from unittest.mock import Mock,patch
from rest_framework.test import APIRequestFactory,force_authenticate
from .views import status, public_sign

class ContractStatusRulesTests(TestCase):
    def setUp(self):
        self.factory=APIRequestFactory()
        self.user=Mock(is_authenticated=True,email_verified=True,pk=1)
    def action(self, current, action, role='owner'):
        request=self.factory.post('/api/contracts/sample/status/',{'status':action},format='json')
        force_authenticate(request,user=self.user)
        contract=Mock(status=current,amount=100,scope_of_work='Replace roof',customer_signed_at=None,valid_until=timezone.localdate()+timedelta(days=30))
        contract.items.all.return_value=[]
        with patch('apps.contracts.views.membership',return_value=Mock(role=role)),\
             patch('apps.contracts.views.scoped'),\
             patch('apps.contracts.views.get_object_or_404',return_value=contract),\
             patch('apps.contracts.views.event'),\
             patch('apps.contracts.views.ContractSerializer') as serializer:
            serializer.return_value.data={'status':action}
            response=status(request,contract_id='sample')
        return response,contract
    def test_draft_can_mark_sent(self):
        response,contract=self.action('draft','sent')
        self.assertEqual(response.status_code,200)
        self.assertEqual(contract.status,'sent')
    def test_signed_cannot_be_voided(self):
        response,contract=self.action('signed','void')
        self.assertEqual(response.status_code,400)
    def test_rep_cannot_void(self):
        response,contract=self.action('sent','void','sales_rep')
        self.assertEqual(response.status_code,403)
    def test_public_sign_rejects_invalid_token(self):
        response=public_sign(self.factory.get('/api/contracts/sign/short/'),token='short')
        self.assertEqual(response.status_code,404)
