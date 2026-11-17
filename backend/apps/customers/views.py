"""Manager-controlled customer creation, explicit Won conversion, tenant and rep isolation."""
import re
from django.core.exceptions import ValidationError as DjangoValidationError
from django.core.validators import validate_email
from django.db import IntegrityError, transaction
from django.db.models import Q, Count
from django.http import JsonResponse
from django.shortcuts import get_object_or_404
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods, require_POST
from apps.leads.models import Lead, LeadActivity
from apps.leads.views import (
    LeadError, MANAGER_ROLES, handle_api, body_as_json, membership_for_leads,
    accessible_leads, log as lead_log,
)
from .models import Customer, CustomerProperty, CustomerNote, CustomerEvent

MAX_PER_PAGE = 50

def fail(message, status=400):
    raise LeadError(message, status)

def person(lead_or_customer):
    return {
        'first_name': lead_or_customer.first_name, 'last_name': lead_or_customer.last_name,
        'phone': lead_or_customer.phone, 'email': lead_or_customer.email,
        'customer_type': lead_or_customer.customer_type,
        'preferred_contact_methods': lead_or_customer.preferred_contact_methods,
    }

def clean_contact(data, *, existing=None):
    allowed = {'first_name','last_name','phone','email','customer_type','preferred_contact_methods','tags','status'}
    if set(data) - allowed:
        fail('Unknown or read-only customer fields are not accepted.')
    values = {'email':'', 'customer_type':'residential', 'preferred_contact_methods':[], 'tags':[], 'status':'active'}
    if existing is not None:values.update({**person(existing), 'tags': existing.tags, 'status': existing.status})
    values.update(data)
    for field in ('first_name','last_name','phone'):
        value=values.get(field)
        if not isinstance(value,str) or not value.strip() or len(value.strip())> (40 if field=='phone' else 100):
            fail(f'{field} is required and must be valid.')
        values[field]=value.strip()
    email=values.get('email','')
    if not isinstance(email,str) or len(email)>254: fail('Invalid email address.')
    email=email.strip().lower()
    if email:
        try: validate_email(email)
        except DjangoValidationError: fail('Invalid email address.')
    values['email']=email
    digits=re.sub(r'\D','', values['phone'])
    if not 7 <= len(digits) <= 20: fail('Enter a valid phone number (7–20 digits).')
    values['phone_digits']=digits
    values['email_key']=email
    if values.get('customer_type') not in ('residential','commercial'): fail('Invalid customer type.')
    if values.get('status','active') not in ('active','inactive'): fail('Invalid customer status.')
    methods=values.get('preferred_contact_methods',[])
    if not isinstance(methods,list) or len(methods)>4 or any(m not in ['phone','email','sms','any'] for m in methods):
        fail('Invalid preferred contact methods.')
    tags=values.get('tags',[])
    if not isinstance(tags,list) or len(tags)>20 or any(not isinstance(t,str) or len(t)>40 for t in tags):
        fail('Tags must be a list of up to 20 short labels.')
    return values

def require_manager(membership):
    if membership.role not in MANAGER_ROLES: fail('Customer management requires a manager role.',403)

def visible(membership):
    qs=Customer.objects.filter(organization_id=membership.organization_id).select_related('lead','assigned_to__user')
    if membership.role not in MANAGER_ROLES:
        accessible=accessible_leads(membership,include_archived=True)
        qs=qs.filter(Q(lead__isnull=False,lead__in=accessible) | Q(lead__isnull=True,assigned_to_id=membership.id) | Q(lead__isnull=True,created_by_id=membership.user_id))
    return qs

def lookup(membership,customer_id):
    return get_object_or_404(visible(membership),pk=customer_id)

def property_data(prop):
    linked=prop.source_lead
    return {'id':str(prop.pk), 'source_lead_id':str(linked.pk) if linked else None,
        'street':linked.property_street if linked else prop.street,
        'unit':linked.property_unit if linked else prop.unit,
        'city':linked.property_city if linked else prop.city,
        'state':linked.property_state if linked else prop.state,
        'postal_code':linked.property_postal_code if linked else prop.postal_code,
        'country':linked.property_country if linked else prop.country,
        'roof_type':linked.roof_type if linked else prop.roof_type,
        'is_primary':prop.is_primary,
        'photo_lead_id':str(linked.pk) if linked else None,
        'has_photo':bool(prop.photo), 'photo_property_id':str(prop.pk) if prop.photo else None,
        'gallery': [{'id':str(ph.pk),'created_at':ph.created_at.isoformat()} for ph in prop.gallery_photos.all()]}

def snapshot(c, *, full=False):
    lead=c.lead
    src=person(lead or c)
    props=list(c.properties.select_related('source_lead').order_by('-is_primary','created_at')) if full else []
    primary=props[0] if props else c.properties.select_related('source_lead').order_by('-is_primary','created_at').first()
    pdata=property_data(primary) if primary else None
    result={'id':str(c.pk),'lead_id':str(c.lead_id) if c.lead_id else None,**src,
       'status':c.status,'tags':c.tags, 'created_at':c.created_at.isoformat(),
       'assigned_to':str((lead.assigned_to_id if lead else c.assigned_to_id) or ''),
       'assigned_name': None, 'source':lead.source if lead else c.source,
       'primary_property':pdata, 'property_count':len(props) if full else c.properties.count()}
    member=lead.assigned_to if lead else c.assigned_to
    if member:
        result['assigned_name']=(' '.join([member.user.first_name,member.user.last_name])).strip() or member.user.email
    if full:
        result['properties']=[property_data(p) for p in props]
        events=[{'id':str(e.pk),'summary':e.summary,'at':e.created_at.isoformat(),'kind':'customer'} for e in c.events.all()[:30]]
        if lead:
            events += [{'id':str(e.pk),'summary':e.summary,'at':e.created_at.isoformat(),'kind':'lead'} for e in lead.activities.all()[:40]]
        result['activity']=sorted(events,key=lambda e:e['at'],reverse=True)[:40]
        result['notes']=[{'id':str(n.pk),'body':n.body,'author':n.author.email,'created_at':n.created_at.isoformat()} for n in c.notes.select_related('author').all()[:40]]
    return result

def duplicate_qs(org, values):
    q=Q()
    if values['email_key']: q |= Q(email_key=values['email_key']) | Q(lead__email__iexact=values['email_key'])
    if values['phone_digits']: q |= Q(phone_digits=values['phone_digits']) | Q(lead__phone_digits=values['phone_digits'])
    return Customer.objects.filter(organization=org).filter(q)

def event(customer,user,summary):
    CustomerEvent.objects.create(customer=customer,actor=user,summary=summary)

@require_http_methods(['GET','POST'])
@never_cache
@handle_api
def collection(request):
    m=membership_for_leads(request,write=request.method=='POST')
    if request.method=='POST':
        require_manager(m)
        data=clean_contact(body_as_json(request))
        if duplicate_qs(m.organization,data).exists(): fail('A customer with this email or phone already exists.',409)
        fields=('first_name','last_name','phone','email','email_key','phone_digits','customer_type','preferred_contact_methods','status','tags')
        try:
            with transaction.atomic():
                c=Customer.objects.create(organization=m.organization,created_by=request.user,**{k:data[k] for k in fields})
                event(c,request.user,'Customer created')
        except IntegrityError: fail('This customer already exists in the workspace.',409)
        return JsonResponse({'customer':snapshot(c,full=True)},status=201)
    qs=visible(m)
    q=(request.GET.get('q') or '').strip()
    if len(q)>120:fail('Search is too long.')
    if q:qs=qs.filter(Q(first_name__icontains=q)|Q(last_name__icontains=q)|Q(email__icontains=q)|Q(phone__icontains=q)|Q(lead__first_name__icontains=q)|Q(lead__last_name__icontains=q)|Q(lead__email__icontains=q)|Q(lead__phone__icontains=q)|Q(lead__property_city__icontains=q)).distinct()
    for fld,choices in [('status',Customer.Status.values),('customer_type',['residential','commercial'])]:
        v=request.GET.get(fld,'')
        if v and v not in choices: fail(f'Invalid {fld} filter.')
        if v and fld=='customer_type': qs=qs.filter(Q(lead__isnull=False,lead__customer_type=v) | Q(lead__isnull=True,customer_type=v))
        elif v:qs=qs.filter(**{fld:v})
    location=(request.GET.get('location') or '').strip()
    if len(location)>100:fail('Location filter is too long.')
    if location:
        qs=qs.filter(Q(properties__city__icontains=location)|Q(properties__state__icontains=location)|Q(lead__property_city__icontains=location)|Q(lead__property_state__icontains=location)).distinct()
    assigned=(request.GET.get('assigned_to') or '').strip()
    if assigned:
        import uuid
        try:uuid.UUID(assigned)
        except (ValueError,AttributeError):fail('Invalid assigned representative.')
        qs=qs.filter(Q(lead__isnull=False,lead__assigned_to_id=assigned)|Q(lead__isnull=True,assigned_to_id=assigned))
    try:page_size=int(request.GET.get('page_size','10'))
    except ValueError:fail('Invalid page size.')
    if page_size not in (10,25,50):fail('Page size must be 10, 25, or 50.')
    try:page=int(request.GET.get('page','1'))
    except ValueError:fail('Page must be a positive integer.')
    if page<1 or page>100000:fail('Invalid page.')
    totals=visible(m)
    summary={'total':totals.count(),
             'residential':totals.filter(Q(lead__isnull=False,lead__customer_type='residential') | Q(lead__isnull=True,customer_type='residential')).count(),
             'commercial':totals.filter(Q(lead__isnull=False,lead__customer_type='commercial') | Q(lead__isnull=True,customer_type='commercial')).count(),
             'active':totals.filter(status='active').count()}
    count=qs.count()
    qs=qs.order_by('-created_at','-id')[(page-1)*page_size:page*page_size]
    return JsonResponse({'results':[snapshot(c) for c in qs],'count':count,'page':page,'page_size':page_size,'summary':summary})

@require_POST
@never_cache
@handle_api
def convert(request):
    """Convert Won leads, with an explicit reviewed link for identical direct customers.

    We never merge records automatically. An existing Customer may be linked only
    after the manager explicitly confirms the candidate returned in the 409 response.
    """
    import uuid

    m = membership_for_leads(request, write=True)
    require_manager(m)
    data = body_as_json(request)
    if not isinstance(data, dict) or set(data) not in ({'lead_id'}, {'lead_id', 'existing_customer_id'}):
        fail('Provide a lead_id and optionally a confirmed existing_customer_id.')
    try:
        lead_id = uuid.UUID(str(data['lead_id']))
        chosen_id = uuid.UUID(str(data['existing_customer_id'])) if data.get('existing_customer_id') else None
    except (ValueError, TypeError, AttributeError, KeyError):
        fail('Invalid Lead or Customer ID.')

    with transaction.atomic():
        lead = get_object_or_404(accessible_leads(m).select_for_update(), pk=lead_id)
        if lead.status != Lead.Status.WON:
            fail('Only a Won lead can be converted into a customer.', 409)
        if Customer.objects.filter(lead=lead).exists():
            fail('This lead is already linked to a customer.', 409)
        values = clean_contact(person(lead))
        # Match IDs through a subquery, then lock only base Customer rows.
        # PostgreSQL does not support SELECT FOR UPDATE combined with DISTINCT.
        matching_ids = duplicate_qs(m.organization, values).values('pk')
        matches = list(
            Customer.objects.filter(organization=m.organization, pk__in=matching_ids)
            .select_for_update().order_by('pk')
        )

        if matches and chosen_id is None:
            # Never propose a link based only on one coincidentally matching number.
            # Both name parts, phone and any populated email must agree.
            candidates = [c for c in matches if c.lead_id is None and
                c.first_name.strip().casefold() == lead.first_name.strip().casefold() and
                c.last_name.strip().casefold() == lead.last_name.strip().casefold() and
                c.phone_digits == values['phone_digits'] and
                (c.email_key or '') == values['email_key']]
            payload = {'detail': 'A customer with matching contact information already exists. Review the customer before linking this Won lead. No records were changed.'}
            if len(matches) == 1 and len(candidates) == 1:
                c = candidates[0]
                payload['link_candidate'] = {
                    'id': str(c.pk), 'name': f'{c.first_name} {c.last_name}'.strip(),
                    'email': c.email, 'phone': c.phone,
                }
            return JsonResponse(payload, status=409)

        if chosen_id is not None:
            if len(matches) != 1 or matches[0].pk != chosen_id:
                fail('The selected customer is not the unique matching contact. Review the records manually.', 409)
            customer = matches[0]
            if customer.lead_id is not None:
                fail('This customer already belongs to another Lead. Automatic merging is not allowed.', 409)
            if (customer.first_name.strip().casefold() != lead.first_name.strip().casefold() or
                customer.last_name.strip().casefold() != lead.last_name.strip().casefold() or
                customer.phone_digits != values['phone_digits'] or
                (customer.email_key or '') != values['email_key']):
                fail('The Lead and Customer identities differ. Review and correct contact details before linking.', 409)
            customer.lead = lead
            if customer.assigned_to_id is None:
                customer.assigned_to = lead.assigned_to
                customer.save(update_fields=['lead', 'assigned_to', 'updated_at'])
            else:
                customer.save(update_fields=['lead', 'updated_at'])
            # Reuse an identical unlinked property rather than duplicating its address.
            def norm(value):
                return ' '.join((value or '').casefold().split())
            props = list(customer.properties.select_for_update())
            same = next((prop for prop in props if prop.source_lead_id is None and
                norm(prop.street) == norm(lead.property_street) and
                norm(prop.unit) == norm(lead.property_unit) and
                norm(prop.city) == norm(lead.property_city) and
                norm(prop.state) == norm(lead.property_state) and
                norm(prop.postal_code) == norm(lead.property_postal_code) and
                bool(norm(lead.property_street))), None)
            if same:
                same.source_lead = lead
                same.save(update_fields=['source_lead'])
            else:
                CustomerProperty.objects.create(customer=customer, source_lead=lead,
                    is_primary=not any(prop.is_primary for prop in props))
            event(customer, request.user, 'Existing customer linked to Won lead')
            lead_log(lead, request.user, LeadActivity.Type.UPDATED,
                'Converted to existing customer', {'customer_id': str(customer.id)})
            return JsonResponse({'customer': snapshot(customer, full=True)}, status=200)

        fields = ('first_name', 'last_name', 'phone', 'email', 'email_key',
                  'phone_digits', 'customer_type', 'preferred_contact_methods')
        try:
            # Normal conversion remains atomic, preserving the original Lead.
            with transaction.atomic():
                customer = Customer.objects.create(
                    organization=m.organization, lead=lead, created_by=request.user,
                    assigned_to=lead.assigned_to, **{k: values[k] for k in fields})
                CustomerProperty.objects.create(customer=customer, source_lead=lead, is_primary=True)
                event(customer, request.user, 'Converted from Won lead')
                lead_log(lead, request.user, LeadActivity.Type.UPDATED,
                    'Converted to customer', {'customer_id': str(customer.id)})
        except IntegrityError:
            fail('Lead or contact is already converted.', 409)
    return JsonResponse({'customer': snapshot(customer, full=True)}, status=201)

@require_http_methods(['GET','PATCH'])
@never_cache
@handle_api
def detail(request,customer_id):
    m=membership_for_leads(request,write=request.method=='PATCH')
    if request.method=='GET':return JsonResponse({'customer':snapshot(lookup(m,customer_id),full=True)})
    require_manager(m)
    patch=body_as_json(request)
    if not patch:fail('No changes supplied.')
    with transaction.atomic():
        # Do not FOR UPDATE nullable joined Lead/Membership rows (PostgreSQL forbids outer-join locks).
        c=get_object_or_404(Customer.objects.select_for_update().filter(organization_id=m.organization_id),pk=customer_id)
        basis=c.lead or c
        if c.lead_id and c.lead.archived_at is not None and set(patch) & {'first_name','last_name','phone','email','customer_type','preferred_contact_methods'}:
            fail('Restore the archived Lead before changing linked customer contact details.',409)
        current={**person(basis), 'tags':c.tags, 'status':c.status}
        data=clean_contact({**current, **patch})
        # Enforce duplicates before synchronizing contact with lead.
        if duplicate_qs(m.organization,data).exclude(pk=c.pk).exists():fail('Email or phone belongs to another customer.',409)
        for fld in ('first_name','last_name','phone','email','customer_type','preferred_contact_methods'):
            if fld in patch:
                setattr(c,fld,data[fld])
        c.email_key=data['email_key'];c.phone_digits=data['phone_digits']
        if 'status' in patch:c.status=data['status']
        if 'tags' in patch:c.tags=data['tags']
        try:c.save()
        except IntegrityError:fail('Duplicate customer email or phone.',409)
        if c.lead_id:
            lead=Lead.objects.select_for_update().get(pk=c.lead_id)
            for fld in ('first_name','last_name','phone','email','customer_type','preferred_contact_methods'):
                if fld in patch:setattr(lead,fld,data[fld])
            if 'phone' in patch:lead.phone_digits=data['phone_digits']
            lead.save(update_fields=[*([fld for fld in ('first_name','last_name','phone','email','customer_type','preferred_contact_methods','phone_digits') if fld in patch or fld=='phone_digits' and 'phone' in patch]),'updated_at'])
            lead_log(lead,request.user,LeadActivity.Type.UPDATED,'Contact updated from Customer profile',{'fields':list(patch)})
        event(c,request.user,'Customer profile updated')
    return JsonResponse({'customer':snapshot(c,full=True)})

@require_http_methods(['GET','POST'])
@never_cache
@handle_api
def properties(request,customer_id):
    m=membership_for_leads(request,write=request.method=='POST')
    c=lookup(m,customer_id)
    if request.method=='GET':return JsonResponse({'properties':[property_data(p) for p in c.properties.select_related('source_lead').all()]})
    require_manager(m)
    data=body_as_json(request)
    allowed={'street','unit','city','state','postal_code','country','roof_type','is_primary'}
    if set(data)-allowed:fail('Unrecognized property fields.')
    for f in ('street','city','state','postal_code'):
        if not isinstance(data.get(f),str) or not data[f].strip() or len(data[f])>255:fail(f'Provide a valid {f}.')
    for f in ('unit','country','roof_type'):
        if f in data and (not isinstance(data[f],str) or len(data[f])>100):fail(f'Invalid {f}.')
    if 'is_primary' in data and not isinstance(data['is_primary'],bool):fail('is_primary must be true or false.')
    with transaction.atomic():
        Customer.objects.select_for_update().get(pk=c.pk)
        primary=not c.properties.filter(is_primary=True).exists() or data.get('is_primary',False)
        if primary:c.properties.filter(is_primary=True).update(is_primary=False)
        p=CustomerProperty.objects.create(customer=c,**{k:v.strip() if isinstance(v,str) else v for k,v in data.items() if k!='is_primary'},is_primary=primary)
        event(c,request.user,'Property added to customer')
    return JsonResponse({'property':property_data(p)},status=201)


@require_http_methods(['PATCH', 'DELETE'])
@never_cache
@handle_api
def property_detail(request, customer_id, property_id):
    """Edit or safely remove a direct-customer property. Linked Lead assets are immutable here."""
    m = membership_for_leads(request, write=True)
    require_manager(m)
    with transaction.atomic():
        customer = get_object_or_404(Customer.objects.select_for_update(), pk=customer_id, organization_id=m.organization_id)
        prop = get_object_or_404(CustomerProperty.objects.select_for_update(), pk=property_id, customer=customer)
        if prop.source_lead_id:
            fail('This property belongs to a Lead. Edit its details from the Lead record.', 409)
        if request.method == 'DELETE':
            if prop.photo or prop.gallery_photos.exists():
                fail('Remove the cover and gallery photos before deleting this property.', 409)
            was_primary = prop.is_primary
            prop.delete()
            if was_primary:
                replacement = customer.properties.order_by('created_at', 'id').first()
                if replacement:
                    replacement.is_primary = True
                    replacement.save(update_fields=['is_primary'])
            event(customer, request.user, 'Customer property deleted')
            return JsonResponse({'deleted': True})
        patch = body_as_json(request)
        allowed = {'street', 'unit', 'city', 'state', 'postal_code', 'country', 'roof_type', 'is_primary'}
        if not isinstance(patch, dict) or not patch or set(patch) - allowed:
            fail('Supply supported property fields to update.')
        limits = {'street':255, 'unit':80, 'city':100, 'state':100, 'postal_code':24, 'country':100, 'roof_type':100}
        for field, limit in limits.items():
            if field in patch:
                value = patch[field]
                if not isinstance(value, str) or len(value.strip()) > limit or (field in ('street','city','state','postal_code') and not value.strip()):
                    fail(f'Invalid {field}.')
                setattr(prop, field, value.strip())
        if 'is_primary' in patch:
            if not isinstance(patch['is_primary'], bool):
                fail('is_primary must be true or false.')
            if patch['is_primary']:
                customer.properties.exclude(pk=prop.pk).filter(is_primary=True).update(is_primary=False)
                prop.is_primary = True
            elif prop.is_primary and customer.properties.exclude(pk=prop.pk).exists():
                fail('Choose a replacement primary property before unsetting this one.', 409)
        prop.save()
        event(customer, request.user, 'Customer property updated')
        return JsonResponse({'property':property_data(prop)})

@require_http_methods(['GET','POST'])
@never_cache
@handle_api
def notes(request,customer_id):
    m=membership_for_leads(request,write=request.method=='POST')
    c=lookup(m,customer_id)
    if request.method=='GET':return JsonResponse({'notes':[{'id':str(n.pk),'body':n.body,'author':n.author.email,'created_at':n.created_at.isoformat()} for n in c.notes.select_related('author')[:40]]})
    data=body_as_json(request)
    if set(data)!={'body'} or not isinstance(data['body'],str) or not 1<=len(data['body'].strip())<=3000:fail('Note must be 1–3000 characters.')
    with transaction.atomic():
        note=CustomerNote.objects.create(customer=c,author=request.user,body=data['body'].strip())
        event(c,request.user,'Customer note added')
    return JsonResponse({'note':{'id':str(note.pk),'body':note.body,'author':request.user.email,'created_at':note.created_at.isoformat()}},status=201)
