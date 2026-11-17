"""Roof specifications attached to one canonical CustomerProperty."""
from django.db import models
from apps.customers.models import private_customer_storage

class RoofAsset(models.Model):
    property = models.OneToOneField('customers.CustomerProperty', primary_key=True, on_delete=models.CASCADE, related_name='roof_asset')
    roof_brand = models.CharField(max_length=120, blank=True, default='')
    roof_material = models.CharField(max_length=120, blank=True, default='')
    installation_year = models.PositiveSmallIntegerField(null=True, blank=True)
    condition = models.CharField(max_length=20, blank=True, default='', choices=[('good','Good'),('fair','Fair'),('poor','Poor'),('unknown','Unknown')])
    warranty_expiry_year = models.PositiveSmallIntegerField(null=True, blank=True)
    roof_color = models.CharField(max_length=80, blank=True, default='')
    ventilation = models.CharField(max_length=120, blank=True, default='')
    gutters = models.CharField(max_length=120, blank=True, default='')
    skylights = models.PositiveSmallIntegerField(null=True, blank=True)
    stories = models.PositiveSmallIntegerField(null=True, blank=True)
    pitch_description = models.CharField(max_length=80, blank=True, default='')
    notes = models.TextField(blank=True, default='')
    updated_at = models.DateTimeField(auto_now=True)

class RoofMeasurement(models.Model):
    property = models.OneToOneField('customers.CustomerProperty', primary_key=True, on_delete=models.CASCADE, related_name='roof_measurement')
    roof_area_sqft = models.DecimalField(max_digits=11, decimal_places=2, null=True, blank=True)
    perimeter_ft = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    ridge_length_ft = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    eave_length_ft = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    pitch_rise = models.PositiveSmallIntegerField(null=True, blank=True)
    facets = models.PositiveSmallIntegerField(null=True, blank=True)
    source = models.CharField(max_length=20, choices=[('manual','Manual Survey'), ('contractor','Contractor Survey'), ('imported','Imported Report')], default='manual')
    measured_on = models.DateField(null=True, blank=True)
    notes = models.TextField(blank=True, default='')
    updated_by = models.ForeignKey('accounts.User', on_delete=models.PROTECT)
    updated_at = models.DateTimeField(auto_now=True)

class RoofTrace(models.Model):
    """Private, reviewable planar tracing tied to the canonical customer property."""
    property = models.OneToOneField('customers.CustomerProperty', primary_key=True, on_delete=models.CASCADE, related_name='roof_trace')
    image = models.ImageField(upload_to='roof_traces/%Y/%m/', storage=private_customer_storage, blank=True)
    points = models.JSONField(default=list, blank=True)
    scale_points = models.JSONField(default=list, blank=True)
    known_distance_ft = models.DecimalField(max_digits=9, decimal_places=2, null=True, blank=True)
    overhead_confirmed = models.BooleanField(default=False)
    method = models.CharField(max_length=15, choices=[('manual','Manual'),('experimental','Experimental suggestion')], default='manual')
    review_state = models.CharField(max_length=12, choices=[('draft','Draft'),('reviewed','Reviewed')], default='draft')
    updated_by = models.ForeignKey('accounts.User', on_delete=models.PROTECT)
    updated_at = models.DateTimeField(auto_now=True)
