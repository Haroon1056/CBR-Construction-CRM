import json
from django.test import TestCase
from accounts.models import Organization, Membership, User
from apps.customers.models import Customer, CustomerProperty, CustomerEvent
from .models import RoofAsset

class RoofAssetTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.owner=User.objects.create_user(email='roofasset-owner@example.com',password='StrongPass#123',email_verified=True)
        cls.other=User.objects.create_user(email='roofasset-other@example.com',password='StrongPass#123',email_verified=True)
        cls.rep=User.objects.create_user(email='roofasset-rep@example.com',password='StrongPass#123',email_verified=True)
        cls.org=Organization.objects.create(name='Roof Asset Org A',created_by=cls.owner)
        cls.org2=Organization.objects.create(name='Roof Asset Org B',created_by=cls.other)
        Membership.objects.create(user=cls.owner,organization=cls.org,role='owner')
        Membership.objects.create(user=cls.other,organization=cls.org2,role='owner')
        Membership.objects.create(user=cls.rep,organization=cls.org,role='sales_rep')
        cls.c=Customer.objects.create(organization=cls.org,created_by=cls.owner,first_name='John',last_name='Roof',phone='5125551234')
        cls.p=CustomerProperty.objects.create(customer=cls.c,street='100 Oak',city='Austin',state='TX',postal_code='78701')
    def call(self, method='get', body=None, user=None, org=None, prop=None):
        self.client.force_login(user or self.owner)
        url=f'/api/properties/{prop or self.p.pk}/roof-asset/'
        kwargs={'HTTP_X_ORGANIZATION_ID':str((org or self.org).pk)}
        if method=='patch': return self.client.patch(url, data=json.dumps(body),content_type='application/json',**kwargs)
        return self.client.get(url,**kwargs)
    def test_empty_asset_reads_null(self):
        self.assertIsNone(self.call().json()['roof_asset'])
    def test_create_and_persist_updates_without_property_duplication(self):
        r=self.call('patch',{'installation_year':2015,'condition':'good','roof_material':'Asphalt Shingle'})
        self.assertEqual(r.status_code,200,r.content)
        self.assertEqual(self.call().json()['roof_asset']['installation_year'],2015)
        self.assertEqual(RoofAsset.objects.count(),1)
        self.assertEqual(CustomerProperty.objects.count(),1)
        self.assertTrue(CustomerEvent.objects.filter(customer=self.c,summary='Roof specifications updated').exists())
    def test_cross_company_hidden(self):
        self.assertEqual(self.call(user=self.other,org=self.org2).status_code,404)
        self.assertEqual(self.call('patch',{'condition':'poor'},user=self.other,org=self.org2).status_code,404)
    def test_rep_cannot_edit(self):
        self.assertEqual(self.call('patch',{'condition':'good'},user=self.rep).status_code,403)
    def test_invalid_data_rejected_without_asset(self):
        self.assertEqual(self.call('patch',{'condition':'excellent'}).status_code,400)
        self.assertEqual(self.call('patch',{'skylights':-1}).status_code,400)
        self.assertEqual(self.call('patch',{'roof_type':'Tile'}).status_code,400)
        self.assertFalse(RoofAsset.objects.exists())
    def test_warranty_precedes_installation_rejected(self):
        self.assertEqual(self.call('patch',{'installation_year':2020,'warranty_expiry_year':2015}).status_code,400)
