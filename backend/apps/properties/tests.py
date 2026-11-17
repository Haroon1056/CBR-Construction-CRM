"""Module 5C RoofMeasurement tests; existing test_module5a and test_roof_asset remain unchanged."""
import json
from django.test import TestCase
from accounts.models import Organization, Membership, User
from apps.customers.models import Customer, CustomerProperty, CustomerEvent
from .models import RoofMeasurement

class RoofMeasurementTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.owner=User.objects.create_user(email='m5c-owner@example.com', password='StrongPass#123', email_verified=True)
        cls.other=User.objects.create_user(email='m5c-other@example.com', password='StrongPass#123', email_verified=True)
        cls.rep=User.objects.create_user(email='m5c-rep@example.com', password='StrongPass#123', email_verified=True)
        cls.org=Organization.objects.create(name='5C Measurements', created_by=cls.owner)
        cls.org2=Organization.objects.create(name='5C Outside', created_by=cls.other)
        Membership.objects.create(organization=cls.org,user=cls.owner,role='owner')
        Membership.objects.create(organization=cls.org2,user=cls.other,role='owner')
        Membership.objects.create(organization=cls.org,user=cls.rep,role='sales_rep')
        cls.customer=Customer.objects.create(organization=cls.org,created_by=cls.owner,first_name='Test',last_name='Roof',phone='5551234567')
        cls.prop=CustomerProperty.objects.create(customer=cls.customer,street='5C Testing',city='Austin',state='TX',postal_code='78701')
    def req(self, method='get', payload=None, user=None, org=None):
        self.client.force_login(user or self.owner)
        url=f'/api/properties/{self.prop.pk}/measurements/'
        headers={'HTTP_X_ORGANIZATION_ID':str((org or self.org).pk)}
        if method=='patch':
            return self.client.patch(url,json.dumps(payload),content_type='application/json',**headers)
        return self.client.get(url,**headers)
    def test_empty_read_does_not_create_row(self):
        r=self.req()
        self.assertEqual(r.status_code,200)
        self.assertIsNone(r.json()['measurements'])
        self.assertEqual(RoofMeasurement.objects.count(),0)
    def test_update_persists_on_original_property(self):
        r=self.req('patch',{'roof_area_sqft':'2450.50','pitch_rise':6,'facets':8,'source':'contractor'})
        self.assertEqual(r.status_code,200,r.content)
        self.assertEqual(self.req().json()['measurements']['roof_area_sqft'],'2450.50')
        self.assertEqual(RoofMeasurement.objects.count(),1)
        self.assertEqual(CustomerProperty.objects.count(),1)
        self.assertTrue(CustomerEvent.objects.filter(customer=self.customer,summary='Roof measurements updated').exists())
    def test_patch_keeps_other_measurement_fields(self):
        self.req('patch',{'roof_area_sqft':'1200.00','perimeter_ft':'140.50'})
        self.req('patch',{'facets':5})
        self.assertEqual(self.req().json()['measurements']['perimeter_ft'],'140.50')
    def test_reject_invalid_without_creating_row(self):
        for payload in ({'roof_area_sqft':'-2'},{'roof_area_sqft':'NaN'},{'pitch_rise':25},{'facets':0},{'source':'guess'},{'measured_on':'2099-01-01'}):
            self.assertEqual(self.req('patch',payload).status_code,400,payload)
        self.assertFalse(RoofMeasurement.objects.exists())
    def test_other_organization_cannot_read_or_write(self):
        self.assertEqual(self.req(user=self.other,org=self.org2).status_code,404)
        self.assertEqual(self.req('patch',{'facets':3},user=self.other,org=self.org2).status_code,404)
    def test_sales_rep_cannot_write(self):
        self.assertEqual(self.req('patch',{'facets':3},user=self.rep).status_code,403)

from io import BytesIO
from PIL import Image
from django.core.files.uploadedfile import SimpleUploadedFile
from .models import RoofTrace

class RoofTraceTests(RoofMeasurementTests):
    """Exercises the same organization scope and role fixture as Module 5C."""
    def trace_req(self, method='get', payload=None, user=None, org=None):
        self.client.force_login(user or self.owner)
        url=f'/api/properties/{self.prop.pk}/roof-trace/'
        headers={'HTTP_X_ORGANIZATION_ID':str((org or self.org).pk)}
        if method=='patch':
            return self.client.patch(url,json.dumps(payload),content_type='application/json',**headers)
        return self.client.get(url,**headers)
    def test_trace_empty_and_valid_geometry(self):
        self.assertIsNone(self.trace_req().json()['trace'])
        payload={'points':[[.1,.1],[.8,.1],[.8,.8]],'scale_points':[[.1,.1],[.3,.1]],'known_distance_ft':'12.00','overhead_confirmed':True}
        self.assertEqual(self.trace_req('patch',payload).status_code,200)
        self.assertEqual(RoofTrace.objects.filter(property_id=self.prop.pk).count(),1)
        self.assertEqual(CustomerProperty.objects.count(),1)
    def test_bad_geometry_rejected(self):
        for payload in ({'points':[[1.1,.5],[.2,.4],[.5,.6]]},{'points':[[.1,.2]]},{'scale_points':[[.2,.2]]},{'known_distance_ft':'NaN'}):
            self.assertEqual(self.trace_req('patch',payload).status_code,400,payload)
    def test_other_company_blocked(self):
        self.assertEqual(self.trace_req(user=self.other,org=self.org2).status_code,404)
        self.assertEqual(self.trace_req('patch',{'points':[]},user=self.other,org=self.org2).status_code,404)
    def test_sales_rep_write_denied(self):
        self.assertEqual(self.trace_req('patch',{'points':[]},user=self.rep).status_code,403)
    def test_review_requires_image_and_calibration(self):
        self.assertEqual(self.trace_req('patch',{'review_state':'reviewed'}).status_code,400)
        self.assertEqual(RoofTrace.objects.count(),0)
