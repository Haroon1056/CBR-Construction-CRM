"""Module 13: tenant-safe accounts receivable. Amounts are snapshots, payments append-only."""
import uuid
from decimal import Decimal
from django.conf import settings
from django.db import models
from apps.leads.attachments_models import PrivateLeadStorage

class Invoice(models.Model):
    STATUS = [('draft','Draft'),('issued','Issued'),('void','Void')]
    id = models.UUIDField(primary_key=True,default=uuid.uuid4,editable=False)
    organization = models.ForeignKey('accounts.Organization',on_delete=models.PROTECT,related_name='billing_invoices')
    number = models.CharField(max_length=32)
    customer = models.ForeignKey('customers.Customer',on_delete=models.PROTECT,related_name='billing_invoices')
    property = models.ForeignKey('customers.CustomerProperty',on_delete=models.PROTECT)
    project = models.ForeignKey('projects.Project',on_delete=models.PROTECT,related_name='billing_invoices')
    estimate = models.ForeignKey('estimates.Estimate',null=True,blank=True,on_delete=models.PROTECT)
    contract = models.ForeignKey('contracts.Contract',null=True,blank=True,on_delete=models.PROTECT)
    status = models.CharField(max_length=12,choices=STATUS,default='draft')
    invoice_date = models.DateField()
    due_date = models.DateField()
    payment_terms = models.CharField(max_length=100,default='Net 30')
    customer_name_snapshot = models.CharField(max_length=220)
    customer_email_snapshot = models.EmailField(blank=True)
    billing_address_snapshot = models.CharField(max_length=500,blank=True)
    project_title_snapshot = models.CharField(max_length=180)
    property_address_snapshot = models.CharField(max_length=500,blank=True)
    notes = models.TextField(blank=True)
    payment_instructions = models.TextField(blank=True)
    reference = models.CharField(max_length=90,blank=True)
    discount = models.DecimalField(max_digits=14,decimal_places=2,default=Decimal('0'))
    subtotal = models.DecimalField(max_digits=14,decimal_places=2,default=Decimal('0'))
    tax_total = models.DecimalField(max_digits=14,decimal_places=2,default=Decimal('0'))
    total = models.DecimalField(max_digits=14,decimal_places=2,default=Decimal('0'))
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL,on_delete=models.PROTECT,related_name='created_billing_invoices')
    issued_by = models.ForeignKey(settings.AUTH_USER_MODEL,null=True,blank=True,on_delete=models.PROTECT,related_name='issued_billing_invoices')
    issued_at = models.DateTimeField(null=True,blank=True)
    voided_at = models.DateTimeField(null=True,blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    class Meta:
        ordering = ('-created_at','-id')
        constraints = [models.UniqueConstraint(fields=['organization','number'],name='m13_invoice_number_org')]
        indexes = [models.Index(fields=['organization','status']),models.Index(fields=['organization','due_date'])]

class InvoiceItem(models.Model):
    id = models.UUIDField(primary_key=True,default=uuid.uuid4,editable=False)
    invoice = models.ForeignKey(Invoice,related_name='items',on_delete=models.CASCADE)
    description = models.CharField(max_length=250)
    category = models.CharField(max_length=40,default='labor')
    unit = models.CharField(max_length=40,default='each')
    quantity = models.DecimalField(max_digits=12,decimal_places=2)
    unit_price = models.DecimalField(max_digits=14,decimal_places=2)
    discount_percent = models.DecimalField(max_digits=6,decimal_places=3,default=0)
    tax_percent = models.DecimalField(max_digits=6,decimal_places=3,default=0)
    line_total = models.DecimalField(max_digits=14,decimal_places=2)
    sort_order = models.PositiveSmallIntegerField(default=0)
    class Meta: ordering = ('sort_order','id')

class Payment(models.Model):
    """A posted payment may be reversed but never physically deleted."""
    id = models.UUIDField(primary_key=True,default=uuid.uuid4,editable=False)
    organization = models.ForeignKey('accounts.Organization',on_delete=models.PROTECT)
    invoice = models.ForeignKey(Invoice,related_name='payments',on_delete=models.PROTECT)
    amount = models.DecimalField(max_digits=14,decimal_places=2)
    payment_date = models.DateField()
    method = models.CharField(max_length=40,default='bank_transfer')
    reference = models.CharField(max_length=120,blank=True)
    notes = models.TextField(blank=True)
    idempotency_key = models.CharField(max_length=90,null=True,blank=True)
    reversed_at = models.DateTimeField(null=True,blank=True)
    reversal_reason = models.CharField(max_length=300,blank=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL,on_delete=models.PROTECT,related_name='recorded_billing_payments')
    reversed_by = models.ForeignKey(settings.AUTH_USER_MODEL,null=True,blank=True,on_delete=models.PROTECT,related_name='reversed_billing_payments')
    created_at = models.DateTimeField(auto_now_add=True)
    class Meta:
        ordering = ('-created_at','-id')
        constraints = [models.UniqueConstraint(fields=['organization','idempotency_key'],name='m13_payment_idempotency_org')]
        indexes = [models.Index(fields=['organization','payment_date'])]

class PaymentFile(models.Model):
    id = models.UUIDField(primary_key=True,default=uuid.uuid4,editable=False)
    payment = models.ForeignKey(Payment,on_delete=models.PROTECT,related_name='proofs')
    file = models.FileField(storage=PrivateLeadStorage(),upload_to='billing_payments/%Y/%m/')
    filename = models.CharField(max_length=190)
    content_type = models.CharField(max_length=95)
    uploaded_by = models.ForeignKey(settings.AUTH_USER_MODEL,on_delete=models.PROTECT)
    created_at = models.DateTimeField(auto_now_add=True)

class BillingEvent(models.Model):
    id = models.UUIDField(primary_key=True,default=uuid.uuid4,editable=False)
    invoice = models.ForeignKey(Invoice,on_delete=models.PROTECT,related_name='events')
    actor = models.ForeignKey(settings.AUTH_USER_MODEL,null=True,on_delete=models.SET_NULL)
    action = models.CharField(max_length=70)
    detail = models.CharField(max_length=300,blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    class Meta: ordering = ('-created_at',)
