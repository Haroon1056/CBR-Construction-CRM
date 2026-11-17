"""Module 4B: atomic customer onboarding and authenticated private property photos."""
from io import BytesIO
import uuid
from PIL import Image, ImageOps, UnidentifiedImageError
from django.core.files.base import ContentFile
from django.db import IntegrityError, transaction
from django.db.models import Q
from django.http import HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods, require_POST
from accounts.models import Membership
from apps.leads.views import handle_api, body_as_json, membership_for_leads
from .models import Customer, CustomerProperty, CustomerNote, CustomerPropertyPhoto, private_customer_storage
from .views import (clean_contact, event, fail, lookup, property_data,
                    require_manager, snapshot)

MAX_PHOTO_BYTES = 5 * 1024 * 1024
ALLOWED_CONTENT_TYPES = {"image/jpeg", "image/png", "image/webp"}


def validate_property(data):
    if not isinstance(data, dict):
        fail("Property must be an object.")
    allowed = {"street", "unit", "city", "state", "postal_code", "country", "roof_type", "is_primary"}
    if set(data) - allowed:
        fail("Unknown property fields.")
    clean = {}
    for field in ("street", "city", "state", "postal_code"):
        value = data.get(field)
        if not isinstance(value, str) or not value.strip() or len(value.strip()) > (255 if field == "street" else 100):
            fail(f"Provide a valid {field}.")
        clean[field] = value.strip()
    for field, limit, default in (("unit", 80, ""), ("country", 100, "United States"), ("roof_type", 100, "")):
        value = data.get(field, default)
        if not isinstance(value, str) or len(value.strip()) > limit:
            fail(f"Invalid {field}.")
        clean[field] = value.strip()
    return clean


def duplicate_contact_fields(organization, contact):
    """Determine precisely which unique contact keys are already occupied in this workspace.

    Includes live Lead fields for customers converted from a Won opportunity, matching
    existing customer duplicate protection. Never checks another organization's data.
    """
    contacts = Customer.objects.filter(organization=organization)
    matched = []
    email = contact.get("email_key", "")
    phone = contact.get("phone_digits", "")
    if email and contacts.filter(Q(email_key=email) | Q(lead__email__iexact=email)).exists():
        matched.append("email")
    if phone and contacts.filter(Q(phone_digits=phone) | Q(lead__phone_digits=phone)).exists():
        matched.append("phone")
    return tuple(matched)


def duplicate_error_message(fields):
    if fields == ("email", "phone"):
        return "The email address and phone number are already used by customers in this workspace. Check the existing customer records before creating another."
    if fields == ("email",):
        return "This email address is already used by a customer in this workspace. Check the existing customer record or use another email address."
    if fields == ("phone",):
        return "This phone number is already used by a customer in this workspace. Check the existing customer record or use another phone number."
    return "A customer contact already exists in this workspace. Refresh the directory and check the email address and phone number."


@require_POST
@never_cache
@handle_api
def create_full(request):
    m = membership_for_leads(request, write=True)
    require_manager(m)
    data = body_as_json(request)
    if not isinstance(data, dict) or set(data) - {"customer", "primary_property", "note", "assigned_to", "source"}:
        fail("Invalid customer creation payload.")
    raw_contact = data.get("customer", {})
    if not isinstance(raw_contact, dict):
        fail("Customer must be an object.")
    contact = clean_contact(raw_contact)
    property_values = validate_property(data["primary_property"]) if data.get("primary_property") is not None else None
    source = data.get("source", "")
    if not isinstance(source, str) or len(source.strip()) > 80:
        fail("Source must be no more than 80 characters.")
    note = data.get("note", "")
    if not isinstance(note, str) or len(note.strip()) > 3000:
        fail("Note must be no more than 3000 characters.")
    assigned_id = data.get("assigned_to") or None
    assignee = None
    if assigned_id is not None:
        try:
            parsed_id = uuid.UUID(str(assigned_id))
        except (ValueError, TypeError, AttributeError):
            fail("Invalid assigned representative.")
        assignee = Membership.objects.filter(pk=parsed_id, organization_id=m.organization_id).first()
        if assignee is None:
            fail("Assigned representative is not in this workspace.", 403)
    matches = duplicate_contact_fields(m.organization, contact)
    if matches:
        fail(duplicate_error_message(matches), 409)
    fields = ("first_name", "last_name", "phone", "email", "email_key", "phone_digits", "customer_type", "preferred_contact_methods", "status", "tags")
    try:
        with transaction.atomic():
            customer = Customer.objects.create(
                organization=m.organization, created_by=request.user,
                assigned_to=assignee, source=source.strip(),
                **{key: contact[key] for key in fields},
            )
            if property_values:
                CustomerProperty.objects.create(customer=customer, is_primary=True, **property_values)
                event(customer, request.user, "Primary property added")
            if note.strip():
                CustomerNote.objects.create(customer=customer, author=request.user, body=note.strip())
                event(customer, request.user, "Customer note added")
            event(customer, request.user, "Customer created")
    except IntegrityError:
        # A concurrent request may have created the same contact after the initial
        # duplicate check. Recheck after rollback and return a specific conflict.
        fail(duplicate_error_message(duplicate_contact_fields(m.organization, contact)), 409)
    return JsonResponse({"customer": snapshot(customer, full=True)}, status=201)


@require_http_methods(["GET", "POST", "DELETE"])
@never_cache
@handle_api
def property_photo(request, customer_id, property_id):
    m = membership_for_leads(request, write=request.method != "GET")
    customer = lookup(m, customer_id)
    prop = get_object_or_404(CustomerProperty, pk=property_id, customer=customer)
    if request.method == "GET":
        if not prop.photo:
            fail("No property photo available.", 404)
        try:
            with prop.photo.open("rb") as file:
                with Image.open(file) as image:
                    image = ImageOps.exif_transpose(image)
                    image.thumbnail((480, 320))
                    output = BytesIO()
                    image.convert("RGB").save(output, format="JPEG", quality=82, optimize=True)
        except (OSError, UnidentifiedImageError, ValueError):
            fail("The property photo could not be read.", 404)
        response = HttpResponse(output.getvalue(), content_type="image/jpeg")
        response["Cache-Control"] = "private, no-store"
        response["X-Content-Type-Options"] = "nosniff"
        return response
    require_manager(m)
    if prop.source_lead_id:
        fail("Linked property photos must be managed from the original Lead.", 409)
    if request.method == "DELETE":
        with transaction.atomic():
            locked = CustomerProperty.objects.select_for_update().get(pk=prop.pk)
            old = locked.photo.name if locked.photo else None
            locked.photo = None
            locked.save(update_fields=["photo"])
            event(customer, request.user, "Property photo removed")
            if old:
                transaction.on_commit(lambda: locked.photo.storage.delete(old))
        return JsonResponse({"property": property_data(locked)})
    # CBR4B_PHOTO_UPLOAD_TRANSPORT_FIX
    # Distinguish wrong request encoding and missing multipart fields from
    # actual file-size errors. Avoid falsely blaming valid small images.
    if request.content_type != "multipart/form-data":
        fail('Property photo must be sent as multipart/form-data with a file field named "file".', 415)
    uploaded = request.FILES.get("file")
    if uploaded is None:
        fail('No photo file received. Select the image again and retry the upload.')
    if uploaded.size == 0:
        fail('The selected image is empty. Choose a non-empty JPG, PNG or WebP file.')
    if uploaded.size > MAX_PHOTO_BYTES:
        fail('The selected image exceeds the 5 MB upload limit.')
    if uploaded.content_type not in ALLOWED_CONTENT_TYPES:
        fail('Only JPG, PNG and WebP photos are accepted.')
    try:
        raw = uploaded.read(MAX_PHOTO_BYTES + 1)
        if len(raw) > MAX_PHOTO_BYTES:
            fail("Photo exceeds 5 MB.")
        with Image.open(BytesIO(raw)) as image:
            if image.format not in ("JPEG", "PNG", "WEBP"):
                fail("Unsupported image format.")
            if image.width * image.height > 24_000_000:
                fail("Image resolution exceeds the 24 megapixel limit.")
            image = ImageOps.exif_transpose(image)
            image.thumbnail((1600, 1200))
            output = BytesIO()
            image.convert("RGB").save(output, format="JPEG", quality=86, optimize=True)
    except (UnidentifiedImageError, OSError, ValueError, Image.DecompressionBombError):
        fail("Invalid or damaged image file.")
    with transaction.atomic():
        locked = CustomerProperty.objects.select_for_update().get(pk=prop.pk)
        old = locked.photo.name if locked.photo else None
        locked.photo.save(f"property-{uuid.uuid4().hex}.jpg", ContentFile(output.getvalue()), save=True)
        event(customer, request.user, "Property photo updated")
        if old:
            transaction.on_commit(lambda: locked.photo.storage.delete(old))
    return JsonResponse({"property": property_data(locked)}, status=200)


@require_http_methods(["GET", "POST"])
@never_cache
@handle_api
def gallery(request, customer_id, property_id):
    m = membership_for_leads(request, write=request.method == "POST")
    customer = lookup(m, customer_id)
    prop = get_object_or_404(CustomerProperty, pk=property_id, customer=customer)
    if request.method == "GET":
        return JsonResponse({"photos": [{"id": str(p.pk), "created_at": p.created_at.isoformat()} for p in prop.gallery_photos.all()]})
    require_manager(m)
    if request.content_type != "multipart/form-data":
        fail("Gallery uploads require multipart/form-data.", 415)
    files = request.FILES.getlist("files")
    if not files or len(files) > 10:
        fail("Choose 1 to 10 images per upload.")
    if prop.gallery_photos.count() + len(files) > 40:
        fail("Each property supports up to 40 additional photos.")
    processed = []
    for uploaded in files:
        if uploaded.size == 0 or uploaded.size > MAX_PHOTO_BYTES:
            fail("Each photo must be non-empty and no larger than 5 MB.")
        if uploaded.content_type not in ALLOWED_CONTENT_TYPES:
            fail("Only JPG, PNG and WebP images are accepted.")
        try:
            with Image.open(BytesIO(uploaded.read(MAX_PHOTO_BYTES + 1))) as im:
                if im.format not in ("JPEG", "PNG", "WEBP") or im.width * im.height > 24_000_000:
                    fail("Unsupported format or image resolution.")
                im = ImageOps.exif_transpose(im)
                im.thumbnail((1600, 1200))
                out = BytesIO()
                im.convert("RGB").save(out, format="JPEG", quality=86, optimize=True)
                processed.append(out.getvalue())
        except (OSError, ValueError, UnidentifiedImageError, Image.DecompressionBombError):
            fail("Invalid or damaged image file.")
    created = []
    with transaction.atomic():
        CustomerProperty.objects.select_for_update().get(pk=prop.pk)
        if prop.gallery_photos.count() + len(processed) > 40:
            fail("Property gallery limit reached.", 409)
        for data in processed:
            obj = CustomerPropertyPhoto(property=prop, uploaded_by=request.user)
            obj.image.save(f"gallery-{uuid.uuid4().hex}.jpg", ContentFile(data), save=True)
            created.append(obj)
        event(customer, request.user, f"Added {len(created)} property gallery photo(s)")
    return JsonResponse({"photos": [{"id":str(ph.pk), "created_at":ph.created_at.isoformat()} for ph in created]}, status=201)


@require_http_methods(["GET", "DELETE"])
@never_cache
@handle_api
def gallery_image(request, customer_id, property_id, photo_id):
    m = membership_for_leads(request, write=request.method == "DELETE")
    customer = lookup(m, customer_id)
    prop = get_object_or_404(CustomerProperty, pk=property_id, customer=customer)
    photo = get_object_or_404(CustomerPropertyPhoto, pk=photo_id, property=prop)
    if request.method == "DELETE":
        require_manager(m)
        with transaction.atomic():
            photo = CustomerPropertyPhoto.objects.select_for_update().get(pk=photo.pk)
            filename = photo.image.name
            photo.delete()
            event(customer, request.user, "Property gallery photo removed")
            transaction.on_commit(lambda: private_customer_storage.delete(filename))
        return JsonResponse({"deleted": True})
    try:
        with photo.image.open("rb") as infile:
            with Image.open(infile) as im:
                im = ImageOps.exif_transpose(im)
                im.thumbnail((800, 600))
                out = BytesIO()
                im.convert("RGB").save(out, format="JPEG", quality=84, optimize=True)
    except (OSError, ValueError, UnidentifiedImageError):
        fail("The photo could not be read.", 404)
    response = HttpResponse(out.getvalue(), content_type="image/jpeg")
    response["Cache-Control"] = "private, no-store"
    response["X-Content-Type-Options"] = "nosniff"
    return response
