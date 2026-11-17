import uuid
from decimal import Decimal
from django.conf import settings
from django.db import models

class Estimate(models.Model):
    STATUSES = [(x, x.title()) for x in ('draft', 'sent', 'approved', 'declined', 'expired')]
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    organization = models.ForeignKey('accounts.Organization', on_delete=models.PROTECT, related_name='estimates')
    customer = models.ForeignKey('customers.Customer', on_delete=models.PROTECT, related_name='estimates')
    property = models.ForeignKey('customers.CustomerProperty', on_delete=models.PROTECT, related_name='estimates')
    inspection = models.ForeignKey('inspections.Inspection', null=True, blank=True, on_delete=models.SET_NULL, related_name='estimates')
    assigned_to = models.ForeignKey('accounts.Membership', null=True, blank=True, on_delete=models.SET_NULL, related_name='assigned_estimates')
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='created_estimates')
    title = models.CharField(max_length=180, default='Roofing Estimate')
    status = models.CharField(max_length=20, choices=STATUSES, default='draft')
    estimate_date = models.DateField()
    expiry_date = models.DateField()
    roof_area_sqft = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    roof_pitch = models.CharField(max_length=40, blank=True, default='')
    roof_facets = models.PositiveSmallIntegerField(null=True, blank=True)
    eave_length_ft = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    ridge_length_ft = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    eave_length_ft = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    labor_cost = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal('0.00'))
    equipment_cost = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal('0.00'))
    permit_fees = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal('0.00'))
    subcontractor_cost = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal('0.00'))
    discount_percent = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal('0.00'))
    tax_percent = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal('0.00'))
    material_total = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal('0.00'))
    subtotal = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal('0.00'))
    discount_amount = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal('0.00'))
    tax_amount = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal('0.00'))
    total = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal('0.00'))
    project_summary = models.TextField(blank=True, default='')
    payment_terms = models.TextField(blank=True, default='')
    notes = models.TextField(blank=True, default='')
    sent_at = models.DateTimeField(null=True, blank=True)  # Recorded status only, not proof of delivery
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    class Meta:
        ordering = ('-created_at', '-id')
        indexes = [models.Index(fields=['organization', 'status']), models.Index(fields=['organization', 'estimate_date'])]

class EstimateLineItem(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    estimate = models.ForeignKey(Estimate, related_name='items', on_delete=models.CASCADE)
    category = models.CharField(max_length=40, default='materials')
    description = models.CharField(max_length=250)
    brand = models.CharField(max_length=100, blank=True, default='')
    unit = models.CharField(max_length=40, default='each')
    quantity = models.DecimalField(max_digits=12, decimal_places=2)
    unit_price = models.DecimalField(max_digits=12, decimal_places=2)
    line_total = models.DecimalField(max_digits=14, decimal_places=2)
    sort_order = models.PositiveSmallIntegerField(default=0)
    class Meta:
        ordering = ('sort_order', 'id')

class EstimateEvent(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    estimate = models.ForeignKey(Estimate, related_name='events', on_delete=models.CASCADE)
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    action = models.CharField(max_length=60)
    created_at = models.DateTimeField(auto_now_add=True)
    class Meta:
        ordering = ('-created_at',)
