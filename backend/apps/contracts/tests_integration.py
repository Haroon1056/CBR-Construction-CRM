"""Database-level tests for contract/estimate linkage and tenant boundaries."""
from datetime import date, timedelta
from decimal import Decimal
from django.test import TestCase
from accounts.models import User, Organization
from apps.customers.models import Customer, CustomerProperty
from apps.estimates.models import Estimate, EstimateLineItem
from .models import Contract
from .serializers import ContractSerializer

class ContractSnapshotIntegrationTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user(email='contracts-test@example.com',password='test-pass-123',email_verified=True)
        cls.org = Organization.objects.create(name='Contracts Test Company',created_by=cls.user)
        cls.customer = Customer.objects.create(organization=cls.org,created_by=cls.user,
            first_name='Casey',last_name='Rivers',phone='555-0100')
        cls.prop = CustomerProperty.objects.create(customer=cls.customer,street='88 Oak Street',city='Austin',state='TX')
        today=date.today()
        cls.estimate = Estimate.objects.create(organization=cls.org,customer=cls.customer,property=cls.prop,
            created_by=cls.user,title='Roof Replacement Estimate',status='approved',estimate_date=today,
            expiry_date=today+timedelta(days=30),material_total=Decimal('4500.00'),
            labor_cost=Decimal('500.00'),subtotal=Decimal('5000.00'),total=Decimal('5000.00'),
            project_summary='Replace the roof',payment_terms='50% deposit')
        EstimateLineItem.objects.create(estimate=cls.estimate,description='Architectural shingles',category='materials',
            brand='Test brand',unit='sq ft',quantity=Decimal('1000.00'),unit_price=Decimal('4.50'),
            line_total=Decimal('4500.00'))

    def payload(self):
        return {'estimate':str(self.estimate.pk),'customer':str(self.customer.pk),'property':str(self.prop.pk),
            'title':'Roof Replacement Contract','contract_date':date.today().isoformat(),
            'valid_until':(date.today()+timedelta(days=30)).isoformat(),
            'scope_of_work':'Replace the roof','deposit_percent':'50.00'}

    def test_approved_estimate_copies_financial_snapshot(self):
        s=ContractSerializer(data=self.payload(),context={'organization':self.org})
        self.assertTrue(s.is_valid(),s.errors)
        contract=s.save(organization=self.org,created_by=self.user)
        self.assertEqual(contract.amount,Decimal('5000.00'))
        self.assertEqual(contract.deposit_amount,Decimal('2500.00'))
        self.assertEqual(contract.labor_cost,Decimal('500.00'))
        self.assertEqual(contract.customer_name_snapshot,'Casey Rivers')
        self.assertEqual(contract.items.count(),1)
        self.assertEqual(contract.items.first().description,'Architectural shingles')

    def test_estimate_may_only_have_one_contract(self):
        ContractSerializer(data=self.payload(),context={'organization':self.org}).is_valid(raise_exception=True)
        one=ContractSerializer(data=self.payload(),context={'organization':self.org})
        one.is_valid(raise_exception=True);one.save(organization=self.org,created_by=self.user)
        two=ContractSerializer(data=self.payload(),context={'organization':self.org})
        self.assertFalse(two.is_valid())
        self.assertIn('estimate',two.errors)

    def test_other_workspace_customer_rejected(self):
        other_user=User.objects.create_user(email='other-contracts@example.com',password='test-pass-123')
        other_org=Organization.objects.create(name='Other Company',created_by=other_user)
        s=ContractSerializer(data=self.payload(),context={'organization':other_org})
        self.assertFalse(s.is_valid())
        self.assertTrue('customer' in s.errors or 'estimate' in s.errors)

    def test_cannot_override_approved_estimate_items(self):
        data=self.payload()
        data['items']=[{'description':'Cheaper roof','category':'materials','brand':'','unit':'each',
                        'quantity':'1','unit_price':'1','sort_order':0}]
        s=ContractSerializer(data=data,context={'organization':self.org})
        self.assertFalse(s.is_valid())
        self.assertIn('items',s.errors)

    def test_signed_contract_immutable(self):
        s=ContractSerializer(data=self.payload(),context={'organization':self.org})
        s.is_valid(raise_exception=True);contract=s.save(organization=self.org,created_by=self.user)
        contract.status='signed';contract.save(update_fields=['status'])
        altered=ContractSerializer(contract,data={'title':'Change signed agreement'},partial=True,
                                  context={'organization':self.org})
        self.assertFalse(altered.is_valid())
