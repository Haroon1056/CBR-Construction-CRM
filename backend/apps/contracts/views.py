"""Contracts API: workspace isolation, controlled transitions and limited-access signing links."""
import hashlib
import secrets
from datetime import timedelta
from decimal import Decimal
from django.db import transaction
from django.db.models import Q, Sum
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.views.decorators.cache import never_cache
from rest_framework.decorators import api_view, permission_classes, throttle_classes, parser_classes
from rest_framework.permissions import AllowAny
from rest_framework.throttling import AnonRateThrottle
from rest_framework.parsers import MultiPartParser, FormParser
from rest_framework.exceptions import APIException, NotAuthenticated, PermissionDenied, ValidationError
from rest_framework.response import Response
from django.http import FileResponse
from accounts.team_views import membership_for_request
from accounts.team_service import TeamInviteError
from apps.estimates.models import Estimate
from apps.customers.models import Customer, CustomerProperty
from .models import Contract, ContractEvent, ContractAttachment
from .serializers import ContractSerializer, AttachmentSerializer

READ = {'owner','admin','sales_manager','sales_rep','project_manager','accountant'}
WRITE = {'owner','admin','sales_manager','sales_rep','project_manager'}
MANAGERS = {'owner','admin','sales_manager'}

def membership(request, write=False):
    try:
        m = membership_for_request(request, manager=False)
    except TeamInviteError as exc:
        if exc.status == 401: raise NotAuthenticated(str(exc))
        err = APIException(str(exc)); err.status_code = exc.status; raise err
    if m.role not in (WRITE if write else READ):
        raise PermissionDenied('Your role cannot access contracts.')
    if write and not request.user.email_verified:
        raise PermissionDenied('Verify your email before changing contracts.')
    return m

def scoped(m):
    qs = Contract.objects.filter(organization_id=m.organization_id).select_related(
        'customer__lead','property__source_lead','estimate','assigned_to__user'
    ).prefetch_related('items','attachments')
    if m.role == 'sales_rep':
        qs = qs.filter(Q(assigned_to=m) | Q(created_by=m.user))
    return qs

def event(obj, request, action, detail=''):
    ContractEvent.objects.create(contract=obj, actor=request.user, action=action, detail=detail[:240])

@api_view(['GET','POST'])
@never_cache
def collection(request):
    m = membership(request, request.method == 'POST')
    if request.method == 'GET':
        qs = scoped(m)
        search = request.query_params.get('search','').strip()
        status = request.query_params.get('status','').strip()
        try: page = int(request.query_params.get('page',1))
        except (ValueError,TypeError): raise ValidationError({'page':'Invalid page.'})
        if page < 1 or page > 100000: raise ValidationError({'page':'Invalid page.'})
        if len(search) > 120: raise ValidationError({'search':'Maximum 120 characters.'})
        if search:
            qs = qs.filter(Q(customer_name_snapshot__icontains=search) | Q(property_address_snapshot__icontains=search) | Q(title__icontains=search))
        if status:
            if status not in dict(Contract.STATUSES): raise ValidationError({'status':'Invalid status.'})
            qs = qs.filter(status=status)
        base = scoped(m)
        stats = {'total':base.count(),'draft':base.filter(status='draft').count(),
                 'sent':base.filter(status='sent').count(),'signed':base.filter(status='signed').count(),
                 'void':base.filter(status='void').count(),
                 'total_value':str(base.exclude(status='void').aggregate(value=Sum('amount'))['value'] or Decimal('0'))}
        return Response({'results':ContractSerializer(qs[(page-1)*20:page*20], many=True).data,
                         'count':qs.count(),'page':page,'stats':stats})
    s = ContractSerializer(data=request.data,context={'organization':m.organization})
    s.is_valid(raise_exception=True)
    if m.role == 'sales_rep' and s.validated_data.get('assigned_to') not in (None,m):
        raise PermissionDenied('Sales reps can assign contracts only to themselves.')
    with transaction.atomic():
        obj = s.save(organization=m.organization, created_by=request.user)
        event(obj,request,'created')
    return Response(ContractSerializer(obj).data,status=201)

@api_view(['GET','PATCH'])
@never_cache
def detail(request,contract_id):
    m = membership(request,request.method=='PATCH')
    obj = get_object_or_404(scoped(m),pk=contract_id)
    if request.method == 'GET':
        return Response(ContractSerializer(obj,context={'include_history':True}).data)
    s = ContractSerializer(obj,data=request.data,partial=True,context={'organization':m.organization})
    s.is_valid(raise_exception=True)
    if m.role == 'sales_rep' and s.validated_data.get('assigned_to',obj.assigned_to) not in (None,m):
        raise PermissionDenied('Sales reps can assign contracts only to themselves.')
    with transaction.atomic():
        obj = s.save()
        event(obj,request,'updated')
    return Response(ContractSerializer(obj,context={'include_history':True}).data)

@api_view(['GET'])
@never_cache
def options(request):
    m=membership(request)
    customers=Customer.objects.filter(organization=m.organization).select_related('lead').order_by('first_name')[:300]
    properties=CustomerProperty.objects.filter(customer__organization=m.organization).select_related('source_lead')[:600]
    approved = Estimate.objects.filter(organization=m.organization,status='approved',contract__isnull=True).select_related('customer__lead','property__source_lead').order_by('-created_at')[:200]
    members=m.organization.memberships.filter(is_active=True,role__in=WRITE).select_related('user')
    return Response({
        'customers':[{'id':str(c.id),'name':f'{(c.lead or c).first_name} {(c.lead or c).last_name}'.strip()} for c in customers],
        'properties':[{'id':str(p.id),'customer_id':str(p.customer_id),
          'street':p.source_lead.property_street if p.source_lead_id else p.street,
          'city':p.source_lead.property_city if p.source_lead_id else p.city} for p in properties],
        'estimates':[{'id':str(e.id),'number':f'EST-{str(e.id)[:6].upper()}',
          'customer':str(e.customer_id),'property':str(e.property_id),
          'title':e.title,'total':str(e.total)} for e in approved],
        'members':[{'id':str(x.id),'name':x.user.get_full_name() or x.user.email} for x in members],
        'today':timezone.localdate().isoformat()})

@api_view(['POST'])
@never_cache
def status(request,contract_id):
    m=membership(request,True)
    action = request.data.get('status')
    if action not in ('sent','void'):
        raise ValidationError({'status':'Use sent or void. Signatures have separate endpoints.'})
    if action == 'void' and m.role not in MANAGERS:
        raise PermissionDenied('Only a manager can void contracts.')
    with transaction.atomic():
        obj=get_object_or_404(scoped(m).select_for_update(of=('self',)),pk=contract_id)
        if action=='sent':
            if obj.status != 'draft': raise ValidationError({'status':'Only Draft may be marked Sent.'})
            if obj.valid_until < timezone.localdate():
                raise ValidationError({'valid_until':'Contract validity date is in the past.'})
            if obj.amount <= 0 or not obj.scope_of_work.strip():
                raise ValidationError({'scope_of_work':'Set a scope and contract value before sending.'})
            obj.status='sent'; obj.sent_at=timezone.now()
            obj.save(update_fields=['status','sent_at','updated_at'])
        else:
            if obj.status not in ('draft','sent'):
                raise ValidationError({'status':'Only unsigned Draft or Sent contracts may be voided.'})
            obj.status='void'; obj.voided_at=timezone.now(); obj.signing_token_hash=''; obj.signing_token_expires_at=None
            obj.save(update_fields=['status','voided_at','signing_token_hash','signing_token_expires_at','updated_at'])
        event(obj,request,action)
    return Response(ContractSerializer(obj).data)

@api_view(['POST'])
@never_cache
def generate_signing_link(request,contract_id):
    m=membership(request,True)
    with transaction.atomic():
        obj=get_object_or_404(scoped(m).select_for_update(of=('self',)),pk=contract_id)
        if obj.status != 'sent' or obj.customer_signed_at or obj.valid_until < timezone.localdate():
            raise ValidationError({'detail':'A signing link is available only for unsigned Sent contracts.'})
        token=secrets.token_urlsafe(32)
        obj.signing_token_hash=hashlib.sha256(token.encode('ascii')).hexdigest()
        obj.signing_token_expires_at=timezone.now()+timedelta(days=14)
        obj.save(update_fields=['signing_token_hash','signing_token_expires_at','updated_at'])
        event(obj,request,'link_issued','Customer signing link created; no email was sent.')
    return Response({'token':token,'expires_at':obj.signing_token_expires_at.isoformat()})

@api_view(['POST'])
@never_cache
def contractor_sign(request,contract_id):
    m=membership(request,True)
    if m.role not in MANAGERS:
        raise PermissionDenied('Only managers can countersign contracts.')
    full_name=str(request.data.get('name','')).strip()
    if not request.data.get('consent') or len(full_name)<2 or len(full_name)>220:
        raise ValidationError({'name':'Enter a signer name and confirm agreement to sign.'})
    with transaction.atomic():
        obj=get_object_or_404(scoped(m).select_for_update(of=('self',)),pk=contract_id)
        if obj.status != 'sent' or obj.contractor_signed_at:
            raise ValidationError({'detail':'Contract must be Sent and not already countersigned.'})
        obj.contractor_signer_name=full_name
        obj.contractor_signed_at=timezone.now()
        if obj.customer_signed_at:
            obj.status='signed'; obj.signing_token_hash=''; obj.signing_token_expires_at=None
        obj.save(update_fields=['contractor_signer_name','contractor_signed_at','status','signing_token_hash','signing_token_expires_at','updated_at'])
        event(obj,request,'contractor_signed',f'Internal user {request.user.pk} acknowledged contract.')
    return Response(ContractSerializer(obj,context={'include_history':True}).data)

class SigningThrottle(AnonRateThrottle):
    rate = '15/minute'

@api_view(['GET','POST'])
@permission_classes([AllowAny])
@throttle_classes([SigningThrottle])
@never_cache
def public_sign(request,token):
    if len(token)<30 or len(token)>200:
        return Response({'detail':'Signing link invalid or expired.'},status=404)
    digest=hashlib.sha256(token.encode('utf-8')).hexdigest()
    with transaction.atomic():
        obj=get_object_or_404(Contract.objects.select_for_update(of=('self',)),signing_token_hash=digest,status='sent')
        if obj.valid_until < timezone.localdate() or not obj.signing_token_expires_at or obj.signing_token_expires_at <= timezone.now():
            return Response({'detail':'Signing link expired.'},status=410)
        if obj.customer_signed_at:
            return Response({'detail':'Contract has already been signed.'},status=409)
        public_data={
          'number':f'CON-{str(obj.id)[:6].upper()}', 'customer_name':obj.customer_name_snapshot,
          'property_address':obj.property_address_snapshot,'title':obj.title,'scope_of_work':obj.scope_of_work,
          'terms_and_conditions':obj.terms_and_conditions,'warranty_terms':obj.warranty_terms,
          'payment_terms':obj.payment_terms,'amount':str(obj.amount),'deposit_amount':str(obj.deposit_amount),'payment_method':obj.payment_method,
          'start_date':obj.start_date.isoformat() if obj.start_date else None,'end_date':obj.end_date.isoformat() if obj.end_date else None,
          'items':[{'description':i.description,'quantity':str(i.quantity),'unit':i.unit,'unit_price':str(i.unit_price),'line_total':str(i.line_total)} for i in obj.items.all()],
          'expires_at':obj.signing_token_expires_at.isoformat(),
        }
        if request.method=='GET': return Response(public_data)
        name=str(request.data.get('name','')).strip()
        consent=request.data.get('consent') is True
        if not consent or len(name)<2 or len(name)>220:
            raise ValidationError({'name':'Enter your name and expressly agree to sign.'})
        # Basic audit trail: link possession is NOT independent identity verification.
        obj.customer_signer_name=name; obj.customer_signed_at=timezone.now()
        obj.signing_token_hash=''; obj.signing_token_expires_at=None
        if obj.contractor_signed_at: obj.status='signed'
        obj.save(update_fields=['customer_signer_name','customer_signed_at','status','signing_token_hash','signing_token_expires_at','updated_at'])
        ContractEvent.objects.create(contract=obj, action='customer_signed',
            detail='Customer typed name and accepted terms via private link (identity not verified).',
            source_ip=request.META.get('REMOTE_ADDR'))
        return Response({'signed':True,'number':public_data['number'],'status':obj.status})

@api_view(['GET'])
@never_cache
def pdf(request,contract_id):
    from .report_pdf import render_contract_pdf
    m=membership(request)
    obj=get_object_or_404(scoped(m),pk=contract_id)
    stream=render_contract_pdf(obj)
    resp=FileResponse(stream,as_attachment=True,filename=f'CBR-Contract-{str(obj.id)[:8].upper()}.pdf',content_type='application/pdf')
    resp['Cache-Control']='private, no-store'
    resp['X-Content-Type-Options']='nosniff'
    return resp

@api_view(['GET','POST'])
@parser_classes([MultiPartParser,FormParser])
@never_cache
def attachments(request,contract_id):
    m=membership(request,request.method=='POST')
    obj=get_object_or_404(scoped(m),pk=contract_id)
    if request.method=='GET':
        return Response(AttachmentSerializer(obj.attachments.all(),many=True).data)
    if obj.status not in ('draft','sent'):
        raise ValidationError({'detail':'A signed or void contract is locked.'})
    f=request.FILES.get('file')
    if not f or f.size>10*1024*1024 or f.size<=0 or f.content_type not in ('application/pdf','image/jpeg','image/png'):
        raise ValidationError({'file':'Attach a PDF, JPEG or PNG of at most 10 MB.'})
    item=ContractAttachment.objects.create(contract=obj,file=f,filename=f.name[:180],uploaded_by=request.user)
    event(obj,request,'attachment_added',item.filename)
    return Response(AttachmentSerializer(item).data,status=201)

@api_view(['GET','DELETE'])
@never_cache
def attachment_detail(request,contract_id,attachment_id):
    m=membership(request,request.method=='DELETE')
    obj=get_object_or_404(scoped(m),pk=contract_id)
    item=get_object_or_404(obj.attachments,pk=attachment_id)
    if request.method=='GET':
        item.file.open('rb')
        resp=FileResponse(item.file,as_attachment=True,filename=item.filename)
        resp['Cache-Control']='private, no-store'
        resp['X-Content-Type-Options']='nosniff'
        return resp
    if obj.status!='draft': raise ValidationError({'detail':'Only Draft attachments may be deleted.'})
    name=item.filename
    item.file.delete(save=False)
    item.delete()
    event(obj,request,'attachment_deleted',name)
    return Response(status=204)
