"""Integration regressions for projects; run with Django's isolated test database."""
from datetime import date, timedelta
from decimal import Decimal
from django.test import TestCase
from rest_framework.test import APIRequestFactory, force_authenticate
from unittest.mock import patch
from accounts.models import User, Organization, Membership
from apps.customers.models import Customer, CustomerProperty
from apps.contracts.models import Contract
from .models import Project, ProjectTask, ProjectExpense
from .serializers import ProjectSerializer, TaskSerializer

class ProjectIntegrationTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user=User.objects.create_user(email='module10-owner@example.com',password='test-password',email_verified=True)
        cls.other=User.objects.create_user(email='module10-other@example.com',password='test-password',email_verified=True)
        cls.org=Organization.objects.create(name='Module10 Roofing',created_by=cls.user)
        cls.other_org=Organization.objects.create(name='Other Organization',created_by=cls.other)
        cls.member=Membership.objects.create(user=cls.user,organization=cls.org,role='owner',is_active=True)
        cls.customer=Customer.objects.create(organization=cls.org,created_by=cls.user,first_name='Taylor',last_name='Johnson',phone='555-1212')
        cls.property=CustomerProperty.objects.create(customer=cls.customer,street='123 Test Lane',city='Austin',state='TX')
        cls.contract=Contract.objects.create(organization=cls.org,customer=cls.customer,property=cls.property,
            created_by=cls.user,title='Roof Replacement Contract',status='signed',contract_date=date.today(),
            valid_until=date.today()+timedelta(days=30),amount=Decimal('20000.00'),deposit_percent=Decimal('20.00'))
    def payload(self):
        return {'contract':str(self.contract.pk),'customer':str(self.customer.pk),'property':str(self.property.pk),
                'title':'Roof Replacement','project_type':'replacement','value':'5.00',
                'start_date':date.today().isoformat(),'end_date':(date.today()+timedelta(days=7)).isoformat()}
    def build(self,payload=None,org=None):
        s=ProjectSerializer(data=payload or self.payload(),context={'organization':org or self.org})
        s.is_valid(raise_exception=True)
        return s.save(organization=self.org,created_by=self.user)
    def test_signed_contract_snapshot_uses_actual_value(self):
        obj=self.build()
        self.assertEqual(obj.value,Decimal('20000.00'))
        self.assertEqual(obj.customer_name_snapshot,'Taylor Johnson')
        self.assertIn('123 Test Lane',obj.property_address_snapshot)
    def test_contract_must_be_signed(self):
        self.contract.status='sent';self.contract.save(update_fields=['status'])
        s=ProjectSerializer(data=self.payload(),context={'organization':self.org})
        self.assertFalse(s.is_valid());self.assertIn('contract',s.errors)
    def test_duplicate_contract_project_is_rejected(self):
        self.build()
        s=ProjectSerializer(data=self.payload(),context={'organization':self.org})
        self.assertFalse(s.is_valid());self.assertIn('contract',s.errors)
    def test_cross_organization_project_is_rejected(self):
        s=ProjectSerializer(data=self.payload(),context={'organization':self.other_org})
        self.assertFalse(s.is_valid())
    def test_other_customer_property_mismatch_rejected(self):
        c=Customer.objects.create(organization=self.org,created_by=self.user,first_name='Another',last_name='Customer',phone='555-2244')
        payload=self.payload();payload['customer']=str(c.id);payload['contract']=None
        s=ProjectSerializer(data=payload,context={'organization':self.org})
        self.assertFalse(s.is_valid());self.assertIn('property',s.errors)
    def test_completed_project_is_immutable(self):
        obj=self.build();obj.status='completed';obj.save(update_fields=['status'])
        s=ProjectSerializer(obj,data={'title':'Malicious edit'},partial=True,context={'organization':self.org})
        self.assertFalse(s.is_valid())
    def test_progress_follows_completed_tasks(self):
        obj=self.build()
        ProjectTask.objects.create(project=obj,title='Start',status='completed')
        ProjectTask.objects.create(project=obj,title='Finish',status='pending')
        data=ProjectSerializer(obj).data
        self.assertEqual(data['progress'],50)
        self.assertEqual(data['completed_tasks'],1)
    def test_profit_estimate_subtracts_expenses(self):
        obj=self.build()
        ProjectExpense.objects.create(project=obj,category='Labor',amount=Decimal('1200.00'),expense_date=date.today(),created_by=self.user)
        self.assertEqual(Decimal(ProjectSerializer(obj).data['profit_estimate']),Decimal('18800.00'))
    def test_task_assignment_cannot_cross_organizations(self):
        other_member=Membership.objects.create(user=self.other,organization=self.other_org,role='crew',is_active=True)
        s=TaskSerializer(data={'title':'Install flashing','assigned_to':str(other_member.pk)},context={'organization':self.org})
        self.assertFalse(s.is_valid());self.assertIn('assigned_to',s.errors)

    def test_cross_workspace_project_detail_returns_404(self):
        other_customer=Customer.objects.create(organization=self.other_org,created_by=self.other,
            first_name='Other',last_name='Tenant',phone='555-2424')
        other_prop=CustomerProperty.objects.create(customer=other_customer,street='456 Elsewhere',city='Dallas',state='TX')
        other_project=Project.objects.create(organization=self.other_org,customer=other_customer,property=other_prop,
            created_by=self.other,title='Private Job')
        from .views import detail
        req=APIRequestFactory().get(f'/api/projects/{other_project.pk}/')
        force_authenticate(req,user=self.user)
        with patch('apps.projects.views.membership',return_value=self.member):
            response=detail(req,project_id=other_project.pk)
        self.assertEqual(response.status_code,404)

    def test_cross_workspace_task_access_returns_404(self):
        other_customer=Customer.objects.create(organization=self.other_org,created_by=self.other,
            first_name='Other',last_name='Tenant',phone='555-2525')
        other_prop=CustomerProperty.objects.create(customer=other_customer,street='789 Elsewhere',city='Dallas',state='TX')
        other_project=Project.objects.create(organization=self.other_org,customer=other_customer,property=other_prop,
            created_by=self.other,title='Private Tasks')
        task=ProjectTask.objects.create(project=other_project,title='Not Yours')
        from .views import task_detail
        req=APIRequestFactory().delete(f'/api/projects/{other_project.pk}/tasks/{task.pk}/')
        force_authenticate(req,user=self.user)
        with patch('apps.projects.views.membership',return_value=self.member):
            response=task_detail(req,project_id=other_project.pk,item_id=task.pk)
        self.assertEqual(response.status_code,404)
        self.assertTrue(ProjectTask.objects.filter(pk=task.pk).exists())
