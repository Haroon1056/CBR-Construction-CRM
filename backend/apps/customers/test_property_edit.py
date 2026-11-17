"""Focused regression for direct property edit/delete and Lead protection."""
import json
from django.test import TestCase
from accounts.models import User, Organization, Membership
from apps.customers.models import Customer, CustomerProperty
from apps.leads.models import Lead

class PropertyEditTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user=User.objects.create_user(email='prop-edit-owner@example.com', password='StrongPass#123', email_verified=True)
        cls.other=User.objects.create_user(email='prop-edit-other@example.com', password='StrongPass#123', email_verified=True)
        cls.org=Organization.objects.create(name='Property Edit A', created_by=cls.user)
        cls.org2=Organization.objects.create(name='Property Edit B', created_by=cls.other)
        Membership.objects.create(user=cls.user, organization=cls.org, role='owner')
        Membership.objects.create(user=cls.other, organization=cls.org2, role='owner')
        cls.customer=Customer.objects.create(organization=cls.org,created_by=cls.user,first_name='Test',last_name='Owner',phone='5550109000',phone_digits='5550109000')
        cls.prop=CustomerProperty.objects.create(customer=cls.customer,street='1 Oak St',city='Austin',state='TX',postal_code='78701',is_primary=True)
    def call(self,method,prop=None, data=None,user=None,org=None):
        self.client.force_login(user or self.user)
        path=f'/api/customers/{self.customer.pk}/properties/{prop or self.prop.pk}/'
        kwargs={'HTTP_X_ORGANIZATION_ID':str((org or self.org).pk)}
        if method=='patch':return self.client.patch(path,data=json.dumps(data),content_type='application/json',**kwargs)
        return self.client.delete(path,**kwargs)
    def test_edit_preserves_id_and_customer(self):
        result=self.call('patch',data={'street':'9 Oak St','roof_type':'Metal','is_primary':True})
        self.assertEqual(result.status_code,200,result.content)
        self.prop.refresh_from_db()
        self.assertEqual(self.prop.street,'9 Oak St')
        self.assertEqual(self.prop.roof_type,'Metal')
        self.assertEqual(self.prop.customer_id,self.customer.pk)
    def test_cross_company_cannot_edit_or_delete(self):
        self.assertEqual(self.call('patch',data={'city':'Miami'},user=self.other,org=self.org2).status_code,404)
        self.assertEqual(self.call('delete',user=self.other,org=self.org2).status_code,404)
    def test_lead_linked_property_is_protected(self):
        lead=Lead.objects.create(organization=self.org,created_by=self.user,first_name='Lead',last_name='Customer',phone='5550109001',phone_digits='5550109001',source='website',service_needed='roof_repair',status='won')
        self.prop.source_lead=lead
        self.prop.save(update_fields=['source_lead'])
        self.assertEqual(self.call('patch',data={'city':'Dallas'}).status_code,409)
        self.assertEqual(self.call('delete').status_code,409)
    def test_delete_direct_property_and_promote_remainder(self):
        second=CustomerProperty.objects.create(customer=self.customer,street='2 Elm St',city='Austin',state='TX',postal_code='78702')
        response=self.call('delete')
        self.assertEqual(response.status_code,200,response.content)
        self.assertFalse(CustomerProperty.objects.filter(pk=self.prop.pk).exists())
        second.refresh_from_db()
        self.assertTrue(second.is_primary)
    def test_delete_refuses_existing_gallery(self):
        from io import BytesIO
        from PIL import Image
        from django.core.files.base import ContentFile
        from apps.customers.models import CustomerPropertyPhoto
        buffer=BytesIO();Image.new('RGB',(30,30),'red').save(buffer,'JPEG')
        photo=CustomerPropertyPhoto(property=self.prop,uploaded_by=self.user)
        photo.image.save('test-photo-protected.jpg',ContentFile(buffer.getvalue()),save=True)
        self.assertEqual(self.call('delete').status_code,409)
        self.assertTrue(CustomerProperty.objects.filter(pk=self.prop.pk).exists())
        photo.image.delete(save=False)
    def test_reject_invalid_data(self):
        self.assertEqual(self.call('patch',data={'street':''}).status_code,400)
        self.assertEqual(self.call('patch',data={'organization':'changed'}).status_code,400)
