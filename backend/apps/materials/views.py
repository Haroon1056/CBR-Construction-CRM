"""Module 12 REST endpoints; all lookups are organization filtered."""
from decimal import Decimal,InvalidOperation
from django.db import transaction,IntegrityError
from django.db.models import F,Sum
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.http import FileResponse
from .report_pdf import order_pdf
from rest_framework.decorators import api_view,parser_classes
from rest_framework.parsers import MultiPartParser,FormParser
from rest_framework.exceptions import APIException,NotAuthenticated,PermissionDenied,ValidationError
from rest_framework.response import Response
from accounts.models import Organization
from accounts.team_views import membership_for_request
from accounts.team_service import TeamInviteError
from apps.projects.models import Project
from .models import Supplier,Material,PurchaseOrder,StockMovement,MaterialFile,ProcurementEvent
from .serializers import SupplierSerializer,MaterialSerializer,PurchaseOrderSerializer,MovementSerializer,FileSerializer
from .services import event,transition,receive,change_stock,use_for_project

READ={'owner','admin','sales_manager','sales_rep','project_manager','accountant','crew','inspector'}
WRITE={'owner','admin','sales_manager','project_manager'}
APPROVE={'owner','admin','project_manager'}

def membership(request,write=False,approve=False):
    try:m=membership_for_request(request,manager=False)
    except TeamInviteError as exc:
        if exc.status==401:raise NotAuthenticated(str(exc))
        e=APIException(str(exc));e.status_code=exc.status;raise e
    roles=APPROVE if approve else (WRITE if write else READ)
    if m.role not in roles:raise PermissionDenied('You do not have permission for this procurement action.')
    if (write or approve) and not request.user.email_verified:raise PermissionDenied('Verify your email before changing procurement data.')
    return m

def list_supplier(org):return Supplier.objects.filter(organization=org)
def list_material(org):return Material.objects.filter(organization=org).select_related('supplier')
def list_order(org):return PurchaseOrder.objects.filter(organization=org).select_related('supplier','project').prefetch_related('items__material')
def money(v):return str(Decimal(v).quantize(Decimal('.01')))

@api_view(['GET'])
def overview(request):
    m=membership(request);materials=list_material(m.organization);orders=list_order(m.organization)
    low=materials.filter(track_inventory=True,reorder_level__gt=0,qty_on_hand__lte=F('reorder_level'),active=True)
    recent=StockMovement.objects.filter(organization=m.organization).select_related('material','project')[:20]
    return Response({'stats':{'materials':materials.filter(active=True).count(),'suppliers':list_supplier(m.organization).filter(active=True).count(),
        'inventory_value':money(sum((x.qty_on_hand*x.unit_cost for x in materials if x.track_inventory),Decimal('0'))),
        'low_stock':low.count(),'open_orders':orders.filter(status__in=['submitted','approved','ordered','part_received']).count(),
        'pending_deliveries':orders.filter(status__in=['ordered','part_received']).count()},
        'low_stock':MaterialSerializer(low[:15],many=True,context={'organization':m.organization}).data,
        'recent_orders':PurchaseOrderSerializer(orders[:8],many=True,context={'organization':m.organization}).data,
        'recent_movements':MovementSerializer(recent,many=True).data,
        'events':[{'action':e.action,'detail':e.detail,'at':e.created_at} for e in ProcurementEvent.objects.filter(organization=m.organization)[:12]]})

@api_view(['GET','POST'])
def suppliers(request):
    m=membership(request,request.method=='POST')
    if request.method=='GET':return Response(SupplierSerializer(list_supplier(m.organization),many=True).data)
    s=SupplierSerializer(data=request.data,context={'organization':m.organization});s.is_valid(raise_exception=True)
    with transaction.atomic():
        obj=s.save(organization=m.organization);event(m.organization,request.user,'supplier.created',obj.name)
    return Response(SupplierSerializer(obj).data,status=201)

@api_view(['GET','PATCH'])
def supplier_detail(request,pk):
    m=membership(request,request.method=='PATCH');obj=get_object_or_404(list_supplier(m.organization),pk=pk)
    if request.method=='GET':return Response(SupplierSerializer(obj).data)
    s=SupplierSerializer(obj,data=request.data,partial=True,context={'organization':m.organization});s.is_valid(raise_exception=True)
    with transaction.atomic():obj=s.save();event(m.organization,request.user,'supplier.updated',obj.name)
    return Response(SupplierSerializer(obj).data)

@api_view(['GET','POST'])
def materials(request):
    m=membership(request,request.method=='POST')
    if request.method=='GET':
        qs=list_material(m.organization)
        q=request.query_params.get('q','').strip()
        if q:qs=qs.filter(name__icontains=q)|qs.filter(sku__icontains=q)
        return Response(MaterialSerializer(qs.distinct()[:400],many=True,context={'organization':m.organization}).data)
    s=MaterialSerializer(data=request.data,context={'organization':m.organization});s.is_valid(raise_exception=True)
    with transaction.atomic():
        obj=s.save(organization=m.organization);event(m.organization,request.user,'material.created',obj.sku)
    return Response(MaterialSerializer(obj,context={'organization':m.organization}).data,status=201)

@api_view(['GET','PATCH'])
def material_detail(request,pk):
    m=membership(request,request.method=='PATCH');obj=get_object_or_404(list_material(m.organization),pk=pk)
    if request.method=='GET':return Response(MaterialSerializer(obj,context={'organization':m.organization}).data)
    s=MaterialSerializer(obj,data=request.data,partial=True,context={'organization':m.organization});s.is_valid(raise_exception=True)
    with transaction.atomic():obj=s.save();event(m.organization,request.user,'material.updated',obj.sku)
    return Response(MaterialSerializer(obj,context={'organization':m.organization}).data)

@api_view(['GET'])
def movements(request):
    m=membership(request);qs=StockMovement.objects.filter(organization=m.organization).select_related('material','project')
    material=request.query_params.get('material');project=request.query_params.get('project')
    if material:qs=qs.filter(material_id=material)
    if project:qs=qs.filter(project_id=project)
    return Response(MovementSerializer(qs[:300],many=True).data)

@api_view(['POST'])
def adjust_stock(request):
    m=membership(request,True)
    mid=request.data.get('material');raw=request.data.get('quantity')
    try:qty=Decimal(str(raw))
    except (InvalidOperation,TypeError):raise ValidationError({'quantity':'Enter a valid signed quantity.'})
    if not mid:raise ValidationError({'material':'Select a material.'})
    obj=get_object_or_404(list_material(m.organization),pk=mid)
    if not request.data.get('reason','').strip():raise ValidationError({'reason':'Adjustment reason is required.'})
    movement=change_stock(m.organization,request.user,obj.pk,qty,'adjustment',notes=request.data['reason'])
    return Response(MovementSerializer(movement).data,status=201)

@api_view(['POST'])
def opening_stock(request):
    m=membership(request,True);mid=request.data.get('material')
    if not mid:raise ValidationError({'material':'Select a material.'})
    with transaction.atomic():
        obj=get_object_or_404(Material.objects.select_for_update().filter(organization=m.organization),pk=mid)
        if StockMovement.objects.filter(material=obj).exists() or obj.qty_on_hand!=0:raise ValidationError({'quantity':'Opening balance can only be entered once, before any stock movement.'})
        try:qty=Decimal(str(request.data.get('quantity')))
        except (InvalidOperation,TypeError):raise ValidationError({'quantity':'Enter a valid quantity.'})
        if qty<=0:raise ValidationError({'quantity':'Opening stock must be greater than zero.'})
        movement=change_stock(m.organization,request.user,mid,qty,'opening',notes='Opening inventory balance')
    return Response(MovementSerializer(movement).data,status=201)

@api_view(['POST'])
def issue_project(request):
    m=membership(request,True);mid=request.data.get('material');pid=request.data.get('project')
    material=get_object_or_404(list_material(m.organization),pk=mid)
    project=get_object_or_404(Project.objects.filter(organization=m.organization),pk=pid)
    if project.status=='cancelled':raise ValidationError({'project':'Cannot issue materials to a cancelled project.'})
    if not material.active:raise ValidationError({'material':'Cannot issue an inactive material.'})
    try:qty=Decimal(str(request.data.get('quantity')))
    except (InvalidOperation,TypeError):raise ValidationError({'quantity':'Enter a positive quantity.'})
    result=use_for_project(m.organization,request.user,material.pk,project,qty,request.data.get('notes',''))
    return Response(MovementSerializer(result).data,status=201)

@api_view(['GET','POST'])
def orders(request):
    m=membership(request,request.method=='POST')
    if request.method=='GET':return Response(PurchaseOrderSerializer(list_order(m.organization)[:250],many=True,context={'organization':m.organization}).data)
    s=PurchaseOrderSerializer(data=request.data,context={'organization':m.organization});s.is_valid(raise_exception=True)
    with transaction.atomic():
        Organization.objects.select_for_update().get(pk=m.organization_id)
        # No repeat order numbers when requests are concurrent within the organization.
        numbers=[int(n[3:]) for n in PurchaseOrder.objects.filter(organization=m.organization,number__startswith='PO-').values_list('number',flat=True) if n[3:].isdigit()]
        number=f'PO-{max(numbers,default=1000)+1}'
        obj=s.save(organization=m.organization,created_by=request.user,number=number)
        event(m.organization,request.user,'order.created',number)
    return Response(PurchaseOrderSerializer(obj,context={'organization':m.organization}).data,status=201)

@api_view(['GET','PATCH'])
def order_detail(request,pk):
    m=membership(request,request.method=='PATCH');obj=get_object_or_404(list_order(m.organization),pk=pk)
    if request.method=='GET':return Response(PurchaseOrderSerializer(obj,context={'organization':m.organization}).data)
    if obj.status!='draft':raise ValidationError({'status':'Only Draft orders may be edited. Return a pending approval order to Draft first.'})
    s=PurchaseOrderSerializer(obj,data=request.data,partial=True,context={'organization':m.organization});s.is_valid(raise_exception=True)
    with transaction.atomic():
        PurchaseOrder.objects.select_for_update().get(pk=obj.pk,organization=m.organization,status='draft')
        obj=s.save();event(m.organization,request.user,'order.updated',obj.number)
    return Response(PurchaseOrderSerializer(obj,context={'organization':m.organization}).data)

@api_view(['POST'])
def order_status(request,pk):
    target=request.data.get('status');m=membership(request,write=True,approve=target in ('approved','ordered'))
    obj=get_object_or_404(list_order(m.organization),pk=pk)
    obj=transition(m.organization,request.user,obj.id,target)
    return Response(PurchaseOrderSerializer(obj,context={'organization':m.organization}).data)

@api_view(['POST'])
def order_receive(request,pk):
    m=membership(request,True);obj=get_object_or_404(list_order(m.organization),pk=pk)
    result=receive(m.organization,request.user,obj.pk,request.data.get('items',[]),request.data.get('reference',''))
    return Response(PurchaseOrderSerializer(result,context={'organization':m.organization}).data)

@api_view(['GET'])
def projects(request):
    m=membership(request)
    qs=Project.objects.filter(organization=m.organization).exclude(status='cancelled').order_by('-created_at')[:250]
    return Response([{'id':str(x.id),'number':f'PRJ-{str(x.id)[:6].upper()}','title':x.title,'status':x.status} for x in qs])

@api_view(['GET','POST'])
@parser_classes([MultiPartParser,FormParser])
def files(request):
    m=membership(request,request.method=='POST')
    if request.method=='GET':
        qs=MaterialFile.objects.filter(organization=m.organization)
        for key in ('supplier','material','order'):
            if request.query_params.get(key):qs=qs.filter(**{key+'_id':request.query_params[key]})
        return Response(FileSerializer(qs.order_by('-created_at')[:100],many=True).data)
    relations={key:request.data.get(key) for key in ('supplier','material','order') if request.data.get(key)}
    if len(relations)!=1:raise ValidationError({'detail':'Attach to exactly one supplier, material or order.'})
    key,pk=next(iter(relations.items()))
    model={'supplier':Supplier,'material':Material,'order':PurchaseOrder}[key]
    parent=get_object_or_404(model.objects.filter(organization=m.organization),pk=pk)
    f=request.FILES.get('file')
    if not f:raise ValidationError({'file':'Select a file.'})
    if f.size>10*1024*1024:raise ValidationError({'file':'Maximum file size is 10 MB.'})
    allowed={'application/pdf','image/jpeg','image/png','text/plain','application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'}
    if f.content_type not in allowed:raise ValidationError({'file':'Only PDF, JPEG, PNG, TXT and XLSX are allowed.'})
    obj=MaterialFile.objects.create(organization=m.organization,filename=f.name[:200],content_type=f.content_type,file=f,uploaded_by=request.user,**{key:parent})
    event(m.organization,request.user,'file.uploaded',f.name)
    return Response(FileSerializer(obj).data,status=201)

@api_view(['GET','DELETE'])
def file_detail(request,pk):
    m=membership(request,request.method=='DELETE')
    obj=get_object_or_404(MaterialFile.objects.filter(organization=m.organization),pk=pk)
    if request.method=='DELETE':
        name=obj.file.name;obj.delete();obj.file.storage.delete(name);event(m.organization,request.user,'file.removed',obj.filename)
        return Response(status=204)
    response=FileResponse(obj.file.open('rb'),content_type=obj.content_type,as_attachment=True,filename=obj.filename)
    response['Cache-Control']='private, no-store'
    response['X-Content-Type-Options']='nosniff'
    return response

@api_view(['GET'])
def order_pdf_download(request,pk):
    m=membership(request)
    obj=get_object_or_404(list_order(m.organization),pk=pk)
    response=FileResponse(order_pdf(obj),content_type='application/pdf',as_attachment=True,filename=f'{obj.number}.pdf')
    response['Cache-Control']='private, no-store'
    response['X-Content-Type-Options']='nosniff'
    return response
