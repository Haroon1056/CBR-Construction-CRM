import io
from django.db import transaction
from django.http import FileResponse, HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.views.decorators.cache import never_cache
from rest_framework.decorators import api_view, parser_classes
from rest_framework.parsers import MultiPartParser
from rest_framework.response import Response
from rest_framework import status
from rest_framework.exceptions import PermissionDenied, ValidationError
from accounts.team_views import membership_for_request
from accounts.team_service import TeamInviteError
from rest_framework.exceptions import NotAuthenticated, APIException
from apps.customers.models import Customer, CustomerProperty
from .models import Inspection, InspectionPhoto, InspectionEvent
from .serializers import InspectionSerializer

READ_ROLES = {'owner','admin','sales_manager','project_manager','inspector'}
WRITE_ROLES = {'owner','admin','sales_manager','project_manager','inspector'}

def member(request, write=False):
    try:
        m=membership_for_request(request, manager=False)
    except TeamInviteError as exc:
        if exc.status==401: raise NotAuthenticated(str(exc))
        error=APIException(str(exc));error.status_code=exc.status;raise error
    if m.role not in (WRITE_ROLES if write else READ_ROLES): raise PermissionDenied('Role cannot access inspections.')
    if write and not request.user.email_verified: raise PermissionDenied('Verify your email before editing inspections.')
    return m

def scoped(m):
    qs=Inspection.objects.filter(organization_id=m.organization_id).select_related('customer__lead','property__source_lead','inspector__user').prefetch_related('photos')
    if m.role=='inspector': qs=qs.filter(inspector_id=m.id)
    return qs

def audit(obj,user,action): InspectionEvent.objects.create(inspection=obj, actor=user, action=action)

@api_view(['GET','POST'])
@never_cache
def collection(request):
    m=member(request,request.method=='POST')
    if request.method=='GET':
        qs=scoped(m)
        q=request.query_params.get('search','').strip()
        if q:
            from django.db.models import Q
            qs=qs.filter(Q(title__icontains=q)|Q(property__street__icontains=q)|Q(customer__first_name__icontains=q)|Q(customer__last_name__icontains=q))
        s=request.query_params.get('status','')
        if s: qs=qs.filter(status=s)
        condition=request.query_params.get('condition','')
        if condition: qs=qs.filter(condition=condition)
        try: page=max(1,int(request.query_params.get('page','1')))
        except ValueError: raise ValidationError({'page':'Invalid page.'})
        total=qs.count()
        rows=qs[(page-1)*20:page*20]
        stats={'total':scoped(m).count(),'completed':scoped(m).filter(status='completed').count(),'scheduled':scoped(m).filter(status='scheduled').count(),'needs_repair':scoped(m).filter(condition='needs_repair').count()}
        return Response({'results':InspectionSerializer(rows,many=True,context={'organization':m.organization}).data,'count':total,'page':page,'stats':stats})
    payload=InspectionSerializer(data=request.data,context={'organization':m.organization})
    payload.is_valid(raise_exception=True)
    if m.role=='inspector' and payload.validated_data.get('inspector')!=m: raise PermissionDenied('Inspectors can only create their own inspections.')
    with transaction.atomic():
        obj=payload.save(organization=m.organization,created_by=request.user)
        audit(obj,request.user,'created')
    return Response(InspectionSerializer(obj,context={'organization':m.organization}).data,status=201)

@api_view(['GET','PATCH'])
@never_cache
def detail(request,inspection_id):
    m=member(request,request.method=='PATCH')
    obj=get_object_or_404(scoped(m),pk=inspection_id)
    if request.method=='GET':
        result=InspectionSerializer(obj,context={'organization':m.organization}).data
        result['history']=[{'action':e.action,'at':e.created_at.isoformat()} for e in obj.events.all()[:50]]
        return Response(result)
    serializer=InspectionSerializer(obj,data=request.data,partial=True,context={'organization':m.organization})
    serializer.is_valid(raise_exception=True)
    if m.role=='inspector' and ('inspector' in serializer.validated_data and serializer.validated_data['inspector']!=m): raise PermissionDenied('Cannot reassign another inspector.')
    with transaction.atomic():
        updated=serializer.save()
        audit(updated,request.user,'updated')
    return Response(InspectionSerializer(updated,context={'organization':m.organization}).data)

@api_view(['GET'])
def options(request):
    m=member(request)
    customers=Customer.objects.filter(organization=m.organization).order_by('first_name')[:300]
    props=CustomerProperty.objects.filter(customer__organization=m.organization).select_related('source_lead')[:600]
    members=m.organization.memberships.filter(is_active=True).select_related('user')
    return Response({'customers':[{'id':str(c.id),'name':f'{c.first_name} {c.last_name}'} for c in customers], 'properties':[{'id':str(p.id),'customer_id':str(p.customer_id),'street':(p.source_lead.property_street if p.source_lead_id else p.street),'city':(p.source_lead.property_city if p.source_lead_id else p.city)} for p in props], 'members':[{'id':str(x.id),'name':x.user.get_full_name() or x.user.email,'role':x.role} for x in members]})

@api_view(['POST'])
@parser_classes([MultiPartParser])
def upload_photo(request,inspection_id):
    m=member(request,True)
    obj=get_object_or_404(scoped(m),pk=inspection_id)
    file=request.FILES.get('file')
    if not file or file.size>10*1024*1024: raise ValidationError({'file':'Provide a photo under 10 MB.'})
    from PIL import Image
    try:
        image=Image.open(file); image.verify()
        file.seek(0); image=Image.open(file)
        if image.format not in ('PNG','JPEG','WEBP') or image.width*image.height>24_000_000: raise ValueError()
    except (ValueError, OSError): raise ValidationError({'file':'Provide a valid JPEG, PNG or WebP image.'})
    if obj.photos.count()>=30: raise ValidationError({'file':'Maximum 30 inspection photos.'})
    p=InspectionPhoto.objects.create(inspection=obj,file=file,caption=str(request.data.get('caption',''))[:120])
    audit(obj,request.user,'photo_added')
    return Response({'id':str(p.id),'url':f'/api/inspections/{obj.id}/photos/{p.id}/'},status=201)

@api_view(['GET','DELETE'])
@never_cache
def photo(request,inspection_id,photo_id):
    m=member(request,request.method=='DELETE')
    obj=get_object_or_404(scoped(m),pk=inspection_id)
    p=get_object_or_404(obj.photos,pk=photo_id)
    if request.method=='DELETE':
        p.file.delete(save=False);p.delete();audit(obj,request.user,'photo_removed')
        return Response(status=204)
    response=FileResponse(p.file.open('rb'),content_type='application/octet-stream')
    response['Cache-Control']='private, no-store'
    response['X-Content-Type-Options']='nosniff'
    return response


@api_view(["GET"])
def report_pdf(request, inspection_id):
    m = member(request)
    obj = get_object_or_404(scoped(m), pk=inspection_id)

    from .report_layout import render_inspection_pdf

    buffer = render_inspection_pdf(obj)

    response = FileResponse(
        buffer,
        as_attachment=True,
        filename=f"CBR-Inspection-{str(obj.id)[:8].upper()}.pdf",
        content_type="application/pdf",
    )
    response["Cache-Control"] = "private, no-store"
    response["X-Content-Type-Options"] = "nosniff"

    return response

