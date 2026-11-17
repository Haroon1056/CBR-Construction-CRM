"""Module 13 regression tests: balances, immutable invoices, permissions and tenant scoping."""
from datetime import date,timedelta
from decimal import Decimal
from django.test import TestCase
from rest_framework.exceptions import ValidationError
from rest_framework.test import APIRequestFactory,force_authenticate
from accounts.models import User,Organization,Membership
from apps.customers.models import Customer,CustomerProperty
from apps.projects.models import Project
from .models import Invoice,Payment,BillingEvent
from .services import totals,save_invoice,change_status,post_payment,reverse_payment,financials
from .views import invoices,invoice_detail,payments,invoice_status

class BillingWorkflowTests(TestCase):
 @classmethod
 def setUpTestData(cls):
  cls.owner=User.objects.create_user(email='m13owner@example.com',password='pass',email_verified=True)
  cls.other=User.objects.create_user(email='m13other@example.com',password='pass',email_verified=True)
  cls.org=Organization.objects.create(name='CBR 13 Test',created_by=cls.owner)
  cls.other_org=Organization.objects.create(name='CBR 13 Other',created_by=cls.other)
  cls.member=Membership.objects.create(organization=cls.org,user=cls.owner,role='owner',is_active=True)
  cls.foreign_member=Membership.objects.create(organization=cls.other_org,user=cls.other,role='owner',is_active=True)
  cls.customer=Customer.objects.create(organization=cls.org,created_by=cls.owner,first_name='Jane',last_name='Roof',phone='555-1111',email='jane@example.com')
  cls.property=CustomerProperty.objects.create(customer=cls.customer,street='44 Job Drive',city='Charlotte')
  cls.project=Project.objects.create(organization=cls.org,customer=cls.customer,property=cls.property,created_by=cls.owner,title='Roof Installation')
  cls.fc=Customer.objects.create(organization=cls.other_org,created_by=cls.other,first_name='Foreign',last_name='Buyer',phone='555-2222')
  cls.fp=CustomerProperty.objects.create(customer=cls.fc,street='Other Job Drive')
  cls.foreign_project=Project.objects.create(organization=cls.other_org,customer=cls.fc,property=cls.fp,created_by=cls.other,title='Private Project')
 def data(self,**kwargs):
  today=date.today().isoformat();d={'project':str(self.project.pk),'invoice_date':today,'due_date':(date.today()+timedelta(days=30)).isoformat(),'discount':'0',
    'items':[{'description':'Roofing Labor','quantity':'2','unit_price':'100.00','category':'labor','unit':'hour','tax_percent':'10','discount_percent':'0'}]}
  return {**d,**kwargs}
 def request(self,action,url,payload=None,user=None,org=None):
  r=getattr(APIRequestFactory(),action)(url,payload,format='json',HTTP_X_ORGANIZATION_ID=str(org or self.org.pk));force_authenticate(r,user=user or self.owner);return r
 def make(self):return save_invoice(self.org,self.owner,self.data())
 def issued(self):
  i=self.make();return change_status(self.org,self.owner,i.pk,'issued')
 def test_invoice_totals_from_server(self):
  invoice=self.make();self.assertEqual(invoice.subtotal,Decimal('200.00'));self.assertEqual(invoice.tax_total,Decimal('20.00'));self.assertEqual(invoice.total,Decimal('220.00'))
 def test_invalid_discount_rejected(self):
  with self.assertRaises(ValidationError):save_invoice(self.org,self.owner,self.data(discount='250'))
 def test_negative_quantity_rejected(self):
  with self.assertRaises(ValidationError):save_invoice(self.org,self.owner,self.data(items=[{'description':'X','quantity':'-2','unit_price':'10'}]))
 def test_nan_rejected(self):
  with self.assertRaises(ValidationError):save_invoice(self.org,self.owner,self.data(items=[{'description':'X','quantity':'NaN','unit_price':'10'}]))
 def test_empty_lines_rejected(self):
  with self.assertRaises(ValidationError):save_invoice(self.org,self.owner,self.data(items=[]))
 def test_foreign_project_rejected(self):
  with self.assertRaises(ValidationError):save_invoice(self.org,self.owner,self.data(project=str(self.foreign_project.pk)))
 def test_customer_mismatch_rejected(self):
  with self.assertRaises(ValidationError):save_invoice(self.org,self.owner,self.data(customer=str(self.fc.pk)))
 def test_due_date_validation(self):
  with self.assertRaises(ValidationError):save_invoice(self.org,self.owner,self.data(due_date='2000-01-01'))
 def test_draft_cannot_accept_payment(self):
  i=self.make()
  with self.assertRaises(ValidationError):post_payment(self.org,self.owner,i.pk,'10',date.today(),'cash')
 def test_issue_then_partial_then_paid(self):
  i=self.issued();post_payment(self.org,self.owner,i.pk,'100',date.today(),'bank_transfer')
  self.assertEqual(financials(i)['display_status'],'partial');self.assertEqual(financials(i)['balance'],Decimal('120.00'))
  post_payment(self.org,self.owner,i.pk,'120',date.today(),'cash');self.assertEqual(financials(i)['display_status'],'paid')
 def test_overpayment_rejected_without_new_payment(self):
  i=self.issued()
  with self.assertRaises(ValidationError):post_payment(self.org,self.owner,i.pk,'221',date.today(),'cash')
  self.assertEqual(Payment.objects.filter(invoice=i).count(),0)
 def test_payment_duplicate_key_rejected(self):
  i=self.issued();post_payment(self.org,self.owner,i.pk,'25',date.today(),'cash',idempotency_key='M13-TEST')
  with self.assertRaises(ValidationError):post_payment(self.org,self.owner,i.pk,'25',date.today(),'cash',idempotency_key='M13-TEST')
 def test_cannot_edit_issued_invoice(self):
  i=self.issued()
  with self.assertRaises(ValidationError):save_invoice(self.org,self.owner,self.data(),i)
 def test_void_blocked_with_payments(self):
  i=self.issued();post_payment(self.org,self.owner,i.pk,'2',date.today(),'cash')
  with self.assertRaises(ValidationError):change_status(self.org,self.owner,i.pk,'void')
 def test_reversal_restores_balance(self):
  i=self.issued();p=post_payment(self.org,self.owner,i.pk,'25',date.today(),'cash')
  reverse_payment(self.org,self.owner,p.pk,'Wrong payment');self.assertEqual(financials(i)['balance'],Decimal('220.00'))
  with self.assertRaises(ValidationError):reverse_payment(self.org,self.owner,p.pk,'Again reversed')
 
  def test_void_after_reversal(self):
      invoice = self.issued()

      payment = post_payment(
          self.org,
          self.owner,
          invoice.pk,
          '25',
          date.today(),
          'cash',
      )

      reverse_payment(
          self.org,
          self.owner,
          payment.pk,
          'Incorrect post',
      )

      change_status(
          self.org,
          self.owner,
          invoice.pk,
          'void',
      )

      invoice.refresh_from_db()

      self.assertEqual(invoice.status, 'void')
      self.assertEqual(
          financials(invoice)['display_status'],
          'void',
      )

 
  def test_cross_workspace_invoice_api_isolation(self):
      invoice = self.make()

      response = invoices(
          self.request(
              'get',
              '/billing/invoices/',
              user=self.other,
              org=self.other_org,
          )
      )

      # The request must not disclose another workspace's invoices.
      # 403 is valid when the workspace-selection layer rejects
      # access before invoice-query filtering is performed.
      self.assertIn(response.status_code, (200, 403))

      if response.status_code == 200:
          self.assertEqual(len(response.data), 0)

      detail = invoice_detail(
          self.request(
              'get',
              f'/billing/invoices/{invoice.pk}/',
              user=self.other,
              org=self.other_org,
          ),
          invoice.pk,
      )

      # Either the workspace guard rejects access, or the
      # organization-scoped invoice lookup returns not found.
      self.assertIn(detail.status_code, (403, 404))

 def test_cross_workspace_payment_blocked(self):
  i=self.issued()
  with self.assertRaises(ValidationError):post_payment(self.other_org,self.other,i.pk,'10',date.today(),'cash')
 def test_role_cannot_post_payment(self):
  rep=User.objects.create_user(email='m13rep@example.com',password='pass',email_verified=True)
  Membership.objects.create(user=rep,organization=self.org,role='sales_rep',is_active=True)
  i=self.issued();req=self.request('post','/billing/payments/',{'invoice':str(i.pk),'amount':'20','payment_date':date.today().isoformat(),'method':'cash'},user=rep)
  response=payments(req);self.assertEqual(response.status_code,403)
 def test_invoice_numbers_sequential(self):
  a=self.make();b=self.make();self.assertNotEqual(a.number,b.number)
 def test_unknown_transition_rejected(self):
  i=self.make()
  with self.assertRaises(ValidationError):change_status(self.org,self.owner,i.pk,'paid')
 
  def test_void_draft_without_payment(self):
      invoice = self.make()

      change_status(
          self.org,
          self.owner,
          invoice.pk,
          'void',
      )

      invoice.refresh_from_db()

      self.assertEqual(invoice.status, 'void')
      self.assertEqual(
          financials(invoice)['display_status'],
          'void',
      )

 def test_event_history_created(self):
  i=self.issued();self.assertGreaterEqual(BillingEvent.objects.filter(invoice=i).count(),2)

 def test_payment_rejected_in_future(self):
  i=self.issued()
  with self.assertRaises(ValidationError):post_payment(self.org,self.owner,i.pk,'10',date.today()+timedelta(days=1),'cash')
 def test_payment_rejected_after_invoice_fully_paid(self):
  i=self.issued();post_payment(self.org,self.owner,i.pk,'220',date.today(),'cash')
  with self.assertRaises(ValidationError):post_payment(self.org,self.owner,i.pk,'1',date.today(),'cash')
 def test_reversal_requires_meaningful_reason(self):
  i=self.issued();p=post_payment(self.org,self.owner,i.pk,'10',date.today(),'cash')
  with self.assertRaises(ValidationError):reverse_payment(self.org,self.owner,p.pk,'x')
