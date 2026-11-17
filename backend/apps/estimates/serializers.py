from decimal import Decimal, ROUND_HALF_UP
from rest_framework import serializers
from .models import Estimate, EstimateLineItem

CENT = Decimal('0.01')
def money(x):
    return x.quantize(CENT, rounding=ROUND_HALF_UP)

class EstimateItemSerializer(serializers.ModelSerializer):
    class Meta:
        model = EstimateLineItem
        fields = ('id', 'category', 'description', 'brand', 'unit', 'quantity', 'unit_price', 'line_total', 'sort_order')
        read_only_fields = ('id', 'line_total')

    def validate(self, data):
        if data.get('quantity', Decimal('0')) <= 0:
            raise serializers.ValidationError({'quantity': 'Quantity must be greater than zero.'})
        if data.get('unit_price', Decimal('-1')) < 0:
            raise serializers.ValidationError({'unit_price': 'Unit price cannot be negative.'})
        return data

class EstimateSerializer(serializers.ModelSerializer):
    items = EstimateItemSerializer(many=True, required=False)
    customer_name = serializers.SerializerMethodField()
    property_address = serializers.SerializerMethodField()
    inspection_label = serializers.SerializerMethodField()
    class Meta:
        model = Estimate
        fields = ('id', 'customer', 'property', 'inspection', 'assigned_to', 'title', 'status', 'estimate_date', 'expiry_date', 'roof_area_sqft', 'roof_pitch', 'roof_facets', 'ridge_length_ft', 'eave_length_ft', 'eave_length_ft', 'labor_cost', 'equipment_cost', 'permit_fees', 'subcontractor_cost', 'discount_percent', 'tax_percent', 'material_total', 'subtotal', 'discount_amount', 'tax_amount', 'total', 'project_summary', 'payment_terms', 'notes', 'sent_at', 'created_at', 'updated_at', 'items', 'customer_name', 'property_address', 'inspection_label')
        read_only_fields = ('id', 'material_total', 'subtotal', 'discount_amount', 'tax_amount', 'total', 'sent_at', 'created_at', 'updated_at')

    def get_customer_name(self, obj):
        c = obj.customer.lead or obj.customer
        return f'{c.first_name} {c.last_name}'.strip()

    def get_property_address(self, obj):
        p = obj.property.source_lead or obj.property
        return ', '.join(filter(None, (getattr(p, 'property_street', None) or p.street, getattr(p, 'property_city', None) or p.city, getattr(p, 'property_state', None) or p.state)))

    def get_inspection_label(self, obj):
        return f'INS-{str(obj.inspection_id)[:6].upper()}' if obj.inspection_id else None

    def validate(self, data):
        org = self.context['organization']
        previous = self.instance
        customer = data.get('customer', previous.customer if previous else None)
        prop = data.get('property', previous.property if previous else None)
        inspection = data.get('inspection', previous.inspection if previous else None)
        assignee = data.get('assigned_to', previous.assigned_to if previous else None)
        if not customer or customer.organization_id != org.id:
            raise serializers.ValidationError({'customer': 'Select a customer in your organization.'})
        if not prop or prop.customer_id != customer.id:
            raise serializers.ValidationError({'property': 'Property must belong to this customer.'})
        if inspection and (inspection.organization_id != org.id or inspection.customer_id != customer.id or inspection.property_id != prop.id):
            raise serializers.ValidationError({'inspection': 'Inspection must match the customer, property and organization.'})
        if assignee and (assignee.organization_id != org.id or not assignee.is_active):
            raise serializers.ValidationError({'assigned_to': 'Choose an active team member in your organization.'})
        est_date = data.get('estimate_date', previous.estimate_date if previous else None)
        expiry = data.get('expiry_date', previous.expiry_date if previous else None)
        if est_date and expiry and expiry < est_date:
            raise serializers.ValidationError({'expiry_date': 'Expiry cannot precede estimate date.'})
        for field in ('labor_cost', 'equipment_cost', 'permit_fees', 'subcontractor_cost', 'discount_percent', 'tax_percent'):
            val = data.get(field, getattr(previous, field) if previous else Decimal('0'))
            if val < 0 or (field.endswith('_percent') and val > 100):
                raise serializers.ValidationError({field: 'Enter a non-negative amount (percentage at most 100).'})
        if 'items' in data and len(data['items']) > 100:
            raise serializers.ValidationError({'items': 'Maximum 100 estimate items.'})
        if previous and previous.status in ('approved', 'declined'):
            raise serializers.ValidationError({'status': 'Closed estimates cannot be edited.'})
        if 'status' in data and data['status'] != 'draft':
            raise serializers.ValidationError({'status': 'Use the status endpoint to move a draft estimate.'})
        return data

    def _recalculate(self, estimate):
        material = sum((item.line_total for item in estimate.items.all()), Decimal('0'))
        subtotal = material + estimate.labor_cost + estimate.equipment_cost + estimate.permit_fees + estimate.subcontractor_cost
        discount = money(subtotal * estimate.discount_percent / 100)
        taxable = subtotal - discount
        tax = money(taxable * estimate.tax_percent / 100)
        estimate.material_total = money(material)
        estimate.subtotal = money(subtotal)
        estimate.discount_amount = discount
        estimate.tax_amount = tax
        estimate.total = money(taxable + tax)
        estimate.save(update_fields=['material_total', 'subtotal', 'discount_amount', 'tax_amount', 'total', 'updated_at'])

    def _save_items(self, estimate, values):
        estimate.items.all().delete()
        EstimateLineItem.objects.bulk_create([
            EstimateLineItem(estimate=estimate, line_total=money(row['quantity'] * row['unit_price']), **row)
            for row in values
        ])

    def create(self, validated_data):
        items = validated_data.pop('items', [])
        estimate = Estimate.objects.create(**validated_data)
        self._save_items(estimate, items)
        self._recalculate(estimate)
        return estimate

    def update(self, instance, validated_data):
        items = validated_data.pop('items', None)
        for k, v in validated_data.items():
            setattr(instance, k, v)
        instance.save()
        if items is not None:
            self._save_items(instance, items)
        self._recalculate(instance)
        return instance
