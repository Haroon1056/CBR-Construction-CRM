"""Customer and property identities linked to existing Lead rows without duplicating them."""
import uuid
from django.conf import settings
from django.db import models
from django.db.models import Q
from apps.leads.attachments_models import PrivateLeadStorage

private_customer_storage = PrivateLeadStorage()

class Customer(models.Model):
    class Status(models.TextChoices):
        ACTIVE = "active", "Active"
        INACTIVE = "inactive", "Inactive"
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    organization = models.ForeignKey("accounts.Organization", on_delete=models.PROTECT, related_name="customers")
    lead = models.OneToOneField("leads.Lead", null=True, blank=True, on_delete=models.PROTECT, related_name="customer_record")
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    assigned_to = models.ForeignKey("accounts.Membership", null=True, blank=True, on_delete=models.SET_NULL)
    # Standalone contact values. Linked customer reads live contact values from Lead.
    first_name = models.CharField(max_length=100)
    last_name = models.CharField(max_length=100)
    phone = models.CharField(max_length=40)
    email = models.EmailField(blank=True, default="")
    email_key = models.CharField(max_length=254, blank=True, default="")
    phone_digits = models.CharField(max_length=24, blank=True, default="")
    customer_type = models.CharField(max_length=16, choices=[("residential","Residential"),("commercial","Commercial")], default="residential")
    preferred_contact_methods = models.JSONField(default=list, blank=True)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.ACTIVE)
    tags = models.JSONField(default=list, blank=True)
    source = models.CharField(max_length=80, blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    class Meta:
        ordering = ["-created_at", "-id"]
        constraints = [
          models.UniqueConstraint(fields=["organization", "email_key"], condition=~Q(email_key=""), name="cust_unique_org_email"),
          models.UniqueConstraint(fields=["organization", "phone_digits"], condition=~Q(phone_digits=""), name="cust_unique_org_phone"),
        ]
        indexes = [models.Index(fields=["organization", "status"], name="cust_org_status_idx")]

class CustomerProperty(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    customer = models.ForeignKey(Customer, on_delete=models.CASCADE, related_name="properties")
    source_lead = models.OneToOneField("leads.Lead", null=True, blank=True, on_delete=models.PROTECT, related_name="customer_property")
    street = models.CharField(max_length=255, blank=True, default="")
    unit = models.CharField(max_length=80, blank=True, default="")
    city = models.CharField(max_length=100, blank=True, default="")
    state = models.CharField(max_length=100, blank=True, default="")
    postal_code = models.CharField(max_length=24, blank=True, default="")
    country = models.CharField(max_length=100, default="United States")
    roof_type = models.CharField(max_length=100, blank=True, default="")
    is_primary = models.BooleanField(default=False)
    photo = models.ImageField(upload_to="customer_properties/%Y/%m/", storage=private_customer_storage, blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)

class CustomerNote(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    customer = models.ForeignKey(Customer, on_delete=models.CASCADE, related_name="notes")
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    body = models.TextField(max_length=3000)
    created_at = models.DateTimeField(auto_now_add=True)
    class Meta:
        ordering = ["-created_at"]

class CustomerEvent(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    customer = models.ForeignKey(Customer, on_delete=models.CASCADE, related_name="events")
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    summary = models.CharField(max_length=250)
    created_at = models.DateTimeField(auto_now_add=True)
    class Meta:
        ordering = ["-created_at"]


class CustomerPropertyPhoto(models.Model):
    """Additional private photos for one existing property; legacy cover photo remains intact."""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    property = models.ForeignKey(CustomerProperty, related_name="gallery_photos", on_delete=models.CASCADE)
    image = models.ImageField(upload_to="customer_property_gallery/%Y/%m/", storage=private_customer_storage)
    uploaded_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-id"]
