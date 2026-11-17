"""Module 13 endpoints: all reads and writes are scoped to active organization membership."""
from datetime import date,timedelta
from decimal import Decimal
from django.db import transaction
from django.db.models import Sum
from django.shortcuts import get_object_or_404
from django.http import FileResponse
from django.utils import timezone
from rest_framework.decorators import api_view,parser_classes
from rest_framework.parsers import FormParser,MultiPartParser
from rest_framework.exceptions import APIException,NotAuthenticated,PermissionDenied,ValidationError
from rest_framework.response import Response
from accounts.team_views import membership_for_request
from accounts.team_service import TeamInviteError
from apps.projects.models import Project
from apps.estimates.models import Estimate
from apps.contracts.models import Contract
from .models import Invoice,Payment,PaymentFile
from .services import save_invoice,change_status,post_payment,reverse_payment,financials,paid_amount, event
from .report_pdf import invoice_pdf

READ={'owner','admin','accountant','sales_manager','sales_rep','project_manager'}
WRITE={'owner','admin','accountant','sales_manager','project_manager'}
REVERSE={'owner','admin','accountant'}

def member(request,kind='read'):
    try:m=membership_for_request(request,manager=False)
    except TeamInviteError as exc:
        if exc.status==401:raise NotAuthenticated(str(exc))
        err=APIException(str(exc));err.status_code=exc.status;raise err
    allowed=READ if kind=='read' else (REVERSE if kind=='reverse' else WRITE)
    if m.role not in allowed:raise PermissionDenied('Your workspace role cannot perform this billing action.')
    if kind!='read' and not request.user.email_verified:raise PermissionDenied('Verify your email before changing financial records.')
    return m

def invoice_queryset(org):return Invoice.objects.filter(organization=org).select_related('customer','project','property').prefetch_related('items','payments')
def payment_queryset(org):return Payment.objects.filter(organization=org).select_related('invoice')

def payment_data(p):
    return dict(id=str(p.pk),invoice=str(p.invoice_id),invoice_number=p.invoice.number,amount=str(p.amount),payment_date=str(p.payment_date),method=p.method,reference=p.reference,notes=p.notes,reversed=bool(p.reversed_at),reversed_at=p.reversed_at,created_at=p.created_at,proof_count=p.proofs.count() if hasattr(p,'proofs') else 0)

def invoice_data(obj,full=False):
    f=financials(obj)
    result=dict(id=str(obj.pk),number=obj.number,customer=str(obj.customer_id),customer_name=obj.customer_name_snapshot,
      customer_email=obj.customer_email_snapshot,project=str(obj.project_id),project_title=obj.project_title_snapshot,
      property=str(obj.property_id),property_address=obj.property_address_snapshot,billing_address=obj.billing_address_snapshot,
      estimate=str(obj.estimate_id) if obj.estimate_id else None,contract=str(obj.contract_id) if obj.contract_id else None,
      invoice_date=str(obj.invoice_date),due_date=str(obj.due_date),payment_terms=obj.payment_terms,status=obj.status,
      display_status=f['display_status'],reference=obj.reference,notes=obj.notes,payment_instructions=obj.payment_instructions,
      subtotal=str(obj.subtotal),tax_total=str(obj.tax_total),discount=str(obj.discount),total=str(obj.total),
      paid=str(f['paid']),balance=str(f['balance']),created_at=obj.created_at,issued_at=obj.issued_at)
    if full:
        result['items']=[dict(id=str(x.pk),description=x.description,category=x.category,unit=x.unit,quantity=str(x.quantity),unit_price=str(x.unit_price),discount_percent=str(x.discount_percent),tax_percent=str(x.tax_percent),line_total=str(x.line_total)) for x in obj.items.all()]
        result['payments']=[payment_data(p) for p in obj.payments.all()]
        result['events']=[dict(action=e.action,detail=e.detail,at=e.created_at) for e in obj.events.all()[:30]]
    return result

@api_view(['GET'])
def options(request):
    m=member(request)
    projects=Project.objects.filter(organization=m.organization).select_related('customer','property','contract')
    out=[]
    for p in projects[:300]:
        name=f'{p.customer.first_name} {p.customer.last_name}'.strip()
        out.append(dict(id=str(p.pk),title=p.title,status=p.status,customer=str(p.customer_id),customer_name=name,
           customer_email=p.customer.email,property=str(p.property_id),address=p.property_address_snapshot or p.property.street,
           value=str(p.value),contract=str(p.contract_id) if p.contract_id else None))
    estimates=list(Estimate.objects.filter(organization=m.organization,status='approved').prefetch_related('items')[:250])
    contracts=list(Contract.objects.filter(organization=m.organization,status='signed').prefetch_related('items')[:250])
    estimates=[{'id':str(e.pk),'customer_id':str(e.customer_id),'property_id':str(e.property_id),'title':e.title,'total':str(e.total),
        'items':[{'description':x.description,'category':x.category,'unit':x.unit,'quantity':str(x.quantity),'unit_price':str(x.unit_price),'discount_percent':'0','tax_percent':'0'} for x in e.items.all()]} for e in estimates]
    contracts=[{'id':str(c.pk),'customer_id':str(c.customer_id),'property_id':str(c.property_id),'title':c.title,'amount':str(c.amount),
        'items':[{'description':x.description,'category':x.category,'unit':x.unit,'quantity':str(x.quantity),'unit_price':str(x.unit_price),'discount_percent':'0','tax_percent':'0'} for x in c.items.all()]} for c in contracts]
    return Response({'projects':out,'estimates':estimates,'contracts':contracts})

@api_view(['GET'])
def overview(request):
    m=member(request);qs=invoice_queryset(m.organization);rows=[invoice_data(x) for x in qs]
    posted=payment_queryset(m.organization).filter(reversed_at__isnull=True)
    billed=sum((Decimal(r['total']) for r in rows if r['status']=='issued'),Decimal('0'))
    outstanding=sum((Decimal(r['balance']) for r in rows if r['status']=='issued'),Decimal('0'))
    overdue=sum((Decimal(r['balance']) for r in rows if r['display_status']=='overdue'),Decimal('0'))
    aging={'current':Decimal(0),'31_60':Decimal(0),'61_90':Decimal(0),'over_90':Decimal(0)}
    for r in rows:
        if r['status']!='issued' or Decimal(r['balance'])==0:continue
        days=(date.today()-date.fromisoformat(r['due_date'])).days
        key='current' if days<=30 else ('31_60' if days<=60 else ('61_90' if days<=90 else 'over_90'))
        aging[key]+=Decimal(r['balance'])
    return Response({'stats':{'invoices':qs.count(),'billed':str(billed),'paid':str(posted.aggregate(s=Sum('amount'))['s'] or Decimal(0)),
        'outstanding':str(outstanding),'overdue':str(overdue)},'aging':{k:str(v) for k,v in aging.items()},
        'recent_payments':[payment_data(x) for x in posted[:8]],'invoices_by_status':{s:sum(1 for x in rows if x['display_status']==s) for s in ('draft','pending','partial','overdue','paid','void')}})

@api_view(['GET','POST'])
def invoices(request):
    m=member(request,'write' if request.method=='POST' else 'read')
    if request.method=='GET':
        qs=invoice_queryset(m.organization)
        status=request.query_params.get('status','').strip()
        if status:qs=qs.filter(status=status) if status in ('draft','issued','void') else qs
        return Response([invoice_data(x) for x in qs[:500]])
    obj=save_invoice(m.organization,request.user,request.data)
    return Response(invoice_data(obj,True),status=201)

@api_view(['GET','PATCH'])
def invoice_detail(request,pk):
    m=member(request,'write' if request.method=='PATCH' else 'read')
    obj=get_object_or_404(invoice_queryset(m.organization),pk=pk)
    if request.method=='GET':return Response(invoice_data(obj,True))
    # protect against lost updates by preserving the original project id
    if str(request.data.get('project',''))!=str(obj.project_id):raise ValidationError({'project':'Project must match the draft invoice.'})
    obj=save_invoice(m.organization,request.user,request.data,obj)
    return Response(invoice_data(obj,True))

@api_view(['POST'])
def invoice_status(request,pk):
    m=member(request,'write');obj=change_status(m.organization,request.user,pk,str(request.data.get('status','')))
    return Response(invoice_data(obj,True))

@api_view(['GET','POST'])
def payments(request):
    m=member(request,'write' if request.method=='POST' else 'read')
    if request.method=='GET':
        qs=payment_queryset(m.organization).prefetch_related('proofs')
        inv=request.query_params.get('invoice')
        if inv:qs=qs.filter(invoice_id=inv)
        return Response([payment_data(x) for x in qs[:500]])
    data=request.data
    p=post_payment(m.organization,request.user,data.get('invoice'),data.get('amount'),data.get('payment_date'),data.get('method'),data.get('reference',''),data.get('notes',''),data.get('idempotency_key'))
    return Response(payment_data(p),status=201)

@api_view(['POST'])
def payment_reverse(request,pk):
    m=member(request,'reverse');p=reverse_payment(m.organization,request.user,pk,request.data.get('reason',''))
    return Response(payment_data(p))

@api_view(['GET'])
def pdf(request,pk):
    m=member(request);obj=get_object_or_404(invoice_queryset(m.organization),pk=pk)
    if obj.status=='draft':raise ValidationError({'status':'Issue the invoice before downloading a final PDF.'})
    from io import BytesIO
    data=invoice_pdf(obj,m.organization,financials(obj))
    return FileResponse(BytesIO(data),as_attachment=True,filename=f'{obj.number}.pdf',content_type='application/pdf')

ALLOWED_TYPES={'application/pdf','image/jpeg','image/png','image/webp'}
@api_view(['GET','POST'])
@parser_classes([MultiPartParser,FormParser])
def payment_files(request):
    m=member(request,'write' if request.method=='POST' else 'read')
    if request.method=='GET':
        payment=get_object_or_404(payment_queryset(m.organization),pk=request.query_params.get('payment'))
        return Response([{'id':str(x.pk),'filename':x.filename,'content_type':x.content_type,'created_at':x.created_at} for x in payment.proofs.all()])
    payment=get_object_or_404(payment_queryset(m.organization),pk=request.data.get('payment'))
    if payment.reversed_at:raise ValidationError({'payment':'Cannot attach proof to reversed payment.'})
    item=request.FILES.get('file')
    if not item:raise ValidationError({'file':'Choose a document.'})
    if item.size>10*1024*1024:raise ValidationError({'file':'Maximum file size is 10 MB.'})
    import os
    from django.utils.text import get_valid_filename
    ext=os.path.splitext(item.name)[1].lower()
    if item.content_type not in ALLOWED_TYPES or ext not in ('.pdf','.jpg','.jpeg','.png','.webp'):
        raise ValidationError({'file':'Supported formats are PDF, JPEG, PNG and WebP.'})
    # Basic signature verification; browser-provided MIME alone is not trustworthy.
    signature=item.read(16);item.seek(0)
    valid=(ext=='.pdf' and signature.startswith(b'%PDF-')) or (ext in ('.jpg','.jpeg') and signature.startswith(b'\xff\xd8\xff')) or (ext=='.png' and signature.startswith(b'\x89PNG\r\n\x1a\n')) or (ext=='.webp' and signature[:4]==b'RIFF' and signature[8:12]==b'WEBP')
    if not valid:raise ValidationError({'file':'File content does not match its supported type.'})
    record=PaymentFile.objects.create(payment=payment,file=item,filename=get_valid_filename(os.path.basename(item.name))[:190],content_type=item.content_type,uploaded_by=request.user)
    event(payment.invoice,request.user,'payment.proof_uploaded',record.filename)
    return Response({'id':str(record.pk),'filename':record.filename,'content_type':record.content_type},status=201)

@api_view(['GET'])
def payment_file_download(request,pk):
    m=member(request);obj=get_object_or_404(PaymentFile.objects.select_related('payment__invoice'),pk=pk,payment__organization=m.organization)
    result=FileResponse(obj.file.open('rb'),content_type=obj.content_type)
    result['Content-Disposition']=f'attachment; filename="{obj.filename}"'
    result['Cache-Control']='private, no-store';result['X-Content-Type-Options']='nosniff'
    return result
