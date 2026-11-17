"""Crew APIs: tenant-scoped, audited and consistent with Module 10."""
from datetime import datetime, timedelta
from django.db import transaction
from django.db.models import Q
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework.decorators import api_view
from rest_framework.exceptions import APIException, NotAuthenticated, PermissionDenied, ValidationError
from rest_framework.response import Response
from accounts.models import Membership
from accounts.team_views import membership_for_request
from accounts.team_service import TeamInviteError
from apps.projects.models import Project
from .models import Crew, CrewAssignment, CrewAvailability, CrewMember, CrewTimeEntry, CrewEvent
from .serializers import CrewSerializer, AssignmentSerializer, AvailabilitySerializer, TimeEntrySerializer, display_name

READ={'owner','admin','sales_manager','sales_rep','project_manager','accountant','crew','inspector'}
WRITE={'owner','admin','sales_manager','project_manager'}

def member(request,write=False):
    try: m=membership_for_request(request,manager=False)
    except TeamInviteError as exc:
        if exc.status==401: raise NotAuthenticated(str(exc))
        e=APIException(str(exc));e.status_code=exc.status;raise e
    if m.role not in (WRITE if write else READ):raise PermissionDenied('Crew access denied.')
    if write and not request.user.email_verified:raise PermissionDenied('Verify your email before managing crews.')
    return m

def visible_crews(m):
    qs=Crew.objects.filter(organization=m.organization).prefetch_related('members__membership__user')
    if m.role=='crew': qs=qs.filter(members__membership=m)
    return qs.distinct()

def visible_projects(m):
    qs=Project.objects.filter(organization=m.organization)
    if m.role=='crew': qs=qs.filter(Q(crew=m)|Q(crew_assignments__crew__members__membership=m))
    if m.role=='sales_rep':qs=qs.filter(Q(assigned_to=m)|Q(created_by=m.user))
    return qs.distinct()

def audit(m,request,action,detail=''):
    CrewEvent.objects.create(organization=m.organization,actor=request.user,action=action,detail=detail[:250])

def week_bounds(request):
    raw=request.query_params.get('start','')
    try: start=datetime.strptime(raw,'%Y-%m-%d').date() if raw else timezone.localdate()
    except ValueError:raise ValidationError({'start':'Use YYYY-MM-DD.'})
    monday=start-timedelta(days=start.weekday())
    start_dt=timezone.make_aware(datetime.combine(monday,datetime.min.time()))
    end_dt=start_dt+timedelta(days=7)
    return monday,start_dt,end_dt

def scoped_assignment(m):
    return CrewAssignment.objects.filter(crew__in=visible_crews(m),project__in=visible_projects(m)).select_related('crew','project')

@api_view(['GET'])
def overview(request):
    m=member(request)
    monday,start_dt,end_dt=week_bounds(request)
    crews=visible_crews(m)
    assignments=scoped_assignment(m).filter(start_at__lt=end_dt,end_at__gt=start_dt).order_by('start_at')
    members=Membership.objects.filter(organization=m.organization,is_active=True).select_related('user')
    if m.role=='crew':members=members.filter(id=m.id)
    all_assignments=scoped_assignment(m)
    open_projects=visible_projects(m).filter(status__in=('scheduled','in_progress','on_hold'))
    assigned_project_ids=all_assignments.exclude(status='cancelled').values_list('project_id',flat=True)
    unassigned=open_projects.exclude(id__in=assigned_project_ids).order_by('start_date')[:8]
    events=CrewEvent.objects.filter(organization=m.organization)[:8] if m.role in WRITE else []
    busy_members=CrewAvailability.objects.filter(membership__in=members,status__in=('leave','unavailable'),start_at__lt=end_dt,end_at__gt=start_dt)
    busy_ids=set(busy_members.values_list('membership_id',flat=True))
    return Response({
        'week_start':monday.isoformat(),
        'crews':CrewSerializer(crews,many=True).data,
        'members':[{'id':str(x.id),'name':display_name(x),'role':x.role,'email':x.user.email,
                    'availability':'unavailable' if x.id in busy_ids else 'available'} for x in members],
        'assignments':AssignmentSerializer(assignments,many=True).data,
        'unassigned_projects':[{'id':str(p.id),'number':'PRJ-'+str(p.id)[:6].upper(),'title':p.title,
             'address':p.property_address_snapshot,'status':p.status,'start_date':p.start_date.isoformat() if p.start_date else None} for p in unassigned],
        'events':[{'action':x.action,'detail':x.detail,'at':x.created_at.isoformat()} for x in events],
        'stats':{'total_members':CrewMember.objects.filter(crew__in=crews,crew__active=True,membership__is_active=True).values('membership_id').distinct().count(),'active_crews':crews.filter(active=True).count(),
            'jobs_this_week':assignments.exclude(status='cancelled').count(),
            'jobs_completed':all_assignments.filter(status='completed').count(),
            'unassigned_projects':open_projects.exclude(id__in=assigned_project_ids).count()},
    })

@api_view(['GET','POST'])
def crews(request):
    m=member(request,request.method=='POST')
    if request.method=='GET':return Response(CrewSerializer(visible_crews(m),many=True).data)
    s=CrewSerializer(data=request.data,context={'organization':m.organization});s.is_valid(raise_exception=True)
    with transaction.atomic():
        obj=s.save(organization=m.organization,created_by=request.user)
        audit(m,request,'crew.created',obj.name)
    return Response(CrewSerializer(obj).data,status=201)

@api_view(['GET','PATCH','DELETE'])
def crew_detail(request,crew_id):
    m=member(request,request.method!='GET')
    obj=get_object_or_404(visible_crews(m),pk=crew_id)
    if request.method=='GET':return Response(CrewSerializer(obj).data)
    if request.method=='DELETE':
        if obj.assignments.exclude(status='cancelled').exists():raise ValidationError({'detail':'Crew has assignments. Deactivate it instead.'})
        obj.active=False;obj.save(update_fields=['active','updated_at']);audit(m,request,'crew.deactivated',obj.name)
        return Response({'active':False})
    s=CrewSerializer(obj,data=request.data,partial=True,context={'organization':m.organization});s.is_valid(raise_exception=True)
    with transaction.atomic():
        obj=s.save();audit(m,request,'crew.updated',obj.name)
    return Response(CrewSerializer(obj).data)

@api_view(['GET','POST'])
def assignments(request):
    m=member(request,request.method=='POST')
    if request.method=='GET':
        _,start_dt,end_dt=week_bounds(request)
        qs=scoped_assignment(m).filter(start_at__lt=end_dt,end_at__gt=start_dt)
        return Response(AssignmentSerializer(qs,many=True).data)
    s=AssignmentSerializer(data=request.data,context={'organization':m.organization});s.is_valid(raise_exception=True)
    with transaction.atomic():
        # Lock target crew to serialize schedule mutations for the same crew.
        Crew.objects.select_for_update().get(pk=s.validated_data['crew'].pk,organization=m.organization)
        s.is_valid(raise_exception=True)
        obj=s.save(created_by=request.user)
        # Synchronize to existing Module 10 crew memberships; only adds members.
        obj.project.crew.add(*[link.membership_id for link in obj.crew.members.all()])
        audit(m,request,'assignment.created',f'{obj.crew.name} → {obj.project.title}')
    return Response(AssignmentSerializer(obj).data,status=201)

@api_view(['PATCH','DELETE'])
def assignment_detail(request,item_id):
    m=member(request,True)
    obj=get_object_or_404(scoped_assignment(m),pk=item_id)
    if request.method=='DELETE':
        obj.status='cancelled';obj.save(update_fields=['status','updated_at']);audit(m,request,'assignment.cancelled',obj.crew.name)
        return Response({'status':'cancelled'})
    s=AssignmentSerializer(obj,data=request.data,partial=True,context={'organization':m.organization});s.is_valid(raise_exception=True)
    with transaction.atomic():
        Crew.objects.select_for_update().get(pk=s.validated_data.get('crew',obj.crew).pk)
        s.is_valid(raise_exception=True)
        obj=s.save()
        obj.project.crew.add(*[link.membership_id for link in obj.crew.members.all()])
        audit(m,request,'assignment.updated',obj.crew.name)
    return Response(AssignmentSerializer(obj).data)

@api_view(['GET','POST'])
def availability(request):
    m=member(request,request.method=='POST')
    if request.method=='GET':
        qs=CrewAvailability.objects.filter(membership__organization=m.organization)
        if m.role=='crew':qs=qs.filter(membership=m)
        return Response(AvailabilitySerializer(qs[:200],many=True).data)
    s=AvailabilitySerializer(data=request.data,context={'organization':m.organization});s.is_valid(raise_exception=True)
    obj=s.save(created_by=request.user);audit(m,request,'availability.created',display_name(obj.membership))
    return Response(AvailabilitySerializer(obj).data,status=201)

@api_view(['DELETE'])
def availability_detail(request,item_id):
    m=member(request,True)
    obj=get_object_or_404(CrewAvailability,pk=item_id,membership__organization=m.organization)
    obj.delete();audit(m,request,'availability.deleted');return Response(status=204)

@api_view(['GET','POST'])
def time_entries(request):
    m=member(request,request.method=='POST')
    if request.method=='GET':
        qs=CrewTimeEntry.objects.filter(crew__in=visible_crews(m),project__in=visible_projects(m)).select_related('membership__user','crew','project')[:200]
        if m.role=='crew':qs=qs.filter(membership=m)
        return Response(TimeEntrySerializer(qs,many=True).data)
    s=TimeEntrySerializer(data=request.data,context={'organization':m.organization});s.is_valid(raise_exception=True)
    obj=s.save(created_by=request.user);audit(m,request,'time.logged',display_name(obj.membership))
    return Response(TimeEntrySerializer(obj).data,status=201)

@api_view(['GET'])
def project_choices(request):
    m=member(request)
    qs=visible_projects(m).filter(status__in=('scheduled','in_progress','on_hold')).order_by('title')[:300]
    return Response([{'id':str(p.id),'number':'PRJ-'+str(p.id)[:6].upper(),'title':p.title,'address':p.property_address_snapshot,
                      'start_date':p.start_date.isoformat() if p.start_date else None} for p in qs])
