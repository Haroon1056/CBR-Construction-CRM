"""Organization-owned Leads data. Never expose this table outside authorized membership."""
import uuid
from django.conf import settings
from django.db import models
from django.utils import timezone
# Module 2B: register LeadAttachment for Django migrations
from .attachments_models import LeadAttachment  # noqa: E402,F401


class Lead(models.Model):
    class Source(models.TextChoices):
        GOOGLE_ADS = "google_ads", "Google Ads"
        WEBSITE = "website", "Website"
        REFERRAL = "referral", "Referral"
        FACEBOOK = "facebook", "Facebook"
        PHONE = "phone", "Phone Call"
        WALK_IN = "walk_in", "Walk-in"
        OTHER = "other", "Other"

    class Status(models.TextChoices):
        NEW = "new", "New Lead"
        CONTACTED = "contacted", "Contacted"
        INSPECTION_SCHEDULED = "inspection_scheduled", "Inspection Scheduled"
        INSPECTION_COMPLETED = "inspection_completed", "Inspection Completed"
        ESTIMATE_SENT = "estimate_sent", "Estimate Sent"
        NEGOTIATION = "negotiation", "Negotiation"
        WON = "won", "Won"
        LOST = "lost", "Lost"

    class Priority(models.TextChoices):
        LOW = "low", "Low"
        MEDIUM = "medium", "Medium"
        HIGH = "high", "High"

    class CustomerType(models.TextChoices):
        RESIDENTIAL = "residential", "Residential"
        COMMERCIAL = "commercial", "Commercial"

    class Service(models.TextChoices):
        REPLACEMENT = "roof_replacement", "Roof Replacement"
        REPAIR = "roof_repair", "Roof Repair"
        LEAK = "leak_repair", "Leak Repair"
        INSPECTION = "roof_inspection", "Roof Inspection"
        GUTTER = "gutter_installation", "Gutter Installation"
        STORM = "storm_damage", "Storm Damage"
        OTHER = "other", "Other"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    organization = models.ForeignKey("accounts.Organization", on_delete=models.PROTECT, related_name="leads")
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="created_leads")
    assigned_to = models.ForeignKey("accounts.Membership", null=True, blank=True, on_delete=models.SET_NULL, related_name="assigned_leads")

    first_name = models.CharField(max_length=100)
    last_name = models.CharField(max_length=100)
    phone = models.CharField(max_length=40)
    phone_digits = models.CharField(max_length=24, blank=True, default="", editable=False)
    email = models.EmailField(blank=True, default="")
    preferred_contact_methods = models.JSONField(default=list, blank=True)
    customer_type = models.CharField(max_length=16, choices=CustomerType.choices, default=CustomerType.RESIDENTIAL)

    property_street = models.CharField(max_length=255)
    property_unit = models.CharField(max_length=80, blank=True, default="")
    property_city = models.CharField(max_length=100)
    property_state = models.CharField(max_length=100)
    property_postal_code = models.CharField(max_length=24)
    property_country = models.CharField(max_length=100, default="United States")

    source = models.CharField(max_length=30, choices=Source.choices)
    source_detail = models.CharField(max_length=120, blank=True, default="")
    status = models.CharField(max_length=32, choices=Status.choices, default=Status.NEW)
    priority = models.CharField(max_length=12, choices=Priority.choices, default=Priority.MEDIUM)
    service_needed = models.CharField(max_length=40, choices=Service.choices)
    roof_type = models.CharField(max_length=100, blank=True, default="")
    urgency = models.CharField(max_length=70, blank=True, default="")
    budget_min = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    budget_max = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    description = models.TextField(blank=True, default="")
    expected_close_date = models.DateField(null=True, blank=True)
    team_name = models.CharField(max_length=120, blank=True, default="")
    tags = models.JSONField(default=list, blank=True)
    insurance_related = models.BooleanField(default=False)
    storm_damage = models.BooleanField(default=False)
    archived_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        indexes = [
            models.Index(fields=["organization", "created_at"], name="ld_org_created_idx"),
            models.Index(fields=["organization", "status"], name="ld_org_status_idx"),
            models.Index(fields=["organization", "assigned_to"], name="ld_org_assigned_idx"),
            models.Index(fields=["organization", "email"], name="ld_org_email_idx"),
            models.Index(fields=["organization", "phone_digits"], name="ld_org_phone_idx"),
        ]

    def __str__(self):
        return f"{self.first_name} {self.last_name} — {self.organization_id}"


class LeadNote(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    lead = models.ForeignKey(Lead, on_delete=models.CASCADE, related_name="notes")
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    body = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)
    class Meta:
        ordering = ["-created_at", "-id"]


class LeadTask(models.Model):
    class Status(models.TextChoices):
        OPEN = "open", "Open"
        DONE = "done", "Done"
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    lead = models.ForeignKey(Lead, on_delete=models.CASCADE, related_name="tasks")
    title = models.CharField(max_length=255)
    due_at = models.DateTimeField(null=True, blank=True)
    assigned_to = models.ForeignKey("accounts.Membership", on_delete=models.SET_NULL, null=True, blank=True)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.OPEN)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    class Meta:
        ordering = ["status", "due_at", "-created_at"]


class LeadActivity(models.Model):
    class Type(models.TextChoices):
        CREATED = "created", "Lead Created"
        UPDATED = "updated", "Lead Updated"
        STATUS = "status_changed", "Status Changed"
        ASSIGNMENT = "assigned", "Assignment Changed"
        NOTE = "note", "Note Added"
        TASK = "task", "Task Updated"
        ARCHIVED = "archived", "Lead Archived"
        RESTORED = "restored", "Lead Restored"
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    lead = models.ForeignKey(Lead, on_delete=models.CASCADE, related_name="activities")
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    event_type = models.CharField(max_length=25, choices=Type.choices)
    summary = models.CharField(max_length=250)
    changes = models.JSONField(default=dict)
    created_at = models.DateTimeField(auto_now_add=True)
    class Meta:
        ordering = ["-created_at", "-id"]
        indexes = [models.Index(fields=["lead", "created_at"], name="ld_activity_time_idx")]

# One secure featured photo per lead (Module 3A)
from .property_photo_models import LeadPropertyPhoto  # noqa: E402,F401
