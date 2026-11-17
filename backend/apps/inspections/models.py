import uuid
from django.conf import settings
from django.db import models
from apps.leads.attachments_models import PrivateLeadStorage

class Inspection(models.Model):
    STATUS = [(x,x.replace('_',' ').title()) for x in ('draft','scheduled','in_progress','completed','cancelled')]
    CONDITION = [(x,x.replace('_',' ').title()) for x in ('excellent','good','fair','poor','needs_repair')]
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    organization = models.ForeignKey('accounts.Organization', on_delete=models.PROTECT)
    customer = models.ForeignKey('customers.Customer', on_delete=models.PROTECT, related_name='roof_inspections')
    property = models.ForeignKey('customers.CustomerProperty', on_delete=models.PROTECT, related_name='roof_inspections')
    lead = models.ForeignKey('leads.Lead', null=True, blank=True, on_delete=models.PROTECT)
    appointment = models.ForeignKey('appointments.Appointment', null=True, blank=True, on_delete=models.SET_NULL)
    inspector = models.ForeignKey('accounts.Membership', null=True, blank=True, on_delete=models.SET_NULL, related_name='assigned_inspections')
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    title = models.CharField(max_length=180, default='Roof Inspection')
    inspection_type = models.CharField(max_length=80, default='routine')
    status = models.CharField(max_length=20, choices=STATUS, default='draft')
    condition = models.CharField(max_length=20, choices=CONDITION, blank=True, default='')
    scheduled_at = models.DateTimeField(null=True, blank=True)
    started_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    weather = models.CharField(max_length=80, blank=True, default='')
    temperature_f = models.DecimalField(max_digits=5, decimal_places=1, null=True, blank=True)
    roof_material = models.CharField(max_length=120, blank=True, default='')
    roof_brand = models.CharField(max_length=120, blank=True, default='')
    roof_color = models.CharField(max_length=80, blank=True, default='')
    roof_age_years = models.PositiveSmallIntegerField(null=True, blank=True)
    roof_area_sqft = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    roof_perimeter_ft = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    ridge_length_ft = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    eave_length_ft = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    roof_facets = models.PositiveSmallIntegerField(null=True, blank=True)
    pitch = models.CharField(max_length=40, blank=True, default='')
    checklist = models.JSONField(default=dict, blank=True)
    findings = models.JSONField(default=list, blank=True)
    recommendations = models.TextField(blank=True, default='')
    summary = models.TextField(blank=True, default='')
    notes = models.TextField(blank=True, default='')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    class Meta:
        ordering = ['-created_at']
        indexes = [models.Index(fields=['organization','status']), models.Index(fields=['organization','scheduled_at'])]

class InspectionPhoto(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    inspection = models.ForeignKey(Inspection, on_delete=models.CASCADE, related_name='photos')
    file = models.ImageField(storage=PrivateLeadStorage(), upload_to='inspection_photos/%Y/%m/')
    caption = models.CharField(max_length=120, blank=True, default='')
    created_at = models.DateTimeField(auto_now_add=True)

class InspectionEvent(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    inspection = models.ForeignKey(Inspection, on_delete=models.CASCADE, related_name='events')
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    action = models.CharField(max_length=80)
    created_at = models.DateTimeField(auto_now_add=True)
    class Meta:
        ordering = ['-created_at']
