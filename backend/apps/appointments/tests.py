import json
from datetime import timedelta
from django.test import TestCase
from django.utils import timezone
from accounts.models import User, Organization, Membership
from apps.customers.models import Customer, CustomerProperty
from .models import Appointment, AppointmentEvent

class AppointmentTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.owner=User.objects.create_user(email='m6-owner@example.com',password='StrongPass#123',email_verified=True)
        cls.other=User.objects.create_user(email='m6-other@example.com',password='StrongPass#123',email_verified=True)
        cls.rep=User.objects.create_user(email='m6-rep@example.com',password='StrongPass#123',email_verified=True)
        cls.org=Organization.objects.create(name='Module Six A',created_by=cls.owner)
        cls.org2=Organization.objects.create(name='Module Six B',created_by=cls.other)
        cls.m=Membership.objects.create(organization=cls.org,user=cls.owner,role='owner')
        cls.m2=Membership.objects.create(organization=cls.org2,user=cls.other,role='owner')
        cls.rep_m=Membership.objects.create(organization=cls.org,user=cls.rep,role='sales_rep')
        cls.customer=Customer.objects.create(organization=cls.org,created_by=cls.owner,first_name='Test',last_name='Resident',phone='123456789',email='m6-c@example.com')
        cls.prop=CustomerProperty.objects.create(customer=cls.customer,street='1 Example Road',city='Austin')
    def call(self,method,path='/api/appointments/',data=None,user=None,org=None):
        self.client.force_login(user or self.owner)
        kw={'HTTP_X_ORGANIZATION_ID':str(org or self.org.id)}
        if data is None:return getattr(self.client,method)(path,**kw)
        return getattr(self.client,method)(path,data=json.dumps(data),content_type='application/json',**kw)
    def payload(self):
        start=timezone.now()+timedelta(days=2)
        return {'customer_id':str(self.customer.pk),'property_id':str(self.prop.pk),'kind':'roof_inspection','starts_at':start.isoformat(),'ends_at':(start+timedelta(hours=1)).isoformat(),'timezone':'UTC','assignee_ids':[str(self.m.pk)],'notes':'Actual appointment'}
    def test_create_and_read(self):
        r=self.call('post',data=self.payload());self.assertEqual(r.status_code,201,r.content)
        self.assertEqual(Appointment.objects.count(),1)
        self.assertEqual(self.call('get').json()['results'][0]['customer_id'],str(self.customer.pk))
        self.assertEqual(AppointmentEvent.objects.filter(action='created').count(),1)
    def test_cross_organization_and_permission(self):
        r=self.call('post',data=self.payload(),user=self.other,org=self.org2.id)
        self.assertEqual(r.status_code,400)
        self.assertEqual(self.call('post',data=self.payload(),user=self.rep).status_code,403)
        self.assertEqual(self.call('get',user=self.other,org=self.org2.id).json()['results'],[])
    def test_conflict_and_nonoverlap(self):
        p=self.payload();self.assertEqual(self.call('post',data=p).status_code,201)
        self.assertEqual(self.call('post',data=p).status_code,409)
        p['starts_at']=(timezone.now()+timedelta(days=4)).isoformat()
        p['ends_at']=(timezone.now()+timedelta(days=4,hours=1)).isoformat()
        self.assertEqual(self.call('post',data=p).status_code,201)
    def test_status_and_history(self):
        aid=self.call('post',data=self.payload()).json()['appointment']['id']
        self.assertEqual(self.call('post',f'/api/appointments/{aid}/status/',{'status':'confirmed'}).status_code,200)
        self.assertEqual(self.call('post',f'/api/appointments/{aid}/status/',{'status':'completed'}).status_code,200)
        self.assertEqual(self.call('post',f'/api/appointments/{aid}/status/',{'status':'cancelled'}).status_code,409)
        self.assertEqual(AppointmentEvent.objects.filter(appointment_id=aid).count(),3)
    def test_invalid_time_and_foreign_property(self):
        p=self.payload();p['ends_at']=p['starts_at'];self.assertEqual(self.call('post',data=p).status_code,400)
        p=self.payload();p['property_id']=str(__import__('uuid').uuid4());self.assertEqual(self.call('post',data=p).status_code,400)
    def test_options_are_real_records(self):
        r=self.call('get','/api/appointments/options/');self.assertEqual(r.status_code,200)
        self.assertEqual(len(r.json()['properties']),1)
