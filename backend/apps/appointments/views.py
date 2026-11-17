"""Organization- and membership-scoped appointment API; no fabricated calendar events."""
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
from django.db import transaction
from django.db.models import Q
from django.http import JsonResponse
from django.utils import timezone
from django.utils.dateparse import parse_datetime
from django.views.decorators.http import require_http_methods
from rest_framework.decorators import api_view
from rest_framework.response import Response
from rest_framework import status as http
from accounts.models import Membership
from apps.customers.models import Customer, CustomerProperty
from apps.leads.models import Lead
from .models import Appointment, AppointmentEvent

MANAGERS = {'owner','admin','sales_manager','project_manager'}
READERS = MANAGERS | {'sales_rep','inspector','crew'}
ACTIVE = {'scheduled','confirmed'}

def context(request, write=False):
    if not request.user.is_authenticated: return None, Response({'detail':'Authentication required.'},status=401)
    org = request.headers.get('X-Organization-ID','')
    try: member=Membership.objects.select_related('organization').get(user=request.user, organization_id=org)
    except (Membership.DoesNotExist,ValueError,TypeError): return None, Response({'detail':'Workspace unavailable.'},status=403)
    if member.role not in (MANAGERS if write else READERS): return None, Response({'detail':'Permission denied.'},status=403)
    return member, None

def scoped(member):
    qs=Appointment.objects.filter(organization=member.organization).select_related('customer','lead','property','property__customer','created_by').prefetch_related('assignees','events')
    if member.role not in MANAGERS: qs=qs.filter(assignees=member)
    return qs

def rep(a):
    c=a.customer or (a.property.customer if a.property_id else None)
    lead=a.lead or (c.lead if c and c.lead_id else None)
    name=(f'{lead.first_name} {lead.last_name}' if lead and c and c.lead_id else f'{c.first_name} {c.last_name}' if c else f'{lead.first_name} {lead.last_name}' if lead else '')
    prop=a.property
    return {'id':str(a.pk),'kind':a.kind,'title':a.title or a.get_kind_display(),'status':a.status,'starts_at':a.starts_at.isoformat(),'ends_at':a.ends_at.isoformat(),'timezone':a.timezone,
      'lead_id':str(a.lead_id) if a.lead_id else None,'customer_id':str(a.customer_id) if a.customer_id else None,'property_id':str(a.property_id) if a.property_id else None,
      'contact_name':name,'contact_phone':lead.phone if lead and c and c.lead_id else c.phone if c else lead.phone if lead else '', 'contact_email':lead.email if lead and c and c.lead_id else c.email if c else lead.email if lead else '',
      'street':prop.street if prop else lead.property_street if lead else '', 'city':prop.city if prop else lead.property_city if lead else '',
      'assignee_ids':[str(m.id) for m in a.assignees.all()],'assignees':[m.user.email for m in a.assignees.all()], 'notes':a.notes,'tags':a.tags,'location_note':a.location_note,
      'created_at':a.created_at.isoformat(), 'events':[{'id':str(e.id),'action':e.action,'detail':e.detail,'at':e.at.isoformat()} for e in a.events.all()[:30]]}

def validate(member, data, old=None):
    errors={}
    def pick(k, fallback=None):return data.get(k, getattr(old,k,fallback) if old else fallback)
    def related(model, raw, name, extra=None):
        if raw in (None,''):return None
        try: obj=model.objects.get(pk=raw,**(extra or {}));return obj
        except (model.DoesNotExist,ValueError,TypeError): errors[name]='Record unavailable in this workspace.';return None
    lead=related(Lead,pick('lead_id',str(old.lead_id) if old and old.lead_id else None),'lead_id',{'organization':member.organization,'archived_at__isnull':True})
    customer=related(Customer,pick('customer_id',str(old.customer_id) if old and old.customer_id else None),'customer_id',{'organization':member.organization})
    prop=related(CustomerProperty,pick('property_id',str(old.property_id) if old and old.property_id else None),'property_id',{'customer__organization':member.organization})
    if not (lead or customer):errors['contact']='Select an existing Lead or Customer.'
    if prop and customer and prop.customer_id!=customer.id: errors['property_id']='Property belongs to another customer.'
    if prop and not customer:errors['property_id']='Select its existing customer.'
    if lead and customer and customer.lead_id and customer.lead_id!=lead.id:errors['lead_id']='Lead does not match linked customer.'
    if lead and prop and prop.source_lead_id and prop.source_lead_id!=lead.id:errors['property_id']='Property does not match lead.'
    def date(k):
        v=pick(k)
        if isinstance(v,datetime):d=v
        else:d=parse_datetime(v) if isinstance(v,str) else None
        if not d or timezone.is_naive(d):errors[k]='Provide an ISO 8601 datetime with timezone offset.';return None
        return d
    start=date('starts_at');end=date('ends_at')
    if start and end:
        if end<=start:errors['ends_at']='Must follow start.'
        elif end-start>timedelta(hours=24):errors['ends_at']='Duration cannot exceed 24 hours.'
    zone=pick('timezone','UTC')
    try:ZoneInfo(zone)
    except (ZoneInfoNotFoundError,TypeError,ValueError):errors['timezone']='Use an IANA timezone, such as Asia/Karachi.'
    kind=pick('kind','roof_inspection');state=pick('status','scheduled')
    if kind not in Appointment.Kind.values:errors['kind']='Invalid appointment type.'
    if state not in Appointment.Status.values:errors['status']='Invalid appointment status.'
    notes=pick('notes','');title=pick('title','');location=pick('location_note','');tags=pick('tags',[])
    if not isinstance(notes,str) or len(notes)>3000:errors['notes']='Maximum 3000 characters.'
    if not isinstance(title,str) or len(title)>160:errors['title']='Maximum 160 characters.'
    if not isinstance(location,str) or len(location)>255:errors['location_note']='Maximum 255 characters.'
    if not isinstance(tags,list) or len(tags)>20 or any(not isinstance(t,str) or len(t)>40 for t in tags):errors['tags']='Up to 20 tags of 40 characters.'
    raw_assignees=pick('assignee_ids',[str(m.id) for m in old.assignees.all()] if old else [])
    if not isinstance(raw_assignees,list) or len(raw_assignees)>12 or len(set(map(str,raw_assignees)))!=len(raw_assignees):errors['assignee_ids']='Select up to 12 unique members.';raw_assignees=[]
    members=list(Membership.objects.filter(organization=member.organization,id__in=raw_assignees).select_related('user'))
    if len(members)!=len(raw_assignees):errors['assignee_ids']='One or more team members are not in this workspace.'
    return errors,dict(lead=lead,customer=customer,property=prop,kind=kind,status=state,starts_at=start,ends_at=end,timezone=zone,notes=notes,title=title,location_note=location,tags=tags),members

def conflicts(member,members,start,end,exclude=None):
    if not members or not start or not end:return []
    qs=Appointment.objects.filter(organization=member.organization,status__in=ACTIVE,starts_at__lt=end,ends_at__gt=start,assignees__in=members).distinct()
    if exclude:qs=qs.exclude(pk=exclude)
    return [{'id':str(a.pk),'title':a.title or a.get_kind_display(),'starts_at':a.starts_at.isoformat()} for a in qs[:15]]

@api_view(['GET','POST'])
def collection(request):
    member,err=context(request,request.method=='POST')
    if err:return err
    if request.method=='GET':
        qs=scoped(member)
        try:
            after=parse_datetime(request.query_params.get('from','')) if request.query_params.get('from') else timezone.now()-timedelta(days=30)
            before=parse_datetime(request.query_params.get('to','')) if request.query_params.get('to') else timezone.now()+timedelta(days=60)
            if not after or not before or timezone.is_naive(after) or timezone.is_naive(before) or before<=after or before-after>timedelta(days=370):raise ValueError()
        except ValueError:return Response({'detail':'Provide a valid timezone-aware range of at most 370 days.'},status=400)
        qs=qs.filter(starts_at__lt=before,ends_at__gt=after)
        if request.query_params.get('kind'):qs=qs.filter(kind=request.query_params['kind'])
        if request.query_params.get('status'):qs=qs.filter(status=request.query_params['status'])
        if request.query_params.get('customer_id'):qs=qs.filter(customer_id=request.query_params['customer_id'])
        if request.query_params.get('property_id'):qs=qs.filter(property_id=request.query_params['property_id'])
        if request.query_params.get('lead_id'):qs=qs.filter(Q(lead_id=request.query_params['lead_id'])|Q(customer__lead_id=request.query_params['lead_id'])|Q(property__source_lead_id=request.query_params['lead_id']))
        return Response({'results':[rep(a) for a in qs[:500]],'limited':qs.count()>500})
    errors,values,members=validate(member,request.data)
    if errors:return Response({'errors':errors},status=400)
    clash=conflicts(member,members,values['starts_at'],values['ends_at'])
    if clash:return Response({'detail':'Assigned staff already have an appointment during this time.','conflicts':clash},status=409)
    with transaction.atomic():
        a=Appointment.objects.create(organization=member.organization,created_by=request.user,updated_by=request.user,**values)
        a.assignees.set(members)
        AppointmentEvent.objects.create(appointment=a,actor=request.user,action='created',detail='Appointment scheduled')
    a= scoped(member).get(pk=a.pk)
    return Response({'appointment':rep(a)},status=201)

@api_view(['GET'])
def options(request):
    member,err=context(request)
    if err:return err
    members=Membership.objects.filter(organization=member.organization).select_related('user')
    if member.role not in MANAGERS:members=members.filter(pk=member.pk)
    cs=Customer.objects.filter(organization=member.organization)
    if member.role not in MANAGERS:cs=cs.filter(assigned_to=member)
    ls=Lead.objects.filter(organization=member.organization,archived_at__isnull=True)
    if member.role not in MANAGERS:ls=ls.filter(assigned_to=member)
    props=CustomerProperty.objects.filter(customer__in=cs)
    return Response({'members':[{'id':str(m.pk),'name':(f'{m.user.first_name} {m.user.last_name}'.strip() or m.user.email),'role':m.role} for m in members],
      'customers':[{'id':str(c.id),'name':f'{c.first_name} {c.last_name}'} for c in cs[:1000]],'leads':[{'id':str(l.id),'name':f'{l.first_name} {l.last_name}'} for l in ls[:1000]],
      'properties':[{'id':str(p.id),'customer_id':str(p.customer_id),'street':p.street,'city':p.city} for p in props[:1500]]})

@api_view(['GET'])
def summary(request):
    member,err=context(request)
    if err:return err
    now=timezone.now();today=timezone.localdate()
    qs=scoped(member)
    return Response({'today':qs.filter(starts_at__date=today).count(),'upcoming':qs.filter(starts_at__gte=now,status__in=ACTIVE).count(),
      'completed':qs.filter(status='completed').count(),'overdue':qs.filter(ends_at__lt=now,status__in=ACTIVE).count()})

@api_view(['GET','PATCH','DELETE'])
def detail(request,appointment_id):
    member,err=context(request,request.method!='GET')
    if err:return err
    a=scoped(member).filter(pk=appointment_id).first()
    if not a:return Response({'detail':'Appointment unavailable.'},status=404)
    if request.method=='GET':return Response({'appointment':rep(a)})
    if request.method=='DELETE':return Response({'detail':'Use Cancel status to preserve history.'},status=405)
    if a.status=='completed':return Response({'detail':'Completed appointments cannot be edited.'},status=409)
    if 'status' in request.data and request.data['status'] != a.status:
        return Response({'detail':'Use the status transition endpoint.'},status=409)
    errors,values,members=validate(member,request.data,a)
    if errors:return Response({'errors':errors},status=400)
    clash=conflicts(member,members,values['starts_at'],values['ends_at'],a.pk) if values['status'] in ACTIVE else []
    if clash:return Response({'detail':'Staff scheduling conflict.','conflicts':clash},status=409)
    with transaction.atomic():
        for k,v in values.items():setattr(a,k,v)
        a.updated_by=request.user;a.save();a.assignees.set(members)
        AppointmentEvent.objects.create(appointment=a,actor=request.user,action='updated',detail='Appointment updated or rescheduled')
    return Response({'appointment':rep(scoped(member).get(pk=a.pk))})

@api_view(['POST'])
def status_change(request,appointment_id):
    member,err=context(request,True)
    if err:return err
    a=scoped(member).filter(pk=appointment_id).first()
    if not a:return Response({'detail':'Appointment unavailable.'},status=404)
    new=request.data.get('status')
    allowed={'scheduled':{'confirmed','cancelled','completed','no_show'},'confirmed':{'scheduled','cancelled','completed','no_show'},'cancelled':set(),'completed':set(),'no_show':set()}
    if new not in allowed[a.status]:return Response({'detail':'Invalid appointment status transition.'},status=409)
    with transaction.atomic():
        a.status=new;a.updated_by=request.user;a.save(update_fields=['status','updated_by','updated_at'])
        AppointmentEvent.objects.create(appointment=a,actor=request.user,action='status_changed',detail=new)
    return Response({'appointment':rep(scoped(member).get(pk=a.pk))})
