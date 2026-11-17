"""Pipeline metadata attached to the SAME Leads rows (no duplicate opportunities)."""
from decimal import Decimal
from django.db import models
from django.core.validators import MinValueValidator
from django.utils import timezone


class Opportunity(models.Model):
    lead = models.OneToOneField('leads.Lead', on_delete=models.CASCADE, primary_key=True,
                                related_name='pipeline_opportunity')
    estimated_value = models.DecimalField(max_digits=12, decimal_places=2, null=True,
                                         blank=True, validators=[MinValueValidator(Decimal("0"))])
    lost_reason = models.CharField(max_length=250, blank=True, default='')
    closed_at = models.DateTimeField(null=True, blank=True)
    stage_changed_at = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'Pipeline opportunity metadata'
