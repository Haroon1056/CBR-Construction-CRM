"""Module 11 isolated regressions; does not touch production database."""
from datetime import timedelta
from decimal import Decimal
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIRequestFactory, force_authenticate
from unittest.mock import patch
from accounts.models import User, Organization, Membership
from apps.customers.models import Customer, CustomerProperty
from apps.projects.models import Project
from .models import Crew, CrewMember, CrewAssignment, CrewTimeEntry, CrewAvailability
from .serializers import CrewSerializer, AssignmentSerializer, AvailabilitySerializer, TimeEntrySerializer
from .views import overview, crews, assignments, crew_detail


class CrewModuleTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.owner=User.objects.create_user(email='m11owner@example.com',password='pass',email_verified=True)
        cls.other=User.objects.create_user(email='m11other@example.com',password='pass',email_verified=True)
        cls.org=Organization.objects.create(name='Crew Test LLC',created_by=cls.owner)
        cls.other_org=Organization.objects.create(name='Other Crew LLC',created_by=cls.other)
        cls.m=Membership.objects.create(user=cls.owner,organization=cls.org,role='owner',is_active=True)
        cls.foreign=Membership.objects.create(user=cls.other,organization=cls.other_org,role='owner',is_active=True)
        cls.customer=Customer.objects.create(organization=cls.org,created_by=cls.owner,first_name='Jamie',last_name='Test',phone='555-8840')
        cls.property=CustomerProperty.objects.create(customer=cls.customer,street='Test Road',city='Austin',state='TX')
        cls.project=Project.objects.create(organization=cls.org,customer=cls.customer,property=cls.property,created_by=cls.owner,title='Crew roofing QA')
        cls.crew=Crew.objects.create(organization=cls.org,name='QA Crew',created_by=cls.owner)
        CrewMember.objects.create(crew=cls.crew,membership=cls.m)

    def req(self,method,path,payload=None):
        maker=APIRequestFactory()
        r=getattr(maker,method)(path,payload,format='json')
        force_authenticate(r,user=self.owner)
        return r

    def start_end(self):
        start=timezone.now()+timedelta(days=1)
        return start,start+timedelta(hours=8)

    def payload(self):
        start,end=self.start_end()
        return {'crew':str(self.crew.id),'project':str(self.project.id),
                'start_at':start.isoformat(),'end_at':end.isoformat(),'status':'scheduled','notes':''}

    def test_crew_rejects_foreign_member(self):
        s=CrewSerializer(data={'name':'Another Crew','member_ids':[str(self.foreign.pk)]},context={'organization':self.org})
        self.assertFalse(s.is_valid())
        self.assertIn('member_ids',s.errors)

    def test_crew_rejects_invalid_shift(self):
        s=CrewSerializer(data={'name':'Shift','work_start':'16:00','work_end':'08:00'},context={'organization':self.org})
        self.assertFalse(s.is_valid())

    def test_assignment_rejects_foreign_crew(self):
        outside=Crew.objects.create(organization=self.other_org,name='Foreign Crew',created_by=self.other)
        p=self.payload();p['crew']=str(outside.pk)
        s=AssignmentSerializer(data=p,context={'organization':self.org})
        self.assertFalse(s.is_valid())

    def test_assignment_rejects_foreign_project(self):
        outside_customer=Customer.objects.create(organization=self.other_org,created_by=self.other,first_name='Other',last_name='Person',phone='555-9911')
        outside_property=CustomerProperty.objects.create(customer=outside_customer,street='Elsewhere')
        outside=Project.objects.create(organization=self.other_org,customer=outside_customer,property=outside_property,created_by=self.other,title='Foreign Project')
        p=self.payload();p['project']=str(outside.pk)
        s=AssignmentSerializer(data=p,context={'organization':self.org})
        self.assertFalse(s.is_valid())

    def test_assignment_rejects_overlap(self):
        p=self.payload();s=AssignmentSerializer(data=p,context={'organization':self.org});self.assertTrue(s.is_valid(),s.errors)
        s.save(created_by=self.owner)
        another=AssignmentSerializer(data=p,context={'organization':self.org})
        self.assertFalse(another.is_valid());self.assertIn('start_at',another.errors)

    def test_assignment_rejects_leave(self):
        start,end=self.start_end()
        CrewAvailability.objects.create(membership=self.m,start_at=start,end_at=end,status='leave',created_by=self.owner)
        s=AssignmentSerializer(data=self.payload(),context={'organization':self.org})
        # time windows are generated within milliseconds of each other and overlap
        self.assertFalse(s.is_valid())

    def test_time_entry_rejects_noncrew_member(self):
        another_user=User.objects.create_user(email='m11member@example.com',password='pass',email_verified=True)
        another_member=Membership.objects.create(user=another_user,organization=self.org,role='crew',is_active=True)
        start,end=self.start_end()
        s=TimeEntrySerializer(data={'membership':str(another_member.pk),'crew':str(self.crew.pk),'project':str(self.project.pk),
             'start_at':start.isoformat(),'end_at':end.isoformat(),'break_minutes':30,'hourly_rate_snapshot':'20'},context={'organization':self.org})
        self.assertFalse(s.is_valid())

    def test_time_entry_rejects_overlapping_time(self):
        start,end=self.start_end()
        CrewTimeEntry.objects.create(membership=self.m,crew=self.crew,project=self.project,start_at=start,end_at=end,created_by=self.owner)
        s=TimeEntrySerializer(data={'membership':str(self.m.pk),'crew':str(self.crew.pk),'project':str(self.project.pk),
             'start_at':start.isoformat(),'end_at':end.isoformat(),'break_minutes':30,'hourly_rate_snapshot':'20'},context={'organization':self.org})
        self.assertFalse(s.is_valid())

    def test_time_entry_calculates_hours_and_cost(self):
        start,end=self.start_end()
        entry=CrewTimeEntry(membership=self.m,crew=self.crew,project=self.project,start_at=start,end_at=end,
            break_minutes=30,hourly_rate_snapshot=Decimal('25'),created_by=self.owner)
        s=TimeEntrySerializer(entry)
        self.assertEqual(s.data['hours'],7.5)
        self.assertEqual(Decimal(s.data['cost']),Decimal('187.50'))

    def test_cross_tenant_crew_detail_returns_404(self):
        foreign=Crew.objects.create(organization=self.other_org,name='Secret',created_by=self.other)
        r=self.req('get',f'/api/crews/crews/{foreign.pk}/')
        with patch('apps.crews.views.member',return_value=self.m):
            res=crew_detail(r,crew_id=foreign.id)
        self.assertEqual(res.status_code,404)

    def test_creating_assignment_updates_project_crew(self):
        r=self.req('post','/api/crews/assignments/',self.payload())
        with patch('apps.crews.views.member',return_value=self.m):
            res=assignments(r)
        self.assertEqual(res.status_code,201,res.data)
        self.assertTrue(self.project.crew.filter(pk=self.m.pk).exists())

    def test_read_overview_is_tenant_scoped(self):
        outside=Crew.objects.create(organization=self.other_org,name='Private',created_by=self.other)
        r=self.req('get','/api/crews/overview/')
        with patch('apps.crews.views.member',return_value=self.m):
            res=overview(r)
        self.assertEqual(res.status_code,200)
        self.assertNotIn(str(outside.pk),[x['id'] for x in res.data['crews']])

    def test_crew_create_succeeds(self):
        r=self.req('post','/api/crews/crews/',{'name':'Fresh Crew','crew_type':'repair' if False else 'repairs','member_ids':[str(self.m.id)]})
        with patch('apps.crews.views.member',return_value=self.m):
            res=crews(r)
        self.assertEqual(res.status_code,201,res.data)
        self.assertEqual(res.data['member_count'],1)
