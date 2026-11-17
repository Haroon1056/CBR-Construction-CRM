from datetime import timedelta
from django.db import transaction
from django.db.models import Q, Sum
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.views.decorators.cache import never_cache
from rest_framework.decorators import api_view
from rest_framework.response import Response
from rest_framework.exceptions import APIException, NotAuthenticated, PermissionDenied, ValidationError
from accounts.team_views import membership_for_request
from accounts.team_service import TeamInviteError
from apps.customers.models import Customer, CustomerProperty
from apps.inspections.models import Inspection
from .models import Estimate, EstimateEvent
from .serializers import EstimateSerializer

READ_ROLES = {'owner','admin','sales_manager','sales_rep','project_manager','accountant'}
WRITE_ROLES = {'owner','admin','sales_manager','sales_rep','project_manager'}
APPROVE_ROLES = {'owner','admin','sales_manager'}

def member(request, write=False):
    try:
        m = membership_for_request(request, manager=False)
    except TeamInviteError as exc:
        if exc.status == 401:
            raise NotAuthenticated(str(exc))
        error = APIException(str(exc)); error.status_code = exc.status; raise error
    if m.role not in (WRITE_ROLES if write else READ_ROLES):
        raise PermissionDenied('Role cannot access estimates.')
    if write and not request.user.email_verified:
        raise PermissionDenied('Verify your email before editing estimates.')
    return m

def scoped(m):
    qs = Estimate.objects.filter(organization_id=m.organization_id).select_related('customer__lead','property__source_lead','assigned_to__user','inspection').prefetch_related('items')
    if m.role == 'sales_rep':
        qs = qs.filter(Q(assigned_to=m) | Q(created_by=m.user))
    return qs

def audit(obj, request, action):
    EstimateEvent.objects.create(estimate=obj, actor=request.user, action=action)

@api_view(['GET', 'POST'])
@never_cache
def collection(request):
    m = member(request, request.method == 'POST')
    if request.method == 'GET':
        qs = scoped(m)
        q = request.query_params.get('search','').strip()
        if len(q) > 120: raise ValidationError({'search': 'Maximum 120 characters.'})
        if q:
            qs = qs.filter(Q(title__icontains=q) | Q(customer__first_name__icontains=q) | Q(customer__last_name__icontains=q) | Q(property__street__icontains=q))
        s = request.query_params.get('status','')
        if s:
            if s not in dict(Estimate.STATUSES): raise ValidationError({'status': 'Invalid status.'})
            qs = qs.filter(status=s)
        try: page = int(request.query_params.get('page',1))
        except (TypeError,ValueError): raise ValidationError({'page': 'Invalid page.'})
        if page < 1 or page > 100000: raise ValidationError({'page': 'Invalid page.'})
        base = scoped(m)
        stats = {'total':base.count(), 'draft':base.filter(status='draft').count(), 'sent':base.filter(status='sent').count(), 'approved':base.filter(status='approved').count(), 'declined':base.filter(status='declined').count(), 'total_value':str(base.aggregate(n=Sum('total'))['n'] or 0)}
        return Response({'results':EstimateSerializer(qs[(page-1)*20:page*20],many=True).data,'count':qs.count(),'page':page,'stats':stats})
    serializer = EstimateSerializer(data=request.data, context={'organization':m.organization})
    serializer.is_valid(raise_exception=True)
    if m.role == 'sales_rep' and serializer.validated_data.get('assigned_to') not in (None,m):
        raise PermissionDenied('Sales representatives can only assign themselves.')
    with transaction.atomic():
        obj = serializer.save(organization=m.organization,created_by=request.user)
        audit(obj,request,'created')
    return Response(EstimateSerializer(obj).data,status=201)

@api_view(['GET', 'PATCH', 'DELETE'])
@never_cache
def detail(request,estimate_id):
    m = member(request, request.method in ('PATCH', 'DELETE'))
    obj = get_object_or_404(scoped(m),pk=estimate_id)
    
    if request.method == 'DELETE':
        if obj.status not in ('draft', 'declined'):
            return Response(
                {
                    'detail': (
                        'Only Draft or Declined estimates '
                        'can be deleted. Approved estimates '
                        'are protected. Reopen a Sent '
                        'estimate as Draft before deletion.'
                    )
                },
                status=409,
            )

        with transaction.atomic():
            obj.delete()

        return Response(status=204)

    if request.method == 'GET':
        data = EstimateSerializer(obj).data
        data['history']=[{'action':x.action,'at':x.created_at.isoformat()} for x in obj.events.all()[:50]]
        return Response(data)
    serializer = EstimateSerializer(obj,data=request.data,partial=True,context={'organization':m.organization})
    serializer.is_valid(raise_exception=True)
    if m.role == 'sales_rep' and serializer.validated_data.get('assigned_to',obj.assigned_to) not in (None,m):
        raise PermissionDenied('Sales representatives can only assign themselves.')
    with transaction.atomic():
        obj = serializer.save()
        audit(obj,request,'updated')
    return Response(EstimateSerializer(obj).data)

@api_view(['POST'])
@never_cache
def change_status(request,estimate_id):
    m = member(request,True)
    value = request.data.get('status')
    if value not in ('sent','approved','declined','draft'):
        raise ValidationError({'status':'Choose draft, sent, approved or declined.'})
    if value in ('approved','declined') and m.role not in APPROVE_ROLES:
        raise PermissionDenied('Only managers may record approvals or declines.')
    with transaction.atomic():
        obj = get_object_or_404(
            scoped(m).select_for_update(of=("self",)),
            pk=estimate_id,
        )
        transitions = {'draft':('sent',),'sent':('draft','approved','declined'),'approved':(),'declined':()}
        if value not in transitions.get(obj.status,()):
            raise ValidationError({'status':'Invalid estimate status transition.'})
        if value == 'sent' and not obj.items.exists() and obj.subtotal == 0:
            raise ValidationError({'items':'Add priced items or costs before marking sent.'})
        obj.status = value
        if value == 'sent': obj.sent_at = timezone.now()
        if value == 'draft': obj.sent_at = None
        obj.save(update_fields=['status','sent_at','updated_at'])
        audit(obj,request,f'status_{value}')
    return Response(EstimateSerializer(obj).data)

@api_view(['GET'])
def options(request):
    m=member(request)
    customers=Customer.objects.filter(organization=m.organization).select_related('lead').order_by('first_name')[:300]
    properties=CustomerProperty.objects.filter(customer__organization=m.organization).select_related('source_lead')[:600]
    inspections=Inspection.objects.filter(organization=m.organization, status='completed').order_by('-created_at')[:300]
    team=m.organization.memberships.filter(is_active=True,role__in=WRITE_ROLES).select_related('user')
    return Response({'customers':[{'id':str(c.id),'name':f'{(c.lead or c).first_name} {(c.lead or c).last_name}'.strip()} for c in customers],
      'properties':[{'id':str(p.id),'customer_id':str(p.customer_id),'street':p.source_lead.property_street if p.source_lead_id else p.street,'city':p.source_lead.property_city if p.source_lead_id else p.city} for p in properties],
      'inspections':[{'id':str(i.id),'customer_id':str(i.customer_id),'property_id':str(i.property_id),'roof_area_sqft':str(i.roof_area_sqft) if i.roof_area_sqft is not None else None,'roof_pitch':i.pitch,'roof_facets':i.roof_facets,'ridge_length_ft':str(i.ridge_length_ft) if i.ridge_length_ft is not None else None,'eave_length_ft':str(i.eave_length_ft) if i.eave_length_ft is not None else None} for i in inspections],
      'members':[{'id':str(x.id),'name':x.user.get_full_name() or x.user.email} for x in team],
      'today':timezone.localdate().isoformat(),'default_expiry':(timezone.localdate()+timedelta(days=30)).isoformat()})

@api_view(['GET'])
@never_cache
def pdf(request,estimate_id):
    from django.http import FileResponse
    from .report_pdf import render_estimate_pdf
    m=member(request)
    obj=get_object_or_404(scoped(m),pk=estimate_id)
    stream=render_estimate_pdf(obj)
    response=FileResponse(stream,as_attachment=True,filename=f'CBR-Estimate-{str(obj.id)[:8].upper()}.pdf',content_type='application/pdf')
    response['Cache-Control']='private, no-store'
    response['X-Content-Type-Options']='nosniff'
    return response
