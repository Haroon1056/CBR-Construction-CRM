"""Private tenant-scoped files associated with lead records."""
import os
import uuid
from pathlib import Path

from django.conf import settings
from django.core.files.storage import FileSystemStorage
from django.db import models
from django.utils.deconstruct import deconstructible
from django.utils.functional import cached_property

# IMPORTANT: private files live outside MEDIA_ROOT / STATIC_ROOT, and their
# storage migration does not encode machine-specific absolute Windows paths.
@deconstructible
class PrivateLeadStorage(FileSystemStorage):
    def __init__(self):
        super().__init__(location=None, base_url=None)

    @cached_property
    def location(self):
        root = getattr(settings, "LEAD_PRIVATE_UPLOAD_ROOT", Path(settings.BASE_DIR) / "private_lead_uploads")
        return os.path.abspath(os.fspath(root))

    def url(self, name):
        raise ValueError("Private lead files have no public URL. Use the authorized download endpoint.")


private_lead_storage = PrivateLeadStorage()


def lead_attachment_path(instance, filename):
    # Server-generated name only; original client filename is kept as DB metadata.
    extension = Path(filename).suffix.lower()
    return f"{instance.lead.organization_id}/{instance.lead_id}/{uuid.uuid4().hex}{extension}"


class LeadAttachment(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    lead = models.ForeignKey("leads.Lead", related_name="attachments", on_delete=models.CASCADE)
    file = models.FileField(storage=private_lead_storage, upload_to=lead_attachment_path)
    original_name = models.CharField(max_length=180)
    content_type = models.CharField(max_length=80)
    size = models.PositiveIntegerField()
    uploaded_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        indexes = [models.Index(fields=["lead", "created_at"], name="ld_attach_time_idx")]
