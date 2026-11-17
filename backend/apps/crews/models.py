"""Module 11: crews, dated assignments, member availability and actual time."""
import uuid
from decimal import Decimal
from django.conf import settings
from django.db import models


class Crew(models.Model):
    TYPES = [('installation','Installation'),('repairs','Repairs'),('inspection','Inspection'),('gutters','Gutters'),('emergency','Emergency'),('other','Other')]
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    organization = models.ForeignKey('accounts.Organization', on_delete=models.PROTECT, related_name='roofing_crews')
    name = models.CharField(max_length=100)
    crew_type = models.CharField(max_length=20, choices=TYPES, default='installation')
    description = models.TextField(blank=True)
    home_base = models.CharField(max_length=140, blank=True)
    vehicle = models.CharField(max_length=100, blank=True)
    skills = models.JSONField(default=list, blank=True)
    work_start = models.TimeField(default='08:00')
    work_end = models.TimeField(default='16:00')
    overtime_rate = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal('0'))
    travel_buffer_minutes = models.PositiveSmallIntegerField(default=30)
    notes = models.TextField(blank=True)
    active = models.BooleanField(default=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ('name',)
        constraints = [models.UniqueConstraint(fields=['organization','name'],name='crew_unique_name_per_org')]


class CrewMember(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    crew = models.ForeignKey(Crew, on_delete=models.CASCADE, related_name='members')
    membership = models.ForeignKey('accounts.Membership', on_delete=models.PROTECT, related_name='crew_team_links')
    role = models.CharField(max_length=60, default='Member')
    hourly_rate = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal('0'))
    joined_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=['crew','membership'],name='crew_member_unique')]


class CrewAssignment(models.Model):
    STATUSES = [('scheduled','Scheduled'),('in_progress','In Progress'),('completed','Completed'),('cancelled','Cancelled')]
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    crew = models.ForeignKey(Crew, on_delete=models.PROTECT, related_name='assignments')
    project = models.ForeignKey('projects.Project', on_delete=models.PROTECT, related_name='crew_assignments')
    start_at = models.DateTimeField()
    end_at = models.DateTimeField()
    status = models.CharField(max_length=20, choices=STATUSES, default='scheduled')
    notes = models.CharField(max_length=500, blank=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ('start_at',)
        indexes = [models.Index(fields=['crew','start_at']), models.Index(fields=['project','status'])]


class CrewAvailability(models.Model):
    TYPES = [('available','Available'),('unavailable','Unavailable'),('leave','On Leave')]
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    membership = models.ForeignKey('accounts.Membership', on_delete=models.PROTECT, related_name='crew_availability')
    start_at = models.DateTimeField()
    end_at = models.DateTimeField()
    status = models.CharField(max_length=15, choices=TYPES)
    reason = models.CharField(max_length=220, blank=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ('start_at',)


class CrewTimeEntry(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    membership = models.ForeignKey('accounts.Membership', on_delete=models.PROTECT, related_name='crew_time_entries')
    project = models.ForeignKey('projects.Project', on_delete=models.PROTECT, related_name='crew_time_entries')
    crew = models.ForeignKey(Crew, on_delete=models.PROTECT, related_name='time_entries')
    start_at = models.DateTimeField()
    end_at = models.DateTimeField()
    break_minutes = models.PositiveSmallIntegerField(default=0)
    hourly_rate_snapshot = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal('0'))
    notes = models.CharField(max_length=300, blank=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ('-start_at',)


class CrewEvent(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    organization = models.ForeignKey('accounts.Organization', on_delete=models.CASCADE)
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL)
    action = models.CharField(max_length=70)
    detail = models.CharField(max_length=250, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ('-created_at',)
