"""Projects API: real operational records, workspace isolation, auditable changes."""
from datetime import date
from uuid import UUID
from decimal import Decimal
from django.db import transaction
from django.db.models import Q, Sum
from django.http import FileResponse
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.views.decorators.cache import never_cache
from rest_framework.decorators import api_view, parser_classes
from rest_framework.parsers import MultiPartParser, FormParser
from rest_framework.exceptions import APIException, NotAuthenticated, PermissionDenied, ValidationError
from rest_framework.response import Response
from accounts.team_views import membership_for_request
from accounts.team_service import TeamInviteError
from accounts.models import Membership
from apps.contracts.models import Contract
from apps.customers.models import Customer, CustomerProperty
from .models import Project, ProjectTask, ProjectExpense, ProjectMaterial, ProjectPhoto, ProjectUpdate, ProjectEvent, ProjectDocument
from .serializers import ProjectSerializer, TaskSerializer, ExpenseSerializer, MaterialSerializer, PhotoSerializer, UpdateSerializer, DocumentSerializer

READ={'owner','admin','sales_manager','sales_rep','project_manager','accountant','crew'}
WRITE={'owner','admin','sales_manager','sales_rep','project_manager'}
MANAGER={'owner','admin','sales_manager','project_manager'}

def membership(request,write=False):
    try: m=membership_for_request(request,manager=False)
    except TeamInviteError as exc:
        if exc.status == 401: raise NotAuthenticated(str(exc))
        err=APIException(str(exc));err.status_code=exc.status;raise err
    if m.role not in (WRITE if write else READ): raise PermissionDenied('Your role cannot access projects.')
    if write and not request.user.email_verified: raise PermissionDenied('Verify email before changing projects.')
    return m

def scoped(m):
    qs=Project.objects.filter(organization_id=m.organization_id).select_related(
        'customer__lead','property__source_lead','contract','assigned_to__user'
    ).prefetch_related('tasks','materials','expenses','photos','documents','updates','crew__user')
    if m.role=='sales_rep': qs=qs.filter(Q(assigned_to=m)|Q(created_by=m.user))
    if m.role=='crew': qs=qs.filter(crew=m)
    return qs

def audit(obj,request,action,detail=''):
    ProjectEvent.objects.create(project=obj,actor=request.user,action=action,detail=detail[:240])

def project_for(request,project_id,write=False):
    m=membership(request,write)
    obj=get_object_or_404(scoped(m),pk=project_id)
    return m,obj

def ensure_open(obj):
    if obj.status in ('completed','cancelled'): raise ValidationError({'detail':'Completed or cancelled projects are read-only.'})

@api_view(['GET','POST'])
@never_cache
def collection(request):
    m=membership(request,request.method=='POST')
    if request.method=='GET':
        qs=scoped(m)
        search=request.query_params.get('search','').strip()
        status=request.query_params.get('status','').strip()
        project_type=request.query_params.get('project_type','').strip()
        crew_id=request.query_params.get('crew','').strip()
        date_from=request.query_params.get('date_from','').strip()
        date_to=request.query_params.get('date_to','').strip()
        try: page=int(request.query_params.get('page',1))
        except (TypeError,ValueError): raise ValidationError({'page':'Invalid page.'})
        if page<1 or page>100000: raise ValidationError({'page':'Invalid page.'})
        if len(search)>120: raise ValidationError({'search':'Maximum 120 characters.'})
        if search: qs=qs.filter(Q(title__icontains=search)|Q(customer_name_snapshot__icontains=search)|Q(property_address_snapshot__icontains=search))
        if status:
            if status not in dict(Project.STATUSES): raise ValidationError({'status':'Invalid status.'})
            qs=qs.filter(status=status)
        if project_type:
            if project_type not in dict(Project.TYPES): raise ValidationError({'project_type':'Invalid project type.'})
            qs=qs.filter(project_type=project_type)
        if crew_id:
            try: UUID(crew_id)
            except (ValueError,TypeError): raise ValidationError({'crew':'Invalid crew member.'})
            qs=qs.filter(crew__id=crew_id,crew__organization=m.organization)
        for key,value in (('date_from',date_from),('date_to',date_to)):
            if value:
                try: date.fromisoformat(value)
                except ValueError: raise ValidationError({key:'Use YYYY-MM-DD.'})
        if date_from: qs=qs.filter(start_date__gte=date_from)
        if date_to: qs=qs.filter(end_date__lte=date_to)
        qs=qs.distinct()
        base=scoped(m)
        stats={'total':base.count(),'scheduled':base.filter(status='scheduled').count(),
               'in_progress':base.filter(status='in_progress').count(),'on_hold':base.filter(status='on_hold').count(),
               'completed':base.filter(status='completed').count(),'cancelled':base.filter(status='cancelled').count(),
               'total_value':str(base.exclude(status='cancelled').aggregate(total=Sum('value'))['total'] or Decimal('0'))}
        return Response({'results':ProjectSerializer(qs[(page-1)*20:page*20],many=True).data,
                         'count':qs.count(),'page':page,'stats':stats})
    s=ProjectSerializer(data=request.data,context={'organization':m.organization})
    s.is_valid(raise_exception=True)
    if m.role=='sales_rep' and s.validated_data.get('assigned_to') not in (None,m):
        raise PermissionDenied('Sales reps may only assign projects to themselves.')
    if m.role=='sales_rep' and s.validated_data.get('contract'):
        con=s.validated_data['contract']
        if con.assigned_to_id != m.id and con.created_by_id != m.user_id:
            raise PermissionDenied('Sales reps may only convert their own contracts.')
    with transaction.atomic():
        linked=s.validated_data.get('contract')
        if linked:
            Contract.objects.select_for_update().get(pk=linked.pk)
            if Project.objects.filter(contract_id=linked.pk).exists():
                raise ValidationError({'contract':'This signed contract already has a project.'})
        obj=s.save(organization=m.organization,created_by=request.user)
        # A real starting checklist (not completed work or fabricated progress).
        if obj.project_type in ('replacement','installation'):
            defaults=('Site preparation & protection','Remove existing roof (if applicable)',
                      'Inspect/repair decking','Install underlayment','Install flashing & roofing',
                      'Ventilation and finishing','Cleanup & debris removal','Final inspection & handover')
            ProjectTask.objects.bulk_create([ProjectTask(project=obj,title=name,sort_order=i) for i,name in enumerate(defaults)])
        if obj.contract_id:
            # A planned bill of materials only; does not order stock or record an expense.
            ProjectMaterial.objects.bulk_create([
                ProjectMaterial(project=obj,name=i.description,quantity=i.quantity,
                    unit=i.unit,unit_price=i.unit_price,status='planned')
                for i in obj.contract.items.all() if i.category == 'materials'
            ])
        audit(obj,request,'created','Linked to signed contract' if obj.contract_id else 'Manual project')
    return Response(ProjectSerializer(obj).data,status=201)

@api_view(['GET','PATCH'])
@never_cache
def detail(request,project_id):
    m,obj=project_for(request,project_id,request.method=='PATCH')
    if request.method=='GET':return Response(ProjectSerializer(obj,context={'include_history':True}).data)
    s=ProjectSerializer(obj,data=request.data,partial=True,context={'organization':m.organization})
    s.is_valid(raise_exception=True)
    if m.role=='sales_rep' and s.validated_data.get('assigned_to',obj.assigned_to) not in (None,m):
        raise PermissionDenied('Sales reps may only assign projects to themselves.')
    with transaction.atomic():
        obj=s.save();audit(obj,request,'updated')
    return Response(ProjectSerializer(obj,context={'include_history':True}).data)

@api_view(['GET'])
@never_cache
def options(request):
    m=membership(request,True)
    customers=Customer.objects.filter(organization=m.organization).select_related('lead').order_by('first_name')[:300]
    properties=CustomerProperty.objects.filter(customer__organization=m.organization).select_related('source_lead')[:600]
    eligible=Contract.objects.filter(organization=m.organization,status='signed',project__isnull=True)
    if m.role=='sales_rep': eligible=eligible.filter(Q(assigned_to=m)|Q(created_by=m.user))
    contracts=eligible.order_by('-created_at')[:200]
    members=Membership.objects.filter(organization=m.organization,is_active=True).select_related('user').order_by('user__first_name')
    return Response({'customers':[{'id':str(c.id),'name':f'{(c.lead or c).first_name} {(c.lead or c).last_name}'.strip()} for c in customers],
      'properties':[{'id':str(p.id),'customer_id':str(p.customer_id),
        'street':p.source_lead.property_street if p.source_lead_id else p.street,
        'city':p.source_lead.property_city if p.source_lead_id else p.city} for p in properties],
      'contracts':[{'id':str(c.id),'number':'CON-'+str(c.id)[:6].upper(),'title':c.title,
        'customer':str(c.customer_id),'property':str(c.property_id),'value':str(c.amount),
        'start_date':c.start_date.isoformat() if c.start_date else None,
        'end_date':c.end_date.isoformat() if c.end_date else None} for c in contracts],
      'members':[{'id':str(x.id),'name':x.user.get_full_name() or x.user.email,'role':x.role} for x in members],
      'today':timezone.localdate().isoformat()})

@api_view(['POST'])
@never_cache
def status(request,project_id):
    m=membership(request,True)
    value=request.data.get('status')
    if value not in dict(Project.STATUSES): raise ValidationError({'status':'Unknown status.'})
    if value=='cancelled' and m.role not in MANAGER: raise PermissionDenied('Manager required to cancel.')
    if value=='completed' and m.role not in MANAGER: raise PermissionDenied('Manager required to complete.')
    with transaction.atomic():
        obj=get_object_or_404(scoped(m).select_for_update(of=('self',)),pk=project_id)
        ensure_open(obj)
        if value == obj.status: return Response(ProjectSerializer(obj).data)
        if value=='completed':
            total=obj.tasks.count()
            if not total or obj.tasks.exclude(status='completed').exists():
                raise ValidationError({'status':'Complete all project tasks before closing the project.'})
            obj.completed_at=timezone.now()
        if value=='cancelled':obj.cancelled_at=timezone.now()
        obj.status=value
        obj.save(update_fields=['status','completed_at','cancelled_at','updated_at'])
        audit(obj,request,'status_changed',value)
    return Response(ProjectSerializer(obj,context={'include_history':True}).data)

@api_view(['GET','POST'])
@never_cache
def tasks(request,project_id):
    m,obj=project_for(request,project_id,request.method=='POST')
    if request.method=='GET':return Response(TaskSerializer(obj.tasks.all(),many=True).data)
    ensure_open(obj)
    s=TaskSerializer(data=request.data,context={'organization':m.organization})
    s.is_valid(raise_exception=True)
    with transaction.atomic():
        item=s.save(project=obj)
        audit(obj,request,'task_added',item.title)
    return Response(TaskSerializer(item).data,status=201)

@api_view(['PATCH','DELETE'])
@never_cache
def task_detail(request,project_id,item_id):
    m,obj=project_for(request,project_id,True)
    ensure_open(obj)
    item=get_object_or_404(obj.tasks,pk=item_id)
    if request.method=='DELETE':
        name=item.title
        with transaction.atomic():item.delete();audit(obj,request,'task_removed',name)
        return Response(status=204)
    s=TaskSerializer(item,data=request.data,partial=True,context={'organization':m.organization})
    s.is_valid(raise_exception=True)
    with transaction.atomic():
        updated=s.save()
        updated.completed_at=timezone.now() if updated.status=='completed' else None
        updated.save(update_fields=['completed_at'])
        audit(obj,request,'task_updated',f'{updated.title}: {updated.status}')
    return Response(TaskSerializer(updated).data)

@api_view(['GET','POST'])
@never_cache
def expenses(request,project_id):
    m,obj=project_for(request,project_id,request.method=='POST')
    if request.method=='GET':return Response(ExpenseSerializer(obj.expenses.all(),many=True).data)
    ensure_open(obj)
    s=ExpenseSerializer(data=request.data);s.is_valid(raise_exception=True)
    with transaction.atomic():
        item=s.save(project=obj,created_by=request.user)
        audit(obj,request,'expense_added',f'{item.category}: {item.amount}')
    return Response(ExpenseSerializer(item).data,status=201)

@api_view(['DELETE'])
@never_cache
def expense_detail(request,project_id,item_id):
    m,obj=project_for(request,project_id,True);ensure_open(obj)
    item=get_object_or_404(obj.expenses,pk=item_id)
    with transaction.atomic():
        item.delete();audit(obj,request,'expense_removed')
    return Response(status=204)

@api_view(['GET','POST'])
@never_cache
def materials(request,project_id):
    m,obj=project_for(request,project_id,request.method=='POST')
    if request.method=='GET':return Response(MaterialSerializer(obj.materials.all(),many=True).data)
    ensure_open(obj)
    s=MaterialSerializer(data=request.data);s.is_valid(raise_exception=True)
    with transaction.atomic():
        item=s.save(project=obj);audit(obj,request,'material_added',item.name)
    return Response(MaterialSerializer(item).data,status=201)

@api_view(['PATCH','DELETE'])
@never_cache
def material_detail(request,project_id,item_id):
    m,obj=project_for(request,project_id,True);ensure_open(obj)
    item=get_object_or_404(obj.materials,pk=item_id)
    if request.method=='DELETE':
        with transaction.atomic():item.delete();audit(obj,request,'material_removed')
        return Response(status=204)
    s=MaterialSerializer(item,data=request.data,partial=True);s.is_valid(raise_exception=True)
    with transaction.atomic():
        item=s.save();audit(obj,request,'material_updated',f'{item.name}: {item.status}')
    return Response(MaterialSerializer(item).data)

@api_view(['GET','POST'])
@never_cache
def crew(request,project_id):
    m,obj=project_for(request,project_id,request.method=='POST')
    if request.method=='GET':return Response(ProjectSerializer(obj).data['crew_members'])
    ensure_open(obj)
    if m.role not in MANAGER: raise PermissionDenied('Manager required to assign crew.')
    ids=request.data.get('members')
    if not isinstance(ids,list) or len(ids)>50 or len(ids)!=len(set(map(str,ids))):
        raise ValidationError({'members':'Provide up to 50 distinct member IDs.'})
    from uuid import UUID
    try: normalized=[UUID(str(value)) for value in ids]
    except (ValueError,TypeError,AttributeError):
        raise ValidationError({'members':'Invalid membership ID.'})
    members=list(Membership.objects.filter(organization=m.organization,is_active=True,id__in=normalized))
    if len(members)!=len(ids):raise ValidationError({'members':'All crew members must belong to your workspace.'})
    with transaction.atomic():
        obj.crew.set(members);audit(obj,request,'crew_updated',f'{len(members)} assigned')
    return Response(ProjectSerializer(obj).data['crew_members'])

@api_view(['GET','POST'])
@never_cache
def updates(request,project_id):
    m,obj=project_for(request,project_id,request.method=='POST')
    if request.method=='GET':return Response(UpdateSerializer(obj.updates.all(),many=True).data)
    ensure_open(obj)
    s=UpdateSerializer(data=request.data);s.is_valid(raise_exception=True)
    with transaction.atomic():
        item=s.save(project=obj,created_by=request.user)
        audit(obj,request,'update_added',item.message[:120])
    return Response(UpdateSerializer(item).data,status=201)

@api_view(['GET','POST'])
@parser_classes([MultiPartParser,FormParser])
@never_cache
def photos(request,project_id):
    m,obj=project_for(request,project_id,request.method=='POST')
    if request.method=='GET':return Response(PhotoSerializer(obj.photos.all(),many=True).data)
    ensure_open(obj)
    f=request.FILES.get('file')
    if not f or not (0<f.size<=8*1024*1024) or f.content_type not in ('image/jpeg','image/png','image/webp'):
        raise ValidationError({'file':'Choose a JPG, PNG or WebP image up to 8 MB.'})
    stage=request.data.get('stage','during')
    if stage not in dict(ProjectPhoto.STAGES):raise ValidationError({'stage':'Invalid stage.'})
    from PIL import Image, UnidentifiedImageError
    try:
        image=Image.open(f);image.verify()
        if image.format not in ('JPEG','PNG','WEBP'):raise ValueError()
        f.seek(0)
    except (UnidentifiedImageError,ValueError, OSError):
        raise ValidationError({'file':'Invalid image data.'})
    item=ProjectPhoto.objects.create(project=obj,photo=f,stage=stage,
                 caption=str(request.data.get('caption',''))[:220],created_by=request.user)
    audit(obj,request,'photo_added',stage)
    return Response(PhotoSerializer(item).data,status=201)

@api_view(['GET','DELETE'])
@never_cache
def photo_detail(request,project_id,item_id):
    m,obj=project_for(request,project_id,request.method=='DELETE')
    item=get_object_or_404(obj.photos,pk=item_id)
    if request.method=='GET':
        item.photo.open('rb')
        resp=FileResponse(item.photo,content_type='image/jpeg' if item.photo.name.lower().endswith(('.jpg','.jpeg')) else ('image/png' if item.photo.name.lower().endswith('.png') else 'image/webp'))
        resp['Cache-Control']='private, no-store';resp['X-Content-Type-Options']='nosniff'
        return resp
    ensure_open(obj)
    # Delete database row first; file deletion is deferred until transaction commit.
    name=item.photo.name
    with transaction.atomic():
        item.delete();audit(obj,request,'photo_removed')
        transaction.on_commit(lambda: ProjectPhoto._meta.get_field('photo').storage.delete(name))
    return Response(status=204)

@api_view(['GET','POST'])
@parser_classes([MultiPartParser,FormParser])
@never_cache
def documents(request,project_id):
    m,obj=project_for(request,project_id,request.method=='POST')
    if request.method=='GET': return Response(DocumentSerializer(obj.documents.all(),many=True).data)
    ensure_open(obj)
    f=request.FILES.get('file')
    if not f or not (0<f.size<=10*1024*1024) or f.content_type not in ('application/pdf','image/jpeg','image/png'):
        raise ValidationError({'file':'Attach a PDF, JPG or PNG up to 10 MB.'})
    # Prevent masquerading an arbitrary binary as a PDF or image.
    if f.content_type=='application/pdf':
        header=f.read(5);f.seek(0)
        if header!=b'%PDF-':raise ValidationError({'file':'Invalid PDF document.'})
    else:
        from PIL import Image, UnidentifiedImageError
        try:
            img=Image.open(f);img.verify();
            if img.format not in ('JPEG','PNG'):raise ValueError()
            f.seek(0)
        except (UnidentifiedImageError,ValueError,OSError):
            raise ValidationError({'file':'Invalid image document.'})
    item=ProjectDocument.objects.create(project=obj,file=f,filename=f.name[:180],uploaded_by=request.user)
    audit(obj,request,'document_added',item.filename)
    return Response(DocumentSerializer(item).data,status=201)

@api_view(['GET','DELETE'])
@never_cache
def document_detail(request,project_id,item_id):
    m,obj=project_for(request,project_id,request.method=='DELETE')
    item=get_object_or_404(obj.documents,pk=item_id)
    if request.method=='GET':
        item.file.open('rb')
        resp=FileResponse(item.file,as_attachment=True,filename=item.filename)
        resp['Cache-Control']='private, no-store'
        resp['X-Content-Type-Options']='nosniff'
        return resp
    ensure_open(obj)
    name=item.filename
    path=item.file.name
    with transaction.atomic():
        item.delete();audit(obj,request,'document_removed',name)
        transaction.on_commit(lambda: ProjectDocument._meta.get_field('file').storage.delete(path))
    return Response(status=204)
