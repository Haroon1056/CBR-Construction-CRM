"""API-boundary regression tests for Module 10 project operations."""
from datetime import date
from decimal import Decimal
from unittest.mock import patch

from django.test import TestCase
from rest_framework.test import APIRequestFactory, force_authenticate

from accounts.models import User, Organization, Membership
from apps.customers.models import Customer, CustomerProperty
from apps.projects.models import Project, ProjectTask, ProjectExpense, ProjectMaterial
from apps.projects import views


class ProjectWorkflowTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user(
            email='m10-workflow-owner@example.com', password='sample-password',
            email_verified=True,
        )
        cls.org = Organization.objects.create(name='Workflow Test Org', created_by=cls.user)
        cls.membership = Membership.objects.create(
            user=cls.user, organization=cls.org, role='owner', is_active=True,
        )
        cls.customer = Customer.objects.create(
            organization=cls.org, created_by=cls.user,
            first_name='Alex', last_name='Builder', phone='555-1010',
        )
        cls.property = CustomerProperty.objects.create(
            customer=cls.customer, street='100 Demo St', city='Austin', state='TX',
        )

    def setUp(self):
        self.factory = APIRequestFactory()
        self.project = Project.objects.create(
            organization=self.org, customer=self.customer,
            property=self.property, created_by=self.user,
            title='Test roof replacement', value=Decimal('10000.00'),
        )

    def invoke(self, view, method, path, payload=None, **kwargs):
        request = getattr(self.factory, method)(path, payload or {}, format='json')
        force_authenticate(request, user=self.user)
        with patch('apps.projects.views.membership', return_value=self.membership):
            return view(request, **kwargs)

    def test_task_create_and_completion_updates_progress(self):
        path = f'/api/projects/{self.project.pk}/tasks/'
        created = self.invoke(views.tasks, 'post', path, {
            'title': 'Install underlayment', 'sort_order': 0,
        }, project_id=self.project.pk)
        self.assertEqual(created.status_code, 201)
        task = ProjectTask.objects.get(project=self.project)
        updated = self.invoke(views.task_detail, 'patch', f'{path}{task.pk}/', {
            'status': 'completed',
        }, project_id=self.project.pk, item_id=task.pk)
        self.assertEqual(updated.status_code, 200)
        details = self.invoke(views.detail, 'get', f'/api/projects/{self.project.pk}/',
                              project_id=self.project.pk)
        self.assertEqual(details.data['progress'], 100)
        self.assertEqual(details.data['completed_tasks'], 1)

    def test_cannot_complete_project_with_no_tasks(self):
        response = self.invoke(views.status, 'post', f'/api/projects/{self.project.pk}/status/',
                               {'status': 'completed'}, project_id=self.project.pk)
        self.assertEqual(response.status_code, 400)
        self.project.refresh_from_db()
        self.assertEqual(self.project.status, 'scheduled')

    def test_cannot_complete_with_pending_task(self):
        ProjectTask.objects.create(project=self.project, title='Inspection')
        response = self.invoke(views.status, 'post', f'/api/projects/{self.project.pk}/status/',
                               {'status': 'completed'}, project_id=self.project.pk)
        self.assertEqual(response.status_code, 400)

    def test_can_complete_after_all_tasks_done_and_then_lock_edits(self):
        ProjectTask.objects.create(project=self.project, title='Inspection', status='completed')
        response = self.invoke(views.status, 'post', f'/api/projects/{self.project.pk}/status/',
                               {'status': 'completed'}, project_id=self.project.pk)
        self.assertEqual(response.status_code, 200)
        self.project.refresh_from_db()
        self.assertEqual(self.project.status, 'completed')
        blocked = self.invoke(views.tasks, 'post', f'/api/projects/{self.project.pk}/tasks/',
                              {'title': 'Unauthorized after completion'}, project_id=self.project.pk)
        self.assertEqual(blocked.status_code, 400)

    def test_expense_updates_total_and_margin(self):
        response = self.invoke(views.expenses, 'post', f'/api/projects/{self.project.pk}/expenses/', {
            'category': 'Labor', 'amount': '250.00',
            'expense_date': date.today().isoformat(), 'notes': 'Test crew',
        }, project_id=self.project.pk)
        self.assertEqual(response.status_code, 201)
        self.assertEqual(ProjectExpense.objects.filter(project=self.project).count(), 1)
        data = self.invoke(views.detail, 'get', f'/api/projects/{self.project.pk}/',
                           project_id=self.project.pk).data
        self.assertEqual(Decimal(data['expenses_total']), Decimal('250.00'))
        self.assertEqual(Decimal(data['profit_estimate']), Decimal('9750.00'))

    def test_material_tracking_and_status_update(self):
        path = f'/api/projects/{self.project.pk}/materials/'
        result = self.invoke(views.materials, 'post', path, {
            'name': 'Architectural shingles', 'quantity': '20',
            'unit': 'bundle', 'unit_price': '45.00', 'status': 'planned',
        }, project_id=self.project.pk)
        self.assertEqual(result.status_code, 201)
        material = ProjectMaterial.objects.get(project=self.project)
        result = self.invoke(views.material_detail, 'patch', f'{path}{material.pk}/',
                             {'status': 'delivered'}, project_id=self.project.pk,
                             item_id=material.pk)
        self.assertEqual(result.status_code, 200)
        material.refresh_from_db()
        self.assertEqual(material.status, 'delivered')

    def test_crew_assignment_rejects_foreign_members(self):
        other_user = User.objects.create_user(
            email='m10-workflow-other@example.com', password='sample-password',
            email_verified=True,
        )
        other_org = Organization.objects.create(name='Unrelated Org', created_by=other_user)
        foreign = Membership.objects.create(
            user=other_user, organization=other_org, role='crew', is_active=True,
        )
        response = self.invoke(views.crew, 'post', f'/api/projects/{self.project.pk}/crew/',
                               {'members': [str(foreign.pk)]}, project_id=self.project.pk)
        self.assertEqual(response.status_code, 400)
        self.assertFalse(self.project.crew.exists())
