"""Multi-tenant contract snapshots; immutable signed agreements."""
import uuid
from decimal import Decimal
from django.conf import settings
from django.db import models
from apps.leads.attachments_models import PrivateLeadStorage

private_contract_storage = PrivateLeadStorage()

class Contract(models.Model):
    STATUSES = [(x, x.title()) for x in ('draft', 'sent', 'signed', 'void')]
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    organization = models.ForeignKey('accounts.Organization', on_delete=models.PROTECT, related_name='contracts')
    estimate = models.OneToOneField('estimates.Estimate', null=True, blank=True, on_delete=models.PROTECT, related_name='contract')
    customer = models.ForeignKey('customers.Customer', on_delete=models.PROTECT, related_name='contracts')
    property = models.ForeignKey('customers.CustomerProperty', on_delete=models.PROTECT, related_name='contracts')
    assigned_to = models.ForeignKey('accounts.Membership', null=True, blank=True, on_delete=models.SET_NULL, related_name='assigned_contracts')
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='created_contracts')
    title = models.CharField(max_length=180, default='Residential Roofing Contract')
    template = models.CharField(max_length=50, default='residential_roofing')
    status = models.CharField(max_length=16, choices=STATUSES, default='draft')
    contract_date = models.DateField()
    valid_until = models.DateField()
    start_date = models.DateField(null=True, blank=True)
    end_date = models.DateField(null=True, blank=True)
    scope_of_work = models.TextField(blank=True)
    payment_terms = models.TextField(blank=True)
    terms_and_conditions = models.TextField(blank=True)
    warranty_terms = models.TextField(blank=True)
    notes = models.TextField(blank=True)
    # Financial snapshot from the approved estimate (or direct manual line items).
    material_total = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal('0.00'))
    labor_cost = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal('0.00'))
    equipment_cost = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal('0.00'))
    permit_fees = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal('0.00'))
    subcontractor_cost = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal('0.00'))
    subtotal = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal('0.00'))
    discount_amount = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal('0.00'))
    tax_amount = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal('0.00'))
    discount_percent = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal('0.00'))
    tax_percent = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal('0.00'))
    amount = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal('0.00'))
    deposit_percent = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal('50.00'))
    deposit_amount = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal('0.00'))
    payment_method = models.CharField(max_length=80, default='Bank transfer or check')
    customer_name_snapshot = models.CharField(max_length=220, blank=True)
    customer_email_snapshot = models.EmailField(blank=True)
    property_address_snapshot = models.CharField(max_length=500, blank=True)
    customer_signer_name = models.CharField(max_length=220, blank=True)
    customer_signed_at = models.DateTimeField(null=True, blank=True)
    contractor_signer_name = models.CharField(max_length=220, blank=True)
    contractor_signed_at = models.DateTimeField(null=True, blank=True)
    signing_token_hash = models.CharField(max_length=64, blank=True, db_index=True)
    signing_token_expires_at = models.DateTimeField(null=True, blank=True)
    sent_at = models.DateTimeField(null=True, blank=True)
    voided_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    class Meta:
        ordering = ('-created_at', '-id')
        indexes = [models.Index(fields=['organization', 'status']), models.Index(fields=['organization', 'contract_date'])]

class ContractItem(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    contract = models.ForeignKey(Contract, on_delete=models.CASCADE, related_name='items')
    description = models.CharField(max_length=250)
    category = models.CharField(max_length=40, default='materials')
    brand = models.CharField(max_length=100, blank=True)
    unit = models.CharField(max_length=40, default='each')
    quantity = models.DecimalField(max_digits=12, decimal_places=2)
    unit_price = models.DecimalField(max_digits=12, decimal_places=2)
    line_total = models.DecimalField(max_digits=14, decimal_places=2)
    sort_order = models.PositiveSmallIntegerField(default=0)
    class Meta:
        ordering = ('sort_order', 'id')

class ContractEvent(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    contract = models.ForeignKey(Contract, on_delete=models.CASCADE, related_name='events')
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL)
    action = models.CharField(max_length=60)
    detail = models.CharField(max_length=240, blank=True)
    source_ip = models.GenericIPAddressField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    class Meta:
        ordering = ('-created_at',)

class ContractAttachment(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    contract = models.ForeignKey(Contract, on_delete=models.CASCADE, related_name='attachments')
    file = models.FileField(storage=private_contract_storage, upload_to='contracts/%Y/%m/')
    filename = models.CharField(max_length=180)
    uploaded_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    created_at = models.DateTimeField(auto_now_add=True)
    class Meta:
        ordering = ('-created_at',)
