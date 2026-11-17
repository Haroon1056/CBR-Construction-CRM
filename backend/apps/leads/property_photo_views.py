"""Company-scoped private property photo selection and small thumbnail output."""
import io
from uuid import UUID

from django.db import transaction
from django.http import HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET, require_http_methods
from PIL import Image, ImageOps, UnidentifiedImageError

from .attachments_models import LeadAttachment
from .property_photo_models import LeadPropertyPhoto
from .models import LeadActivity
from .views import (
    LeadError, body_as_json, handle_api, log, lookup_lead, membership_for_leads,
)

IMAGES = {"image/jpeg", "image/png", "image/webp"}


def _photo(lead):
    return (LeadPropertyPhoto.objects.select_related("attachment")
            .filter(lead_id=lead.pk).first())


@require_http_methods(["GET", "PUT", "DELETE"])
@never_cache
@handle_api
def lead_property_photo(request, lead_id):
    write = request.method != "GET"
    membership = membership_for_leads(request, write=write)
    lead = lookup_lead(membership, lead_id, include_archived=not write)
    if request.method == "GET":
        selection = _photo(lead)
        a = selection.attachment if selection else None
        return JsonResponse({"attachment_id": str(a.pk) if a else None,
                             "name": a.original_name if a else None})
    if lead.archived_at:
        raise LeadError("Archived leads are read-only. Restore the lead first.", 409)
    if request.method == "DELETE":
        with transaction.atomic():
            deleted, _ = LeadPropertyPhoto.objects.filter(lead_id=lead.pk).delete()
            if deleted:
                log(lead, request.user, LeadActivity.Type.UPDATED,
                    "Property photo unselected", {"fields": ["property_photo"]})
        return JsonResponse({"attachment_id": None, "name": None})

    payload = body_as_json(request)
    if set(payload) != {"attachment_id"} or not isinstance(payload["attachment_id"], str):
        raise LeadError("Provide the attachment_id of an uploaded property image.")
    try:
        attachment_id = UUID(payload["attachment_id"])
    except ValueError:
        raise LeadError("Invalid attachment ID.")
    attachment = get_object_or_404(LeadAttachment, lead_id=lead.pk, pk=attachment_id)
    if attachment.content_type not in IMAGES:
        raise LeadError("A property photo must be a JPG, PNG or WebP image.")
    with transaction.atomic():
        # Re-check the lead under lock to prevent selection after archiving.
        from .models import Lead
        locked = Lead.objects.select_for_update().get(pk=lead.pk)
        if locked.archived_at:
            raise LeadError("Archived leads are read-only.", 409)
        current, _ = LeadPropertyPhoto.objects.update_or_create(
            lead=locked, defaults={"attachment": attachment},
        )
        log(lead, request.user, LeadActivity.Type.UPDATED,
            "Property photo selected", {"fields": ["property_photo"]})
    return JsonResponse({"attachment_id": str(current.attachment_id),
                         "name": attachment.original_name})


@require_GET
@never_cache
@handle_api
def lead_property_thumbnail(request, lead_id):
    membership = membership_for_leads(request)
    lead = lookup_lead(membership, lead_id, include_archived=True)
    selection = get_object_or_404(
        LeadPropertyPhoto.objects.select_related("attachment"), lead_id=lead.pk,
    )
    attachment = selection.attachment
    if attachment.lead_id != lead.pk or attachment.content_type not in IMAGES:
        # Protect against inconsistent/manual DB edits.
        return JsonResponse({"detail": "Property image unavailable."}, status=404)
    try:
        with attachment.file.open("rb") as source:
            with Image.open(source) as img:
                if img.format not in {"JPEG", "PNG", "WEBP"}:
                    return JsonResponse({"detail": "Image format unsupported."}, status=404)
                # Bound decoded pixels before EXIF rotation or thumbnail work.
                if img.width * img.height > 40_000_000:
                    return JsonResponse({"detail": "Image is too large to preview."}, status=404)
                img = ImageOps.exif_transpose(img)
                img.thumbnail((360, 240), Image.Resampling.LANCZOS)
                if img.mode != "RGB":
                    img = img.convert("RGB")
                dest = io.BytesIO()
                img.save(dest, format="JPEG", quality=77, optimize=True)
    except (OSError, ValueError, UnidentifiedImageError, Image.DecompressionBombError):
        return JsonResponse({"detail": "Property image unavailable."}, status=404)
    response = HttpResponse(dest.getvalue(), content_type="image/jpeg")
    response["Cache-Control"] = "private, no-store"
    response["X-Content-Type-Options"] = "nosniff"
    response["Content-Security-Policy"] = "sandbox"
    return response
