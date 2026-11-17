"""Module 5A property directory. Does not create another property identity."""
from django.db.models import Q
from django.db import transaction
from django.views.decorators.http import require_http_methods
from apps.customers.models import CustomerEvent
from apps.customers.views import require_manager
from .models import RoofAsset
from apps.leads.views import body_as_json
from django.http import JsonResponse
from django.shortcuts import get_object_or_404
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET
from apps.customers.models import CustomerProperty
from apps.customers.views import visible, property_data
from apps.leads.views import handle_api, membership_for_leads, LeadError


def serialized(prop):
    customer = prop.customer
    info = property_data(prop)  # Linked Won Lead remains authoritative for address/roof type.
    return {
        **info,
        'customer_id': str(customer.pk),
        'customer_name': f'{customer.lead.first_name if customer.lead_id else customer.first_name} {customer.lead.last_name if customer.lead_id else customer.last_name}'.strip(),
        'customer_phone': customer.lead.phone if customer.lead_id else customer.phone,
        'customer_email': customer.lead.email if customer.lead_id else customer.email,
        'customer_type': customer.lead.customer_type if customer.lead_id else customer.customer_type,
        'customer_status': customer.status,
        'created_at': prop.created_at.isoformat(),
        'gallery_count': prop.gallery_photos.count(),
    }


def scoped(membership):
    ids = visible(membership).values('pk')
    return (CustomerProperty.objects.filter(customer_id__in=ids)
            .select_related('customer__lead', 'source_lead')
            .prefetch_related('gallery_photos'))


@require_GET
@never_cache
@handle_api
def directory(request):
    member = membership_for_leads(request)
    qs = scoped(member)
    term = (request.GET.get('q') or '').strip()
    if len(term) > 120:
        raise LeadError('Search must be no more than 120 characters.', 400)
    if term:
        qs = qs.filter(Q(street__icontains=term) | Q(city__icontains=term) |
                       Q(state__icontains=term) | Q(source_lead__property_street__icontains=term) |
                       Q(source_lead__property_city__icontains=term) |
                       Q(customer__first_name__icontains=term) | Q(customer__last_name__icontains=term) |
                       Q(customer__lead__first_name__icontains=term) |
                       Q(customer__lead__last_name__icontains=term))
    kind = (request.GET.get('customer_type') or '').strip()
    if kind not in ('', 'residential', 'commercial'):
        raise LeadError('Invalid property type.', 400)
    if kind:
        qs = qs.filter(Q(customer__lead__isnull=False, customer__lead__customer_type=kind) |
                       Q(customer__lead__isnull=True, customer__customer_type=kind))
    try:
        page = int(request.GET.get('page') or '1')
    except ValueError:
        raise LeadError('Invalid page.', 400)
    if page < 1 or page > 100000:
        raise LeadError('Invalid page.', 400)
    # Totals are scoped to the same company and same representative access as Customers.
    all_props = scoped(member)
    total = all_props.count()
    residential = all_props.filter(Q(customer__lead__isnull=False, customer__lead__customer_type='residential') |
                                   Q(customer__lead__isnull=True, customer__customer_type='residential')).count()
    result_count = qs.count()
    records = list(qs.order_by('-created_at', '-id')[(page - 1) * 10: page * 10])
    return JsonResponse({'count': result_count, 'page': page, 'page_size': 10,
                         'summary': {'total': total, 'residential': residential,
                                     'commercial': total - residential},
                         'results': [serialized(p) for p in records]})


@require_GET
@never_cache
@handle_api
def detail(request, property_id):
    member = membership_for_leads(request)
    prop = get_object_or_404(scoped(member), pk=property_id)
    return JsonResponse({'property': serialized(prop)})

ROOF_FIELDS = {
    'roof_brand': 120, 'roof_material': 120, 'roof_color': 80, 'ventilation': 120,
    'gutters': 120, 'pitch_description': 80, 'notes': 3000,
}
ROOF_YEARS = ('installation_year', 'warranty_expiry_year')
ROOF_COUNTS = ('skylights', 'stories')

def roof_data(asset):
    if asset is None:
        return None
    return {field: getattr(asset, field) for field in [*ROOF_FIELDS, *ROOF_YEARS, *ROOF_COUNTS, 'condition']} | {'updated_at': asset.updated_at.isoformat()}

@require_http_methods(['GET', 'PATCH'])
@never_cache
@handle_api
def roof_asset(request, property_id):
    member = membership_for_leads(request, write=request.method == 'PATCH')
    if request.method == 'PATCH':
        require_manager(member)
    # Scope by Customer visibility, not merely the posted organization header.
    prop = get_object_or_404(scoped(member), pk=property_id)
    if request.method == 'GET':
        return JsonResponse({'roof_asset': roof_data(RoofAsset.objects.filter(property_id=prop.pk).first())})
    data = body_as_json(request)
    allowed = set(ROOF_FIELDS) | set(ROOF_YEARS) | set(ROOF_COUNTS) | {'condition'}
    if not data or set(data) - allowed:
        raise LeadError('Supply one or more valid roof specification fields.', 400)
    for key, limit in ROOF_FIELDS.items():
        if key in data and (not isinstance(data[key], str) or len(data[key].strip()) > limit):
            raise LeadError(f'Invalid {key}.', 400)
        if key in data: data[key] = data[key].strip()
    for key in (*ROOF_YEARS, *ROOF_COUNTS):
        if key in data and data[key] is not None and (type(data[key]) is not int or not 0 <= data[key] <= (2100 if key in ROOF_YEARS else 1000)):
            raise LeadError(f'Invalid {key}.', 400)
    if data.get('installation_year') is not None and data.get('installation_year', 1900) < 1800:
        raise LeadError('Installation year must be 1800 or later.', 400)
    if 'condition' in data and data['condition'] not in ('', 'good', 'fair', 'poor', 'unknown'):
        raise LeadError('Invalid roof condition.', 400)
    with transaction.atomic():
        # Serialize creation and simultaneous changes against the canonical property row.
        prop = get_object_or_404(CustomerProperty.objects.select_for_update(), pk=prop.pk, customer__organization_id=member.organization_id)
        asset, _ = RoofAsset.objects.get_or_create(property=prop)
        candidate_year = data.get('installation_year', asset.installation_year)
        warranty_year = data.get('warranty_expiry_year', asset.warranty_expiry_year)
        if candidate_year is not None and warranty_year is not None and warranty_year < candidate_year:
            raise LeadError('Warranty expiry cannot precede installation year.', 400)
        for key, value in data.items(): setattr(asset, key, value)
        asset.save()
        CustomerEvent.objects.create(customer=prop.customer, actor=request.user, summary='Roof specifications updated')
    return JsonResponse({'roof_asset': roof_data(asset)})

from decimal import Decimal, InvalidOperation
from datetime import date
from django.db import transaction
from django.http import JsonResponse
from django.shortcuts import get_object_or_404
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods
from apps.customers.models import CustomerProperty, CustomerEvent
from apps.customers.views import require_manager
from apps.leads.views import handle_api, membership_for_leads, body_as_json, LeadError
from .models import RoofMeasurement

MEASUREMENT_DECIMALS = ('roof_area_sqft', 'perimeter_ft', 'ridge_length_ft', 'eave_length_ft')
MEASUREMENT_COUNTS = ('pitch_rise', 'facets')
MEASUREMENT_FIELDS = set(MEASUREMENT_DECIMALS) | set(MEASUREMENT_COUNTS) | {'source', 'measured_on', 'notes'}

def serialize_measurement(obj):
    if obj is None:
        return None
    return {k: (str(getattr(obj, k)) if getattr(obj, k) is not None else None)
            for k in MEASUREMENT_DECIMALS} | {
        'pitch_rise': obj.pitch_rise,
        'facets': obj.facets,
        'source': obj.source,
        'measured_on': obj.measured_on.isoformat() if obj.measured_on else None,
        'notes': obj.notes,
        'updated_at': obj.updated_at.isoformat(),
    }

@require_http_methods(['GET', 'PATCH'])
@never_cache
@handle_api
def measurements(request, property_id):
    member = membership_for_leads(request, write=request.method == 'PATCH')
    if request.method == 'PATCH':
        require_manager(member)
    prop = get_object_or_404(scoped(member), pk=property_id)
    if request.method == 'GET':
        return JsonResponse({'measurements': serialize_measurement(RoofMeasurement.objects.filter(property_id=prop.pk).first())})
    payload = body_as_json(request)
    if not isinstance(payload, dict) or not payload or set(payload) - MEASUREMENT_FIELDS:
        raise LeadError('Supply valid measurement fields.', 400)
    clean = {}
    for field in MEASUREMENT_DECIMALS:
        if field not in payload:
            continue
        v = payload[field]
        if v is None or v == '':
            clean[field] = None
            continue
        if isinstance(v, bool) or not isinstance(v, (int, float, str)):
            raise LeadError(f'Invalid {field}.', 400)
        try:
            d = Decimal(str(v))
        except (InvalidOperation, ValueError):
            raise LeadError(f'Invalid {field}.', 400)
        if not d.is_finite() or d <= 0 or d > Decimal('99999999') or d.as_tuple().exponent < -2:
            raise LeadError(f'{field} must be positive, at most 2 decimals.', 400)
        clean[field] = d
    for field in MEASUREMENT_COUNTS:
        if field not in payload:
            continue
        v = payload[field]
        limit = 24 if field == 'pitch_rise' else 1000
        if v is not None and (type(v) is not int or v < (0 if field == 'pitch_rise' else 1) or v > limit):
            raise LeadError(f'Invalid {field}.', 400)
        clean[field] = v
    if 'source' in payload:
        if payload['source'] not in ('manual', 'contractor', 'imported'):
            raise LeadError('Invalid measurement source.', 400)
        clean['source'] = payload['source']
    if 'notes' in payload:
        if not isinstance(payload['notes'], str) or len(payload['notes']) > 3000:
            raise LeadError('Invalid notes.', 400)
        clean['notes'] = payload['notes'].strip()
    if 'measured_on' in payload:
        v = payload['measured_on']
        if v is None or v == '':
            clean['measured_on'] = None
        elif isinstance(v, str):
            try:
                d = date.fromisoformat(v)
            except ValueError:
                raise LeadError('Use YYYY-MM-DD for measured_on.', 400)
            if d > date.today() or d.year < 1900:
                raise LeadError('Measurement date must not be in the future.', 400)
            clean['measured_on'] = d
        else:
            raise LeadError('Invalid measured_on.', 400)
    with transaction.atomic():
        locked = get_object_or_404(CustomerProperty.objects.select_for_update(), pk=prop.pk, customer__organization_id=member.organization_id)
        measurement, _ = RoofMeasurement.objects.get_or_create(property=locked, defaults={'updated_by': request.user})
        for key, value in clean.items():
            setattr(measurement, key, value)
        measurement.updated_by = request.user
        measurement.save()
        CustomerEvent.objects.create(customer=locked.customer, actor=request.user, summary='Roof measurements updated')
    return JsonResponse({'measurements': serialize_measurement(measurement)})

# Module 5D: private, reviewable roof imagery and tracing. NOT an automatic survey.
import math
from io import BytesIO
from PIL import Image, UnidentifiedImageError
from django.core.files.base import ContentFile
from django.http import FileResponse
from .models import RoofTrace

_TRACE_MAX_BYTES = 8 * 1024 * 1024

def _valid_points(value, maximum=100):
    if not isinstance(value, list) or len(value) > maximum:
        raise LeadError('Invalid tracing coordinates.', 400)
    for point in value:
        if (not isinstance(point, list) or len(point) != 2 or
            any(type(v) not in (int, float) or not math.isfinite(v) or not 0 <= v <= 1 for v in point)):
            raise LeadError('Coordinates must be normalized pairs between 0 and 1.', 400)
    return value

def _trace_json(trace):
    if trace is None:
        return None
    return {
        'has_image': bool(trace.image), 'points': trace.points,
        'scale_points': trace.scale_points,
        'known_distance_ft': str(trace.known_distance_ft) if trace.known_distance_ft is not None else None,
        'overhead_confirmed': trace.overhead_confirmed, 'method': trace.method,
        'review_state': trace.review_state, 'updated_at': trace.updated_at.isoformat(),
    }

@require_http_methods(['GET', 'PATCH'])
@never_cache
@handle_api
def roof_trace(request, property_id):
    member = membership_for_leads(request, write=request.method == 'PATCH')
    if request.method == 'PATCH':
        require_manager(member)
    prop = get_object_or_404(scoped(member), pk=property_id)
    if request.method == 'GET':
        return JsonResponse({'trace': _trace_json(RoofTrace.objects.filter(property_id=prop.pk).first())})
    data = body_as_json(request)
    if not isinstance(data, dict) or not data or set(data) - {'points','scale_points','known_distance_ft','overhead_confirmed','method','review_state'}:
        raise LeadError('Invalid roof tracing fields.', 400)
    clean = {}
    if 'points' in data:
        pts = _valid_points(data['points'])
        if pts and len(pts) < 3:
            raise LeadError('Roof outline requires at least 3 points.', 400)
        clean['points'] = pts
    if 'scale_points' in data:
        scale = _valid_points(data['scale_points'], 2)
        if scale and len(scale) != 2:
            raise LeadError('Calibration requires exactly two points.', 400)
        clean['scale_points'] = scale
    if 'known_distance_ft' in data:
        raw = data['known_distance_ft']
        if raw is None or raw == '':
            clean['known_distance_ft'] = None
        else:
            try:
                d = Decimal(str(raw))
            except (InvalidOperation, ValueError, TypeError):
                raise LeadError('Invalid reference distance.', 400)
            if not d.is_finite() or d <= 0 or d > Decimal('9999999') or d.as_tuple().exponent < -2:
                raise LeadError('Distance must be positive and have at most two decimals.', 400)
            clean['known_distance_ft'] = d
    if 'overhead_confirmed' in data:
        if type(data['overhead_confirmed']) is not bool:
            raise LeadError('Invalid overhead confirmation.', 400)
        clean['overhead_confirmed'] = data['overhead_confirmed']
    if 'method' in data:
        if data['method'] not in ('manual', 'experimental'):
            raise LeadError('Invalid tracing method.', 400)
        clean['method'] = data['method']
    if 'review_state' in data:
        if data['review_state'] not in ('draft', 'reviewed'):
            raise LeadError('Invalid review status.', 400)
        clean['review_state'] = data['review_state']
    with transaction.atomic():
        locked = get_object_or_404(CustomerProperty.objects.select_for_update(), pk=prop.pk, customer__organization_id=member.organization_id)
        trace, _ = RoofTrace.objects.get_or_create(property=locked, defaults={'updated_by': request.user})
        for key, value in clean.items():
            setattr(trace, key, value)
        if (trace.review_state == 'reviewed' and (
            not trace.image or not trace.overhead_confirmed or len(trace.points) < 3 or
            len(trace.scale_points) != 2 or not trace.known_distance_ft or
            trace.scale_points[0] == trace.scale_points[1])):
            raise LeadError('Review requires an overhead image, polygon and valid scale reference.', 400)
        # Any geometry/calibration change invalidates the earlier review.
        if any(k in clean for k in ('points','scale_points','known_distance_ft','overhead_confirmed','method')) and 'review_state' not in clean:
            trace.review_state = 'draft'
        trace.updated_by = request.user
        trace.save()
        CustomerEvent.objects.create(customer=locked.customer, actor=request.user, summary='Roof tracing updated')
    return JsonResponse({'trace': _trace_json(trace)})

@require_http_methods(['GET', 'POST', 'DELETE'])
@never_cache
@handle_api
def roof_trace_image(request, property_id):
    member = membership_for_leads(request, write=request.method != 'GET')
    if request.method != 'GET':
        require_manager(member)
    prop = get_object_or_404(scoped(member), pk=property_id)
    trace = RoofTrace.objects.filter(property_id=prop.pk).first()
    if request.method == 'GET':
        if trace is None or not trace.image:
            raise LeadError('Roof tracing image not found.', 404)
        response = FileResponse(trace.image.open('rb'), content_type='image/jpeg')
        response['Cache-Control'] = 'private, no-store'
        response['X-Content-Type-Options'] = 'nosniff'
        return response
    if request.method == 'POST':
        if not request.content_type.startswith('multipart/form-data'):
            raise LeadError('Upload must use multipart/form-data.', 415)
        image_file = request.FILES.get('file')
        if image_file is None:
            raise LeadError('No image received.', 400)
        if image_file.size == 0 or image_file.size > _TRACE_MAX_BYTES:
            raise LeadError('Image must be nonempty and no larger than 8 MB.', 400)
        try:
            im = Image.open(image_file)
            im.verify()
            image_file.seek(0)
            im = Image.open(image_file)
            if im.format not in ('PNG', 'JPEG', 'WEBP') or im.width * im.height > 25_000_000:
                raise LeadError('Use JPG, PNG or WebP within 25 megapixels.', 400)
            im = im.convert('RGB')
            im.thumbnail((3000, 3000))
            output = BytesIO()
            im.save(output, format='JPEG', quality=88)
        except (UnidentifiedImageError, OSError, ValueError):
            raise LeadError('Invalid photograph.', 400)
    with transaction.atomic():
        locked = get_object_or_404(CustomerProperty.objects.select_for_update(), pk=prop.pk, customer__organization_id=member.organization_id)
        trace, _ = RoofTrace.objects.get_or_create(property=locked, defaults={'updated_by': request.user})
        old_path = trace.image.name if trace.image else None
        if request.method == 'POST':
            trace.image.save(f'{trace.property_id}.jpg', ContentFile(output.getvalue()), save=False)
        else:
            trace.image = ''
        trace.points = []
        trace.scale_points = []
        trace.known_distance_ft = None
        trace.review_state = 'draft'
        trace.overhead_confirmed = False
        trace.updated_by = request.user
        trace.save()
        CustomerEvent.objects.create(customer=locked.customer, actor=request.user, summary='Roof tracing image uploaded' if request.method == 'POST' else 'Roof tracing image deleted')
        if old_path and old_path != trace.image.name:
            transaction.on_commit(lambda: trace.image.storage.delete(old_path))
    return JsonResponse({'trace': _trace_json(trace)})
