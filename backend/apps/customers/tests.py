"""Module 4A contract tests: customer isolation, explicit conversion, linked data, profile."""
import json
from django.test import TestCase
from accounts.models import User, Organization, Membership
from apps.leads.models import Lead, LeadActivity
from .models import Customer, CustomerProperty, CustomerNote

class CustomersTests(TestCase):
    BASE='/api/customers/'
    @classmethod
    def setUpTestData(cls):
        cls.owner=User.objects.create_user(email='cust-owner@example.com', password='TestPass#123', email_verified=True)
        cls.rep=User.objects.create_user(email='cust-rep@example.com',password='TestPass#123', email_verified=True)
        cls.other=User.objects.create_user(email='cust-other@example.com',password='TestPass#123', email_verified=True)
        cls.crew=User.objects.create_user(email='cust-crew@example.com',password='TestPass#123', email_verified=True)
        cls.org=Organization.objects.create(name='CBR Test Customers',created_by=cls.owner)
        cls.org2=Organization.objects.create(name='Other Customers',created_by=cls.other)
        cls.owner_m=Membership.objects.create(user=cls.owner,organization=cls.org,role='owner')
        cls.rep_m=Membership.objects.create(user=cls.rep,organization=cls.org,role='sales_rep')
        cls.crew_m=Membership.objects.create(user=cls.crew,organization=cls.org,role='crew')
        cls.other_m=Membership.objects.create(user=cls.other,organization=cls.org2,role='owner')
    def request(self, method='get',url=None, *,user=None,org=None,data=None):
        if user is not None:self.client.force_login(user)
        return getattr(self.client,method)(url or self.BASE,
               data=json.dumps(data) if data is not None else None,content_type='application/json',
               HTTP_X_ORGANIZATION_ID=str(
                   self.org.pk if org is None else getattr(org, "pk", org)
               ))
    def payload(self,**kw):
        return {'first_name':'Robert','last_name':'Johnson','phone':'(512) 555-0149','email':'robert@example.com','customer_type':'residential','preferred_contact_methods':['phone'],'tags':[],**kw}
    def make(self,**kw):
        return self.request('post',user=self.owner,data=self.payload(**kw))
    def lead(self,*,status='won',org=None,creator=None,assigned=None,email='lead@example.com',phone='5558881122'):
        return Lead.objects.create(organization=org or self.org,created_by=creator or self.owner,assigned_to=assigned,
            first_name='Lead',last_name='Roof',email=email,phone=phone,phone_digits=''.join(c for c in phone if c.isdigit()),
            property_street='123 Maple St',property_city='Austin',property_state='TX',property_postal_code='78701',
            source='website',service_needed='roof_repair',status=status)
    def test_01_unauthenticated_and_role_denied(self):
        self.assertEqual(self.request().status_code,401)
        self.assertEqual(self.request(user=self.crew).status_code,403)
    def test_02_create_customer_and_directory_counts(self):
        result=self.make()
        self.assertEqual(result.status_code,201,result.content)
        listing=self.request(user=self.owner).json()
        self.assertEqual(listing['summary']['total'],1)
        self.assertEqual(listing['summary']['residential'],1)
        self.assertEqual(listing['results'][0]['first_name'],'Robert')
        self.assertIsNone(listing['results'][0]['lead_id'])
    def test_03_duplicate_email_and_phone_blocked(self):
        self.assertEqual(self.make().status_code,201)
        self.assertEqual(self.make(first_name='Other',phone='5557788990').status_code,409)
        self.assertEqual(self.make(first_name='Other',email='other@example.com').status_code,409)
        self.assertEqual(Customer.objects.count(),1)
    def test_04_convert_won_explicit_and_single_property(self):
        lead=self.lead()
        self.assertEqual(Customer.objects.count(),0)
        result=self.request('post',self.BASE+'convert/',user=self.owner,data={'lead_id':str(lead.pk)})
        self.assertEqual(result.status_code,201,result.content)
        self.assertEqual(result.json()['customer']['lead_id'],str(lead.pk))
        self.assertEqual(result.json()['customer']['property_count'],1)
        self.assertEqual(CustomerProperty.objects.count(),1)
        self.assertEqual(self.request('post',self.BASE+'convert/',user=self.owner,data={'lead_id':str(lead.pk)}).status_code,409)
    def test_05_cannot_convert_open_or_archived(self):
        from django.utils import timezone
        l=self.lead(status='new')
        self.assertEqual(self.request('post',self.BASE+'convert/',user=self.owner,data={'lead_id':str(l.pk)}).status_code,409)
        l.status='won';l.archived_at=timezone.now();l.save()
        self.assertEqual(self.request('post',self.BASE+'convert/',user=self.owner,data={'lead_id':str(l.pk)}).status_code,404)
    def test_06_cross_company_access_denied(self):
        rid=self.make().json()['customer']['id']
        self.assertEqual(self.request('get',self.BASE+rid+'/',user=self.other,org=self.org2).status_code,404)
        self.assertEqual(self.request(user=self.other,org=self.org2).json()['count'],0)
        l=self.lead()
        self.assertEqual(self.request('post',self.BASE+'convert/',user=self.other,org=self.org2,data={'lead_id':str(l.pk)}).status_code,404)
    def test_07_representative_scope_and_write_denied(self):
        rid=self.make().json()['customer']['id']
        self.assertEqual(self.request(user=self.rep).json()['count'],0)
        self.assertEqual(self.request('post',user=self.rep,data=self.payload(phone='5552224433',email='new@example.com')).status_code,403)
        self.assertEqual(self.request('patch',self.BASE+rid+'/',user=self.rep,data={'first_name':'Changed'}).status_code,403)
        assigned=self.lead(assigned=self.rep_m)
        self.request('post',self.BASE+'convert/',user=self.owner,data={'lead_id':str(assigned.pk)})
        self.assertEqual(self.request(user=self.rep).json()['count'],1)
    def test_08_customer_patch_synchronizes_linked_lead(self):
        lead=self.lead()
        c=self.request('post',self.BASE+'convert/',user=self.owner,data={'lead_id':str(lead.pk)}).json()['customer']
        result=self.request('patch',self.BASE+c['id']+'/',user=self.owner,data={'phone':'(512) 555-7777','first_name':'Amended'})
        self.assertEqual(result.status_code,200,result.content)
        lead.refresh_from_db()
        self.assertEqual(lead.first_name,'Amended')
        self.assertEqual(lead.phone_digits,'5125557777')
        self.assertTrue(LeadActivity.objects.filter(lead=lead,summary='Contact updated from Customer profile').exists())
    def test_09_linked_customer_reads_live_lead_contact(self):
        lead=self.lead()
        rid=self.request('post',self.BASE+'convert/',user=self.owner,data={'lead_id':str(lead.pk)}).json()['customer']['id']
        lead.first_name='UpdatedViaLead';lead.save(update_fields=['first_name'])
        response=self.request('get',self.BASE+rid+'/',user=self.owner)
        self.assertEqual(response.json()['customer']['first_name'],'UpdatedViaLead')
    def test_10_properties_and_notes_with_activity(self):
        rid=self.make().json()['customer']['id']
        p=self.request('post',self.BASE+rid+'/properties/',user=self.owner,data={
            'street':'16 Oak Ave','city':'Austin','state':'TX','postal_code':'78702','is_primary':True})
        self.assertEqual(p.status_code,201,p.content)
        note=self.request('post',self.BASE+rid+'/notes/',user=self.owner,data={'body':'Phone call scheduled'})
        self.assertEqual(note.status_code,201,note.content)
        detail=self.request('get',self.BASE+rid+'/',user=self.owner).json()['customer']
        self.assertEqual(detail['property_count'],1)
        self.assertEqual(detail['notes'][0]['body'],'Phone call scheduled')
        self.assertGreaterEqual(len(detail['activity']),3)
    def test_11_invalid_customer_property_and_note_rejected(self):
        rid=self.make().json()['customer']['id']
        self.assertEqual(self.request('post',self.BASE+rid+'/properties/',user=self.owner,data={'street':'Fake'}).status_code,400)
        self.assertEqual(self.request('post',self.BASE+rid+'/notes/',user=self.owner,data={'body':''}).status_code,400)
    def test_12_no_cross_company_contact_merge(self):
        self.assertEqual(self.make().status_code,201)
        r=self.request('post',self.BASE,user=self.other,org=self.org2,data=self.payload())
        self.assertEqual(r.status_code,201,r.content)
        self.assertEqual(Customer.objects.count(),2)
    def test_13_explicit_won_conversion_does_not_change_lead_status(self):
        lead=self.lead()
        self.request('post',self.BASE+'convert/',user=self.owner,data={'lead_id':str(lead.pk)})
        lead.refresh_from_db()
        self.assertEqual(lead.status,'won')
    def test_14_filters_and_paging_are_scoped(self):
        self.make();self.make(first_name='Sally',phone='5559911000',email='sally@example.com',customer_type='commercial')
        listing=self.request('get',self.BASE+'?customer_type=commercial&q=Sally',user=self.owner).json()
        self.assertEqual(listing['count'],1)
        self.assertEqual(listing['summary']['total'],2)
        self.assertEqual(self.request('get',self.BASE+'?page=0',user=self.owner).status_code,400)
