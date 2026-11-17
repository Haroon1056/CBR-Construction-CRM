"""Module 12: tenant-scoped procurement and inventory ledger."""
import uuid
from decimal import Decimal
from django.conf import settings
from django.db import models
from apps.leads.attachments_models import PrivateLeadStorage

def ident(): return uuid.uuid4()

class Supplier(models.Model):
    id=models.UUIDField(primary_key=True,default=ident,editable=False)
    organization=models.ForeignKey('accounts.Organization',on_delete=models.PROTECT)
    code=models.CharField(max_length=40)
    name=models.CharField(max_length=180)
    supplier_type=models.CharField(max_length=60,default='Material Supplier')
    description=models.TextField(blank=True)
    contact_name=models.CharField(max_length=120,blank=True)
    contact_position=models.CharField(max_length=90,blank=True)
    phone=models.CharField(max_length=50,blank=True)
    email=models.EmailField(blank=True)
    website=models.URLField(blank=True)
    tax_id=models.CharField(max_length=70,blank=True)
    address=models.CharField(max_length=250,blank=True)
    city=models.CharField(max_length=100,blank=True)
    state=models.CharField(max_length=80,blank=True)
    postal_code=models.CharField(max_length=30,blank=True)
    country=models.CharField(max_length=70,default='United States')
    payment_terms=models.CharField(max_length=60,default='Net 30')
    lead_days=models.PositiveSmallIntegerField(default=3)
    min_order=models.DecimalField(max_digits=12,decimal_places=2,default=0)
    categories=models.JSONField(default=list,blank=True)
    notes=models.TextField(blank=True)
    preferred=models.BooleanField(default=False)
    active=models.BooleanField(default=True)
    created_at=models.DateTimeField(auto_now_add=True)
    updated_at=models.DateTimeField(auto_now=True)
    class Meta:
        ordering=['name']
        constraints=[models.UniqueConstraint(fields=['organization','code'],name='m12_supplier_code_org')]

class Material(models.Model):
    id=models.UUIDField(primary_key=True,default=ident,editable=False)
    organization=models.ForeignKey('accounts.Organization',on_delete=models.PROTECT)
    name=models.CharField(max_length=200)
    sku=models.CharField(max_length=70)
    category=models.CharField(max_length=85,default='Shingles')
    brand=models.CharField(max_length=90,blank=True)
    unit=models.CharField(max_length=30,default='each')
    description=models.TextField(blank=True)
    tags=models.JSONField(default=list,blank=True)
    supplier=models.ForeignKey(Supplier,null=True,blank=True,on_delete=models.PROTECT,related_name='materials')
    supplier_sku=models.CharField(max_length=90,blank=True)
    supplier_part=models.CharField(max_length=90,blank=True)
    location=models.CharField(max_length=130,default='Main Warehouse')
    bin_code=models.CharField(max_length=65,blank=True)
    qty_on_hand=models.DecimalField(max_digits=14,decimal_places=3,default=0)
    reorder_level=models.DecimalField(max_digits=14,decimal_places=3,default=0)
    max_stock=models.DecimalField(max_digits=14,decimal_places=3,default=0)
    unit_cost=models.DecimalField(max_digits=14,decimal_places=2,default=0)
    sell_price=models.DecimalField(max_digits=14,decimal_places=2,default=0)
    tax_rate=models.DecimalField(max_digits=6,decimal_places=3,default=0)
    track_inventory=models.BooleanField(default=True)
    allow_backorders=models.BooleanField(default=False)
    active=models.BooleanField(default=True)
    visible_in_estimates=models.BooleanField(default=True)
    notes=models.TextField(blank=True)
    created_at=models.DateTimeField(auto_now_add=True)
    updated_at=models.DateTimeField(auto_now=True)
    class Meta:
        ordering=['name']
        constraints=[models.UniqueConstraint(fields=['organization','sku'],name='m12_material_sku_org')]

class PurchaseOrder(models.Model):
    STATUS=[('draft','Draft'),('submitted','Pending Approval'),('approved','Approved'),('ordered','Ordered'),('part_received','Part Received'),('received','Received'),('cancelled','Cancelled')]
    id=models.UUIDField(primary_key=True,default=ident,editable=False)
    organization=models.ForeignKey('accounts.Organization',on_delete=models.PROTECT)
    number=models.CharField(max_length=45)
    supplier=models.ForeignKey(Supplier,on_delete=models.PROTECT,related_name='orders')
    project=models.ForeignKey('projects.Project',null=True,blank=True,on_delete=models.PROTECT,related_name='material_purchase_orders')
    status=models.CharField(max_length=20,choices=STATUS,default='draft')
    order_date=models.DateField()
    expected_date=models.DateField(null=True,blank=True)
    ship_to=models.CharField(max_length=240,default='Main Warehouse')
    billing_address=models.CharField(max_length=300,blank=True)
    discount=models.DecimalField(max_digits=14,decimal_places=2,default=0)
    shipping=models.DecimalField(max_digits=14,decimal_places=2,default=0)
    notes=models.TextField(blank=True)
    internal_notes=models.TextField(blank=True)
    created_by=models.ForeignKey(settings.AUTH_USER_MODEL,on_delete=models.PROTECT,related_name='created_m12_orders')
    approved_by=models.ForeignKey(settings.AUTH_USER_MODEL,null=True,blank=True,on_delete=models.PROTECT,related_name='approved_m12_orders')
    created_at=models.DateTimeField(auto_now_add=True)
    updated_at=models.DateTimeField(auto_now=True)
    class Meta:
        ordering=['-created_at']
        constraints=[models.UniqueConstraint(fields=['organization','number'],name='m12_po_number_org')]

class PurchaseItem(models.Model):
    id=models.UUIDField(primary_key=True,default=ident,editable=False)
    order=models.ForeignKey(PurchaseOrder,on_delete=models.CASCADE,related_name='items')
    material=models.ForeignKey(Material,on_delete=models.PROTECT)
    quantity=models.DecimalField(max_digits=14,decimal_places=3)
    received_qty=models.DecimalField(max_digits=14,decimal_places=3,default=0)
    unit_price=models.DecimalField(max_digits=14,decimal_places=2)
    discount_percent=models.DecimalField(max_digits=6,decimal_places=3,default=0)
    tax_percent=models.DecimalField(max_digits=6,decimal_places=3,default=0)
    class Meta:
        constraints=[models.UniqueConstraint(fields=['order','material'],name='m12_item_unique_order_material')]

class StockMovement(models.Model):
    TYPES=[('opening','Opening'),('receipt','Receipt'),('adjustment','Adjustment'),('project_usage','Project Usage'),('return','Return')]
    id=models.UUIDField(primary_key=True,default=ident,editable=False)
    organization=models.ForeignKey('accounts.Organization',on_delete=models.PROTECT)
    material=models.ForeignKey(Material,on_delete=models.PROTECT,related_name='movements')
    movement_type=models.CharField(max_length=20,choices=TYPES)
    quantity=models.DecimalField(max_digits=14,decimal_places=3) # signed
    unit_cost_snapshot=models.DecimalField(max_digits=14,decimal_places=2,default=0)
    order_item=models.ForeignKey(PurchaseItem,null=True,blank=True,on_delete=models.PROTECT,related_name='receipts')
    project=models.ForeignKey('projects.Project',null=True,blank=True,on_delete=models.PROTECT)
    reference=models.CharField(max_length=100,blank=True)
    notes=models.CharField(max_length=350,blank=True)
    actor=models.ForeignKey(settings.AUTH_USER_MODEL,on_delete=models.PROTECT)
    created_at=models.DateTimeField(auto_now_add=True)
    class Meta: ordering=['-created_at']

class MaterialFile(models.Model):
    id=models.UUIDField(primary_key=True,default=ident,editable=False)
    organization=models.ForeignKey('accounts.Organization',on_delete=models.PROTECT)
    supplier=models.ForeignKey(Supplier,null=True,blank=True,on_delete=models.CASCADE,related_name='files')
    material=models.ForeignKey(Material,null=True,blank=True,on_delete=models.CASCADE,related_name='files')
    order=models.ForeignKey(PurchaseOrder,null=True,blank=True,on_delete=models.CASCADE,related_name='files')
    file=models.FileField(storage=PrivateLeadStorage(),upload_to='materials/%Y/%m/')
    filename=models.CharField(max_length=200)
    content_type=models.CharField(max_length=90)
    uploaded_by=models.ForeignKey(settings.AUTH_USER_MODEL,on_delete=models.PROTECT)
    created_at=models.DateTimeField(auto_now_add=True)

class ProcurementEvent(models.Model):
    id=models.UUIDField(primary_key=True,default=ident,editable=False)
    organization=models.ForeignKey('accounts.Organization',on_delete=models.CASCADE)
    actor=models.ForeignKey(settings.AUTH_USER_MODEL,null=True,on_delete=models.SET_NULL)
    action=models.CharField(max_length=75)
    detail=models.CharField(max_length=300,blank=True)
    created_at=models.DateTimeField(auto_now_add=True)
    class Meta: ordering=['-created_at']
