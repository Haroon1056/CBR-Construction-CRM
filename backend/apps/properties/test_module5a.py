import json
from django.test import TestCase
from accounts.models import Organization, Membership, User
from apps.customers.models import Customer, CustomerProperty

class PropertyDirectoryTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.u = User.objects.create_user(email='prop5-owner@example.com', password='StrongPass#123', email_verified=True)
        cls.v = User.objects.create_user(email='prop5-other@example.com', password='StrongPass#123', email_verified=True)
        cls.rep = User.objects.create_user(email='prop5-rep@example.com', password='StrongPass#123', email_verified=True)
        cls.org = Organization.objects.create(name='Module5 A', created_by=cls.u)
        cls.other = Organization.objects.create(name='Module5 B', created_by=cls.v)
        Membership.objects.create(organization=cls.org, user=cls.u, role='owner')
        Membership.objects.create(organization=cls.other, user=cls.v, role='owner')
        Membership.objects.create(organization=cls.org, user=cls.rep, role='sales_rep')
        cls.c = Customer.objects.create(organization=cls.org, created_by=cls.u, first_name='Alice',last_name='Roof', phone='5125551122', phone_digits='5125551122')
        cls.p = CustomerProperty.objects.create(customer=cls.c,street='99 Elm St', city='Austin',state='TX',postal_code='78701',is_primary=True)
        cls.c2 = Customer.objects.create(organization=cls.other, created_by=cls.v, first_name='Other', last_name='Person', phone='5125553344',phone_digits='5125553344')
        cls.p2 = CustomerProperty.objects.create(customer=cls.c2,street='Secret St',city='Dallas',state='TX',postal_code='70000')

    def request(self, user, org, url):
        self.client.force_login(user)
        return self.client.get(url, HTTP_X_ORGANIZATION_ID=str(org.pk))

    def test_directory_is_tenant_scoped(self):
        r = self.request(self.u,self.org,'/api/properties/')
        self.assertEqual(r.status_code,200,r.content)
        self.assertEqual(r.json()['summary']['total'],1)
        self.assertEqual(r.json()['results'][0]['id'],str(self.p.pk))
        self.assertNotIn('Secret St',r.content.decode())

    def test_detail_cross_company_is_hidden(self):
        self.assertEqual(self.request(self.u,self.org,f'/api/properties/{self.p2.pk}/').status_code,404)
        self.assertEqual(self.request(self.v,self.other,f'/api/properties/{self.p.pk}/').status_code,404)

    def test_search_and_property_identity(self):
        r=self.request(self.u,self.org,'/api/properties/?q=Elm')
        self.assertEqual(r.json()['count'],1)
        self.assertEqual(r.json()['results'][0]['customer_id'],str(self.c.pk))
        self.assertEqual(self.request(self.u,self.org,'/api/properties/?q=Secret').json()['count'],0)

    def test_rep_does_not_read_unassigned_customer(self):
        self.assertEqual(self.request(self.rep,self.org,'/api/properties/').json()['count'],0)
        self.assertEqual(self.request(self.rep,self.org,f'/api/properties/{self.p.pk}/').status_code,404)

    def test_read_only_and_valid_filters(self):
        self.client.force_login(self.u)
        h={'HTTP_X_ORGANIZATION_ID':str(self.org.pk)}
        self.assertEqual(self.client.post('/api/properties/',data=json.dumps({}),content_type='application/json',**h).status_code,405)
        self.assertEqual(self.client.get('/api/properties/?customer_type=wrong',**h).status_code,400)
