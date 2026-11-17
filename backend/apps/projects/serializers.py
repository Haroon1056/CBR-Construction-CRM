"""Project validation; never accept client-supplied org, identity or completion snapshots."""
from decimal import Decimal
from django.db.models import Sum
from django.utils import timezone
from rest_framework import serializers
from apps.customers.models import Customer, CustomerProperty
from apps.contracts.models import Contract
from accounts.models import Membership
from .models import Project, ProjectTask, ProjectExpense, ProjectMaterial, ProjectPhoto, ProjectUpdate, ProjectDocument

class TaskSerializer(serializers.ModelSerializer):
    assigned_name = serializers.SerializerMethodField()
    class Meta:
        model = ProjectTask
        fields = ('id','title','status','assigned_to','assigned_name','due_date','sort_order','completed_at')
        read_only_fields = ('id','completed_at','assigned_name')
    def get_assigned_name(self,obj):
        return (obj.assigned_to.user.get_full_name() or obj.assigned_to.user.email) if obj.assigned_to_id else ''
    def validate_assigned_to(self,value):
        if value and value.organization_id != self.context['organization'].id:
            raise serializers.ValidationError('Team member belongs to a different organization.')
        return value
    def validate(self,attrs):
        if self.instance and self.instance.project.status in ('completed','cancelled'):
            raise serializers.ValidationError('Closed projects cannot be changed.')
        return attrs

class ExpenseSerializer(serializers.ModelSerializer):
    class Meta:
        model = ProjectExpense
        fields = ('id','category','amount','expense_date','notes','created_at')
        read_only_fields = ('id','created_at')
    def validate_amount(self,value):
        if value <= 0: raise serializers.ValidationError('Expense amount must be positive.')
        return value

class MaterialSerializer(serializers.ModelSerializer):
    total = serializers.SerializerMethodField()
    class Meta:
        model = ProjectMaterial
        fields = ('id','name','quantity','unit','unit_price','status','notes','total')
        read_only_fields = ('id','total')
    def get_total(self,obj): return str(obj.quantity * obj.unit_price)
    def validate(self,attrs):
        quantity=attrs.get('quantity',getattr(self.instance,'quantity',None))
        price=attrs.get('unit_price',getattr(self.instance,'unit_price',None))
        if quantity is not None and quantity <= 0: raise serializers.ValidationError({'quantity':'Must be positive.'})
        if price is not None and price < 0: raise serializers.ValidationError({'unit_price':'Cannot be negative.'})
        return attrs

class PhotoSerializer(serializers.ModelSerializer):
    class Meta:
        model = ProjectPhoto
        fields = ('id','stage','caption','created_at')

class DocumentSerializer(serializers.ModelSerializer):
    class Meta:
        model = ProjectDocument
        fields = ('id','filename','created_at')

class UpdateSerializer(serializers.ModelSerializer):
    author_name=serializers.SerializerMethodField()
    class Meta:
        model = ProjectUpdate
        fields = ('id','message','author_name','created_at')
        read_only_fields = ('id','author_name','created_at')
    def get_author_name(self,obj): return obj.created_by.get_full_name() or obj.created_by.email

class ProjectSerializer(serializers.ModelSerializer):
    number = serializers.SerializerMethodField()
    customer_name=serializers.CharField(source='customer_name_snapshot',read_only=True)
    customer_phone=serializers.SerializerMethodField()
    customer_email=serializers.SerializerMethodField()
    property_address=serializers.CharField(source='property_address_snapshot',read_only=True)
    contract_number=serializers.SerializerMethodField()
    progress=serializers.SerializerMethodField()
    task_count=serializers.SerializerMethodField()
    completed_tasks=serializers.SerializerMethodField()
    expenses_total=serializers.SerializerMethodField()
    profit_estimate=serializers.SerializerMethodField()
    crew_members=serializers.SerializerMethodField()
    tasks=TaskSerializer(many=True,read_only=True)
    materials=MaterialSerializer(many=True,read_only=True)
    expenses=ExpenseSerializer(many=True,read_only=True)
    photos=PhotoSerializer(many=True,read_only=True)
    documents=DocumentSerializer(many=True,read_only=True)
    updates=UpdateSerializer(many=True,read_only=True)
    history=serializers.SerializerMethodField()
    class Meta:
        model=Project
        fields=('id','number','organization','contract','contract_number','customer','property','assigned_to',
                'created_by','title','project_type','description','status','start_date','end_date','value',
                'customer_name','customer_phone','customer_email','property_address','progress','task_count','completed_tasks','expenses_total',
                'profit_estimate','crew_members','tasks','materials','expenses','photos','documents','updates','history',
                'completed_at','cancelled_at','created_at','updated_at')
        read_only_fields=('id','organization','created_by','number','contract_number','customer_name',
            'property_address','progress','task_count','completed_tasks','expenses_total','profit_estimate',
            'crew_members','tasks','materials','expenses','photos','documents','updates','history','completed_at','cancelled_at','created_at','updated_at')
    def get_number(self,obj): return 'PRJ-'+str(obj.id)[:6].upper()
    def get_customer_phone(self,obj):
        customer=obj.customer.lead or obj.customer
        return getattr(customer,'phone','') or ''
    def get_customer_email(self,obj):
        customer=obj.customer.lead or obj.customer
        return getattr(customer,'email','') or ''
    def get_contract_number(self,obj): return 'CON-'+str(obj.contract_id)[:6].upper() if obj.contract_id else None
    def get_task_count(self,obj): return obj.tasks.count()
    def get_completed_tasks(self,obj): return obj.tasks.filter(status='completed').count()
    def get_progress(self,obj):
        count=obj.tasks.count()
        if count: return round(obj.tasks.filter(status='completed').count()*100/count)
        return 100 if obj.status=='completed' else 0
    def get_expenses_total(self,obj): return str(obj.expenses.aggregate(total=Sum('amount'))['total'] or Decimal('0'))
    def get_profit_estimate(self,obj): return str(obj.value-(obj.expenses.aggregate(total=Sum('amount'))['total'] or Decimal('0')))
    def get_crew_members(self,obj):
        return [{'id':str(m.id),'name':m.user.get_full_name() or m.user.email,'role':m.role,'phone':m.user.phone or ''} for m in obj.crew.select_related('user').all()]
    def get_history(self,obj):
        if not self.context.get('include_history'): return []
        return [{'action':e.action,'detail':e.detail,'at':e.created_at.isoformat()} for e in obj.events.all()[:60]]
    def validate(self,attrs):
        org=self.context['organization']
        if self.instance and self.instance.status in ('completed','cancelled'):
            raise serializers.ValidationError('Closed projects are read-only.')
        contract=attrs.get('contract',getattr(self.instance,'contract',None))
        customer=attrs.get('customer',getattr(self.instance,'customer',None))
        prop=attrs.get('property',getattr(self.instance,'property',None))
        assigned=attrs.get('assigned_to',getattr(self.instance,'assigned_to',None))
        if not customer or customer.organization_id != org.id: raise serializers.ValidationError({'customer':'Select a customer in your workspace.'})
        if not prop or prop.customer_id != customer.id: raise serializers.ValidationError({'property':'Property must belong to the customer.'})
        if assigned and (assigned.organization_id != org.id or not assigned.is_active):
            raise serializers.ValidationError({'assigned_to':'Choose an active member of your workspace.'})
        if contract:
            if contract.organization_id != org.id or contract.status!='signed':
                raise serializers.ValidationError({'contract':'Only a signed contract in your workspace may become a project.'})
            if contract.customer_id != customer.id or contract.property_id != prop.id:
                raise serializers.ValidationError({'contract':'Contract customer and property must match.'})
            if Project.objects.filter(contract=contract).exclude(pk=getattr(self.instance,'pk',None)).exists():
                raise serializers.ValidationError({'contract':'A project already exists for this contract.'})
            if self.instance and self.instance.contract_id and contract.pk != self.instance.contract_id:
                raise serializers.ValidationError({'contract':'Contract linkage cannot be replaced.'})
        if self.instance and self.instance.contract_id and contract is None:
            raise serializers.ValidationError({'contract':'A linked contract cannot be detached.'})
        start=attrs.get('start_date',getattr(self.instance,'start_date',None))
        end=attrs.get('end_date',getattr(self.instance,'end_date',None))
        if start and end and end<start: raise serializers.ValidationError({'end_date':'End date cannot precede start date.'})
        if attrs.get('value',getattr(self.instance,'value',Decimal('0'))) < 0:
            raise serializers.ValidationError({'value':'Cannot be negative.'})
        if 'status' in attrs and attrs['status'] != getattr(self.instance,'status','scheduled'):
            raise serializers.ValidationError({'status':'Use the status endpoint to change project status.'})
        if self.instance and self.instance.contract_id:
            for field in ('customer','property','contract','value'):
                if field in attrs and attrs[field] != getattr(self.instance,field):
                    raise serializers.ValidationError({field:'Linked contract project field is locked.'})
        return attrs
    def _identity(self,obj):
        c=obj.customer.lead or obj.customer
        p=obj.property.source_lead or obj.property
        obj.customer_name_snapshot=f'{c.first_name} {c.last_name}'.strip()
        street=getattr(p,'property_street',None) if obj.property.source_lead_id else obj.property.street
        city=getattr(p,'property_city',None) if obj.property.source_lead_id else obj.property.city
        state=getattr(p,'property_state',None) if obj.property.source_lead_id else obj.property.state
        obj.property_address_snapshot=', '.join(filter(None,[street,city,state]))[:500]
    def create(self,validated_data):
        if validated_data.get('contract'):
            contract=validated_data['contract']
            validated_data['value']=contract.amount
            if not validated_data.get('description'):
                validated_data['description']=contract.scope_of_work
            validated_data.setdefault('start_date',contract.start_date)
            validated_data.setdefault('end_date',contract.end_date)
            validated_data.setdefault('title',contract.title)
        obj=Project(**validated_data)
        self._identity(obj)
        obj.save()
        return obj
    def update(self,obj,validated_data):
        for key,value in validated_data.items(): setattr(obj,key,value)
        self._identity(obj)
        obj.save()
        return obj
