"""M12 test suite runs entirely on Django's isolated test DB."""
from decimal import Decimal
from datetime import date
from unittest.mock import patch
from django.test import TestCase
from rest_framework.test import APIRequestFactory,force_authenticate
from rest_framework.exceptions import ValidationError
from accounts.models import User,Organization,Membership
from apps.customers.models import Customer,CustomerProperty
from apps.projects.models import Project
from .models import Supplier,Material,PurchaseOrder,PurchaseItem,StockMovement
from .serializers import MaterialSerializer,PurchaseOrderSerializer
from .services import change_stock,receive,transition,use_for_project
from . import views

class MaterialsWorkflowTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user=User.objects.create_user(email='m12owner@example.com',password='testpass',email_verified=True)
        cls.other=User.objects.create_user(email='m12other@example.com',password='testpass',email_verified=True)
        cls.org=Organization.objects.create(name='M12 Test',created_by=cls.user)
        cls.other_org=Organization.objects.create(name='M12 Other',created_by=cls.other)
        cls.member=Membership.objects.create(organization=cls.org,user=cls.user,role='owner',is_active=True)
        cls.foreign=Membership.objects.create(organization=cls.other_org,user=cls.other,role='owner',is_active=True)
        cls.supplier=Supplier.objects.create(organization=cls.org,code='M12-S',name='Test Roofing Supply')
        cls.foreign_supplier=Supplier.objects.create(organization=cls.other_org,code='M12-S',name='Foreign Supply')
        cls.material=Material.objects.create(organization=cls.org,sku='M12-SHING',name='Roofing Shingles',unit='bundle',unit_cost=Decimal('30'),reorder_level=Decimal('12'))
        cls.foreign_material=Material.objects.create(organization=cls.other_org,sku='M12-SHING',name='Private Shingles')
        cls.customer=Customer.objects.create(organization=cls.org,created_by=cls.user,first_name='Jamie',last_name='Buyer',phone='555-4400')
        cls.property=CustomerProperty.objects.create(customer=cls.customer,street='1 Project Drive')
        cls.project=Project.objects.create(organization=cls.org,customer=cls.customer,property=cls.property,created_by=cls.user,title='M12 Roofing Job')
        cls.foreign_customer=Customer.objects.create(organization=cls.other_org,created_by=cls.other,first_name='Foreign',last_name='Buyer',phone='555-7781')
        cls.foreign_property=CustomerProperty.objects.create(customer=cls.foreign_customer,street='Private Drive')
        cls.foreign_project=Project.objects.create(organization=cls.other_org,customer=cls.foreign_customer,property=cls.foreign_property,created_by=cls.other,title='Private Job')

    def make_order(self):
        o=PurchaseOrder.objects.create(organization=self.org,number='PO-1001',supplier=self.supplier,created_by=self.user,order_date=date.today())
        item=PurchaseItem.objects.create(order=o,material=self.material,quantity=Decimal('10'),unit_price=Decimal('30'))
        return o,item

    def request(self,verb,url,payload=None):
        r=getattr(APIRequestFactory(),verb)(url,payload,format='json');force_authenticate(r,user=self.user);return r

    def test_foreign_supplier_rejected_on_material(self):
        s=MaterialSerializer(data={'name':'Test','sku':'X','supplier':str(self.foreign_supplier.id)},context={'organization':self.org})
        self.assertFalse(s.is_valid());self.assertIn('supplier',s.errors)

    def test_foreign_material_rejected_on_po_item(self):
        data={'supplier':str(self.supplier.id),'order_date':date.today().isoformat(),'items':[{'material':str(self.foreign_material.id),'quantity':'1','unit_price':'2'}]}
        s=PurchaseOrderSerializer(data=data,context={'organization':self.org})
        self.assertFalse(s.is_valid());self.assertIn('items',s.errors)

    def test_foreign_project_rejected_on_order(self):
        data={'supplier':str(self.supplier.id),'project':str(self.foreign_project.id),'order_date':date.today().isoformat(),'items':[{'material':str(self.material.id),'quantity':'1','unit_price':'2'}]}
        s=PurchaseOrderSerializer(data=data,context={'organization':self.org})
        self.assertFalse(s.is_valid());self.assertIn('project',s.errors)

    def test_duplicate_material_lines_rejected(self):
        line={'material':str(self.material.id),'quantity':'1','unit_price':'2'}
        s=PurchaseOrderSerializer(data={'supplier':str(self.supplier.id),'order_date':date.today().isoformat(),'items':[line,line]},context={'organization':self.org})
        self.assertFalse(s.is_valid())

    def test_creating_order_does_not_add_stock(self):
        self.make_order();self.material.refresh_from_db();self.assertEqual(self.material.qty_on_hand,0)

    def test_invalid_status_transition_rejected(self):
        order,_=self.make_order()
        with self.assertRaises(ValidationError):transition(self.org,self.user,order.pk,'received')

    def test_approval_process(self):
        order,_=self.make_order()
        for status in ('submitted','approved','ordered'):transition(self.org,self.user,order.id,status)
        order.refresh_from_db();self.assertEqual(order.status,'ordered');self.assertEqual(order.approved_by,self.user)

    def test_receipt_requires_ordered_po(self):
        order,item=self.make_order()
        with self.assertRaises(ValidationError):receive(self.org,self.user,order.id,[{'id':str(item.id),'quantity':'2'}])

    def test_partial_receipt_and_exact_final_receipt(self):
        order,item=self.make_order()
        for state in ('submitted','approved','ordered'):transition(self.org,self.user,order.pk,state)
        receive(self.org,self.user,order.pk,[{'id':str(item.pk),'quantity':'4'}]);order.refresh_from_db()
        self.assertEqual(order.status,'part_received')
        self.material.refresh_from_db();self.assertEqual(self.material.qty_on_hand,Decimal('4'))
        receive(self.org,self.user,order.pk,[{'id':str(item.pk),'quantity':'6'}]);order.refresh_from_db()
        self.assertEqual(order.status,'received')
        self.material.refresh_from_db();self.assertEqual(self.material.qty_on_hand,Decimal('10'))
        self.assertEqual(StockMovement.objects.filter(order_item=item).count(),2)

    def test_overreceipt_does_not_increase_stock(self):
        order,item=self.make_order()
        for state in ('submitted','approved','ordered'):transition(self.org,self.user,order.pk,state)
        with self.assertRaises(ValidationError):receive(self.org,self.user,order.pk,[{'id':str(item.pk),'quantity':'11'}])
        self.material.refresh_from_db();self.assertEqual(self.material.qty_on_hand,0)

    def test_duplicate_receipt_line_rejected_atomically(self):
        order,item=self.make_order()
        for state in ('submitted','approved','ordered'):transition(self.org,self.user,order.pk,state)
        with self.assertRaises(ValidationError):receive(self.org,self.user,order.pk,[{'id':str(item.pk),'quantity':'2'},{'id':str(item.pk),'quantity':'3'}])
        self.material.refresh_from_db();self.assertEqual(self.material.qty_on_hand,0)

    def test_stock_underflow_blocked(self):
        with self.assertRaises(ValidationError):change_stock(self.org,self.user,self.material.pk,-1,'adjustment',notes='Test')
        self.assertFalse(StockMovement.objects.filter(material=self.material).exists())

    def test_project_issue_updates_project_material_without_duplicate_expense(self):
        change_stock(self.org,self.user,self.material.id,10,'opening')
        use_for_project(self.org,self.user,self.material.id,self.project,3)
        self.material.refresh_from_db();self.assertEqual(self.material.qty_on_hand,Decimal('7'))
        record=self.project.materials.get(name=self.material.name)
        self.assertEqual(record.quantity,Decimal('3'))
        self.assertEqual(self.project.expenses.count(),0)

    def test_foreign_project_issue_rejected(self):
        change_stock(self.org,self.user,self.material.pk,5,'opening')
        with self.assertRaises(ValidationError):use_for_project(self.org,self.user,self.material.pk,self.foreign_project,2)
        self.material.refresh_from_db();self.assertEqual(self.material.qty_on_hand,5)

    def test_cross_organization_detail_returns_404(self):
        r=self.request('get',f'/api/materials/materials/{self.foreign_material.pk}/')
        with patch('apps.materials.views.membership',return_value=self.member):
            response=views.material_detail(r,pk=self.foreign_material.pk)
        self.assertEqual(response.status_code,404)

    def test_cross_org_order_create_rejected(self):
        r=self.request('post','/api/materials/orders/',{'supplier':str(self.foreign_supplier.id),'order_date':date.today().isoformat(),'items':[{'material':str(self.material.pk),'quantity':'1','unit_price':'4'}]})
        with patch('apps.materials.views.membership',return_value=self.member):response=views.orders(r)
        self.assertEqual(response.status_code,400)

    def test_manual_opening_stock_once(self):
        payload={'material':str(self.material.pk),'quantity':'8'}
        with patch('apps.materials.views.membership',return_value=self.member):
            r=views.opening_stock(self.request('post','/api/materials/stock/opening/',payload))
            self.assertEqual(r.status_code,201)
            r2=views.opening_stock(self.request('post','/api/materials/stock/opening/',payload))
            self.assertEqual(r2.status_code,400)

    def test_supplier_code_duplicate_validated(self):
        from .serializers import SupplierSerializer
        s=SupplierSerializer(data={'code':self.supplier.code,'name':'Another Supplier'},context={'organization':self.org})
        self.assertFalse(s.is_valid());self.assertIn('code',s.errors)

    def test_duplicate_sku_validated(self):
        s=MaterialSerializer(data={'sku':self.material.sku,'name':'Other'},context={'organization':self.org})
        self.assertFalse(s.is_valid());self.assertIn('sku',s.errors)

    def test_supplier_minimum_order_enforced(self):
        self.supplier.min_order=Decimal('1000');self.supplier.save(update_fields=['min_order'])
        order,_=self.make_order()
        with self.assertRaises(ValidationError):transition(self.org,self.user,order.pk,'submitted')
        order.refresh_from_db();self.assertEqual(order.status,'draft')

    def test_negative_order_discount_rejected(self):
        s=PurchaseOrderSerializer(data={'supplier':str(self.supplier.id),'order_date':date.today().isoformat(),'discount':'-5','items':[{'material':str(self.material.id),'quantity':'1','unit_price':'3'}]},context={'organization':self.org})
        self.assertFalse(s.is_valid());self.assertIn('discount',s.errors)

    def test_order_discount_cannot_exceed_subtotal(self):
        s=PurchaseOrderSerializer(data={'supplier':str(self.supplier.id),'order_date':date.today().isoformat(),'discount':'100','items':[{'material':str(self.material.id),'quantity':'1','unit_price':'3'}]},context={'organization':self.org})
        self.assertFalse(s.is_valid());self.assertIn('discount',s.errors)
