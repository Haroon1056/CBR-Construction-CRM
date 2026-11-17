from decimal import Decimal, ROUND_HALF_UP
from django.utils import timezone
from rest_framework import serializers
from .models import Contract, ContractItem, ContractAttachment

CENT = Decimal('0.01')
def round_money(n):
    return n.quantize(CENT, rounding=ROUND_HALF_UP)

class ItemSerializer(serializers.ModelSerializer):
    class Meta:
        model = ContractItem
        fields = ('id','description','category','brand','unit','quantity','unit_price','line_total','sort_order')
        read_only_fields = ('id', 'line_total')

    def validate(self, data):
        if data.get('quantity', Decimal('0')) <= 0 or data.get('unit_price', Decimal('-1')) < 0:
            raise serializers.ValidationError('Quantity must be positive and price nonnegative.')
        return data

class AttachmentSerializer(serializers.ModelSerializer):
    class Meta:
        model = ContractAttachment
        fields = ('id', 'filename', 'created_at')

class ContractSerializer(serializers.ModelSerializer):
    items = ItemSerializer(many=True, required=False)
    attachments = AttachmentSerializer(many=True, read_only=True)
    history = serializers.SerializerMethodField()
    number = serializers.SerializerMethodField()
    customer_name = serializers.CharField(source='customer_name_snapshot', read_only=True)
    property_address = serializers.CharField(source='property_address_snapshot', read_only=True)
    class Meta:
        model = Contract
        fields = ('id','number','organization','estimate','customer','property','assigned_to','created_by',
                  'title','template','status','contract_date','valid_until','start_date','end_date',
                  'scope_of_work','payment_terms','terms_and_conditions','warranty_terms','notes',
                  'material_total','labor_cost','equipment_cost','permit_fees','subcontractor_cost','subtotal','discount_amount','tax_amount','discount_percent','tax_percent','amount','deposit_percent','deposit_amount','payment_method','customer_name',
                  'property_address','customer_email_snapshot','customer_signer_name','customer_signed_at',
                  'contractor_signer_name','contractor_signed_at','sent_at','voided_at',
                  'items','attachments','history','created_at','updated_at')
        read_only_fields = ('id','organization','created_by','status','material_total','labor_cost','equipment_cost','permit_fees','subcontractor_cost','subtotal','discount_amount','tax_amount','discount_percent','tax_percent','amount','deposit_amount',
                            'customer_signer_name','customer_signed_at','contractor_signer_name',
                            'contractor_signed_at','sent_at','voided_at','created_at','updated_at')

    def get_number(self, obj):
        return f'CON-{str(obj.id)[:6].upper()}'

    def get_history(self, obj):
        # Detail includes recent audit; list omits excessive history through view context.
        if not self.context.get('include_history'):
            return []
        return [{'action':e.action,'detail':e.detail,'at':e.created_at.isoformat()} for e in obj.events.all()[:30]]

    def validate(self, attrs):
        org = self.context['organization']
        previous = self.instance
        customer = attrs.get('customer', previous.customer if previous else None)
        prop = attrs.get('property', previous.property if previous else None)
        estimate = attrs.get('estimate', previous.estimate if previous else None)
        rep = attrs.get('assigned_to', previous.assigned_to if previous else None)
        if previous and previous.status != 'draft':
            raise serializers.ValidationError('Only draft contracts can be edited.')
        if customer is None or customer.organization_id != org.id:
            raise serializers.ValidationError({'customer':'Choose a customer in this workspace.'})
        if prop is None or prop.customer_id != customer.id:
            raise serializers.ValidationError({'property':'Property must belong to the customer.'})
        if estimate is not None:
            if estimate.organization_id != org.id or estimate.status != 'approved':
                raise serializers.ValidationError({'estimate':'Choose an approved estimate in this workspace.'})
            if estimate.customer_id != customer.id or estimate.property_id != prop.id:
                raise serializers.ValidationError({'estimate':'Estimate customer and property must match the contract.'})
            if Contract.objects.filter(estimate_id=estimate.id).exclude(pk=previous.pk if previous else None).exists():
                raise serializers.ValidationError({'estimate':'A contract already exists for this estimate.'})
        if rep is not None and (rep.organization_id != org.id or not rep.is_active):
            raise serializers.ValidationError({'assigned_to':'Choose an active teammate in your workspace.'})
        start = attrs.get('start_date', previous.start_date if previous else None)
        end = attrs.get('end_date', previous.end_date if previous else None)
        date = attrs.get('contract_date', previous.contract_date if previous else None)
        valid_until = attrs.get('valid_until', previous.valid_until if previous else None)
        if start and end and end < start:
            raise serializers.ValidationError({'end_date':'End date cannot precede start date.'})
        if date and valid_until and valid_until < date:
            raise serializers.ValidationError({'valid_until':'Valid until cannot precede contract date.'})
        percent = attrs.get('deposit_percent', previous.deposit_percent if previous else Decimal('50'))
        if percent < 0 or percent > 100:
            raise serializers.ValidationError({'deposit_percent':'Deposit percentage must be between 0 and 100.'})
        if 'items' in attrs and len(attrs['items']) > 100:
            raise serializers.ValidationError({'items':'Maximum 100 contract items.'})
        if estimate and 'items' in attrs:
            raise serializers.ValidationError({'items':'Approved-estimate contracts use the original estimate item snapshot; do not override pricing or materials.'})
        if not estimate and not previous and not attrs.get('items'):
            raise serializers.ValidationError({'items':'Provide contract line items or link an approved estimate.'})
        return attrs

    def _snapshot_identity(self, obj):
        c = obj.customer.lead or obj.customer
        p = obj.property.source_lead or obj.property
        obj.customer_name_snapshot = f'{c.first_name} {c.last_name}'.strip()
        obj.customer_email_snapshot = getattr(c, 'email', '') or ''
        obj.property_address_snapshot = ', '.join(filter(None, (
            getattr(p, 'property_street', None) or obj.property.street,
            getattr(p, 'property_city', None) or obj.property.city,
            getattr(p, 'property_state', None) or obj.property.state,
            getattr(p, 'property_postal_code', None) or obj.property.postal_code,
        )))

    def _save_items(self, obj, items):
        obj.items.all().delete()
        for idx, item in enumerate(items):
            data = {k:v for k,v in item.items() if k not in ('id','line_total')}
            qty, price = data['quantity'], data['unit_price']
            ContractItem.objects.create(contract=obj, **{**data,'sort_order':idx,'line_total':round_money(qty*price)})

    def _pricing(self, obj):
        # Linked estimates are signed off at their saved price. Do not recompute a new contract total.
        if obj.estimate_id:
            estimate = obj.estimate
            for k in ('material_total','labor_cost','equipment_cost','permit_fees', 'subcontractor_cost','subtotal','discount_amount','tax_amount','discount_percent','tax_percent'):
                setattr(obj,k,getattr(estimate,k))
            obj.amount = estimate.total
        else:
            obj.material_total = round_money(sum((i.line_total for i in obj.items.all()), Decimal('0.00')))
            obj.labor_cost = Decimal('0.00')
            obj.equipment_cost = Decimal('0.00')
            obj.permit_fees = Decimal('0.00')
            obj.subcontractor_cost = Decimal('0.00')
            obj.subtotal = obj.material_total
            obj.discount_amount = Decimal('0.00')
            obj.tax_amount = Decimal('0.00')
            obj.discount_percent = Decimal('0.00')
            obj.tax_percent = Decimal('0.00')
            obj.amount = obj.material_total
        obj.deposit_amount = round_money(obj.amount * obj.deposit_percent / Decimal('100'))
        obj.save(update_fields=['material_total','labor_cost','equipment_cost','permit_fees','subcontractor_cost','subtotal','discount_amount','tax_amount','discount_percent','tax_percent','amount','deposit_amount','customer_name_snapshot','customer_email_snapshot','property_address_snapshot','updated_at'])

    def create(self, validated_data):
        items = validated_data.pop('items', None)
        obj = Contract.objects.create(**validated_data)
        self._snapshot_identity(obj)
        if obj.estimate_id and items is None:
            items = [{'description':i.description,'category':i.category,'brand':i.brand,'unit':i.unit,
                      'quantity':i.quantity,'unit_price':i.unit_price} for i in obj.estimate.items.all()]
        self._save_items(obj, items or [])
        self._pricing(obj)
        return obj

    def update(self, obj, validated_data):
        items = validated_data.pop('items', None)
        for k,v in validated_data.items(): setattr(obj,k,v)
        self._snapshot_identity(obj)
        obj.save()
        if items is not None: self._save_items(obj, items)
        self._pricing(obj)
        return obj
