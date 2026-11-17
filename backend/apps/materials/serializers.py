from decimal import Decimal
from rest_framework import serializers
from .models import Supplier,Material,PurchaseOrder,PurchaseItem,StockMovement,MaterialFile

class SupplierSerializer(serializers.ModelSerializer):
    class Meta:
        model=Supplier
        exclude=('organization',)
        read_only_fields=('id','created_at','updated_at')
    def validate(self,attrs):
        org=self.context.get('organization')
        code=attrs.get('code',self.instance.code if self.instance else None)
        if org and code:
            qs=Supplier.objects.filter(organization=org,code=code)
            if self.instance:qs=qs.exclude(pk=self.instance.pk)
            if qs.exists():raise serializers.ValidationError({'code':'Supplier code already exists in this workspace.'})
        return attrs

class MaterialSerializer(serializers.ModelSerializer):
    supplier_name=serializers.CharField(source='supplier.name',read_only=True,default='')
    low_stock=serializers.SerializerMethodField()
    class Meta:
        model=Material
        exclude=('organization',)
        read_only_fields=('id','qty_on_hand','created_at','updated_at')
    def get_low_stock(self,obj):return obj.track_inventory and obj.reorder_level>0 and obj.qty_on_hand<=obj.reorder_level
    def validate(self,attrs):
        org=self.context['organization']
        code=attrs.get('sku',self.instance.sku if self.instance else None)
        if code:
            qs=Material.objects.filter(organization=org,sku=code)
            if self.instance:qs=qs.exclude(pk=self.instance.pk)
            if qs.exists():raise serializers.ValidationError({'sku':'SKU already exists in this workspace.'})
        supplier=attrs.get('supplier',self.instance.supplier if self.instance else None)
        if supplier and supplier.organization_id!=self.context['organization'].id:raise serializers.ValidationError({'supplier':'Supplier belongs to another organization.'})
        for key in ('reorder_level','max_stock','unit_cost','sell_price','tax_rate'):
            if key in attrs and attrs[key]<0:raise serializers.ValidationError({key:'Must not be negative.'})
        return attrs

class PurchaseItemSerializer(serializers.ModelSerializer):
    material_name=serializers.CharField(source='material.name',read_only=True)
    sku=serializers.CharField(source='material.sku',read_only=True)
    unit=serializers.CharField(source='material.unit',read_only=True)
    line_subtotal=serializers.SerializerMethodField()
    line_total=serializers.SerializerMethodField()
    class Meta:
        model=PurchaseItem
        fields=('id','material','material_name','sku','unit','quantity','received_qty','unit_price','discount_percent','tax_percent','line_subtotal','line_total')
        read_only_fields=('id','received_qty','material_name','sku','unit','line_subtotal','line_total')
    def get_line_subtotal(self,o):return str((o.quantity*o.unit_price).quantize(Decimal('.01')))
    def get_line_total(self,o):
        base=o.quantity*o.unit_price*(1-o.discount_percent/100)
        return str((base*(1+o.tax_percent/100)).quantize(Decimal('.01')))
    def validate(self,attrs):
        material=attrs.get('material',self.instance.material if self.instance else None)
        if material and material.organization_id!=self.context['organization'].id:raise serializers.ValidationError({'material':'Material belongs to another organization.'})
        if attrs.get('quantity',Decimal('1'))<=0:raise serializers.ValidationError({'quantity':'Must be greater than zero.'})
        if attrs.get('unit_price',Decimal('0'))<0:raise serializers.ValidationError({'unit_price':'Cannot be negative.'})
        for key in ('discount_percent','tax_percent'):
            if key in attrs and not 0<=attrs[key]<=100:raise serializers.ValidationError({key:'Must be between 0 and 100.'})
        return attrs

class PurchaseOrderSerializer(serializers.ModelSerializer):
    items=PurchaseItemSerializer(many=True)
    supplier_name=serializers.CharField(source='supplier.name',read_only=True)
    project_title=serializers.CharField(source='project.title',read_only=True,default='')
    subtotal=serializers.SerializerMethodField()
    total=serializers.SerializerMethodField()
    class Meta:
        model=PurchaseOrder
        exclude=('organization','created_by','approved_by')
        read_only_fields=('id','number','status','created_at','updated_at','supplier_name','project_title','subtotal','total')
    def get_subtotal(self,o):return str(sum((i.quantity*i.unit_price for i in o.items.all()),Decimal('0')).quantize(Decimal('.01')))
    def get_total(self,o):
        items=sum((Decimal(PurchaseItemSerializer(i).data['line_total']) for i in o.items.all()),Decimal('0'))
        return str((items-o.discount+o.shipping).quantize(Decimal('.01')))
    def validate(self,attrs):
        org=self.context['organization']
        supplier=attrs.get('supplier',self.instance.supplier if self.instance else None)
        project=attrs.get('project',self.instance.project if self.instance else None)
        order_date=attrs.get('order_date',self.instance.order_date if self.instance else None)
        expected_date=attrs.get('expected_date',self.instance.expected_date if self.instance else None)
        if expected_date and order_date and expected_date<order_date:raise serializers.ValidationError({'expected_date':'Expected delivery cannot precede the order date.'})
        if supplier and (supplier.organization_id!=org.id or not supplier.active):raise serializers.ValidationError({'supplier':'Choose an active supplier in your workspace.'})
        if project and (project.organization_id!=org.id or project.status=='cancelled'):raise serializers.ValidationError({'project':'Invalid project for this workspace.'})
        for key in ('discount','shipping'):
            if attrs.get(key,Decimal('0'))<0:raise serializers.ValidationError({key:'Cannot be negative.'})
        items=attrs.get('items')
        if items is not None:
            if not items:raise serializers.ValidationError({'items':'Add at least one material.'})
            ids=[x['material'].pk for x in items]
            if len(ids)!=len(set(ids)):raise serializers.ValidationError({'items':'Each material may appear only once. Combine quantities.'})
        if items is not None:
            net=sum((i['quantity']*i['unit_price']*(1-i.get('discount_percent',Decimal('0'))/100) for i in items),Decimal('0'))
            discount=attrs.get('discount',self.instance.discount if self.instance else Decimal('0'))
            if discount>net:raise serializers.ValidationError({'discount':'Order discount cannot exceed the items subtotal.'})
        return attrs
    def create(self,data):
        items=data.pop('items')
        order=PurchaseOrder.objects.create(**data)
        for item in items:PurchaseItem.objects.create(order=order,**item)
        return order
    def update(self,instance,data):
        items=data.pop('items',None)
        for k,v in data.items():setattr(instance,k,v)
        instance.save()
        if items is not None:
            instance.items.all().delete()
            for item in items:PurchaseItem.objects.create(order=instance,**item)
        return instance

class MovementSerializer(serializers.ModelSerializer):
    material_name=serializers.CharField(source='material.name',read_only=True)
    project_title=serializers.CharField(source='project.title',read_only=True,default='')
    class Meta:
        model=StockMovement
        fields=('id','material','material_name','movement_type','quantity','unit_cost_snapshot','reference','project','project_title','notes','created_at')

class FileSerializer(serializers.ModelSerializer):
    class Meta:
        model=MaterialFile
        fields=('id','filename','content_type','created_at')
