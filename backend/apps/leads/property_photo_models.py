"""One designated property photo per lead, reusing a secure LeadAttachment."""
from django.db import models


class LeadPropertyPhoto(models.Model):
    # Rows only identify an existing private image attachment; the original
    # file remains in LeadAttachment storage and its authenticated gallery.
    lead = models.OneToOneField(
        "leads.Lead", primary_key=True, related_name="property_photo",
        on_delete=models.CASCADE,
    )
    attachment = models.OneToOneField(
        "leads.LeadAttachment", related_name="designated_property_photo",
        on_delete=models.CASCADE,
    )

    def __str__(self):
        return f"Property photo for {self.lead_id}"
