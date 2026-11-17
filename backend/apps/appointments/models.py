"""Organization-scoped scheduling, linked to authoritative CRM contact/property rows."""
import uuid
from django.conf import settings
from django.db import models
from django.db.models import Q

class Appointment(models.Model):
    class Kind(models.TextChoices):
        INSPECTION = 'roof_inspection', 'Roof Inspection'
        ESTIMATE = 'estimate_meeting', 'Estimate Meeting'
        MEETING = 'client_meeting', 'Client Meeting'
        INSTALLATION = 'installation', 'Installation'
        FOLLOWUP = 'follow_up', 'Follow Up'
        OTHER = 'other', 'Other'
    class Status(models.TextChoices):
        SCHEDULED = 'scheduled', 'Scheduled'
        CONFIRMED = 'confirmed', 'Confirmed'
        COMPLETED = 'completed', 'Completed'
        CANCELLED = 'cancelled', 'Cancelled'
        NO_SHOW = 'no_show', 'No Show'
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    organization = models.ForeignKey('accounts.Organization', on_delete=models.PROTECT, related_name='appointments')
    lead = models.ForeignKey('leads.Lead', null=True, blank=True, on_delete=models.PROTECT, related_name='appointments')
    customer = models.ForeignKey('customers.Customer', null=True, blank=True, on_delete=models.PROTECT, related_name='appointments')
    property = models.ForeignKey('customers.CustomerProperty', null=True, blank=True, on_delete=models.PROTECT, related_name='appointments')
    kind = models.CharField(max_length=30, choices=Kind.choices, default=Kind.INSPECTION)
    title = models.CharField(max_length=160, blank=True, default='')
    starts_at = models.DateTimeField()
    ends_at = models.DateTimeField()
    timezone = models.CharField(max_length=64, default='UTC')
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.SCHEDULED)
    assignees = models.ManyToManyField('accounts.Membership', related_name='appointments', blank=True)
    location_note = models.CharField(max_length=255, blank=True, default='')
    notes = models.TextField(max_length=3000, blank=True, default='')
    tags = models.JSONField(default=list, blank=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='created_appointments')
    updated_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='updated_appointments')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    class Meta:
        ordering = ['starts_at', 'id']
        indexes = [models.Index(fields=['organization','starts_at'],name='apt_org_start_idx'), models.Index(fields=['organization','status'],name='apt_org_status_idx')]
        constraints = [models.CheckConstraint(condition=Q(ends_at__gt=models.F('starts_at')),name='apt_end_after_start')]

class AppointmentEvent(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    appointment = models.ForeignKey(Appointment, on_delete=models.CASCADE, related_name='events')
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    action = models.CharField(max_length=48)
    detail = models.CharField(max_length=300, blank=True, default='')
    at = models.DateTimeField(auto_now_add=True)
    class Meta:
        ordering = ['-at', '-id']
