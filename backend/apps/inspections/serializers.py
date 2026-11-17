from rest_framework import serializers
from .models import Inspection, InspectionPhoto
from apps.customers.models import Customer, CustomerProperty
from apps.leads.models import Lead
from accounts.models import Membership

CHECK_ITEMS = ('shingles','structure','flashing','chimney','gutters','ventilation','skylights','penetrations','drip_edge','other')
CHECK_STATES = ('good','fair','poor','needs_repair','na')

class InspectionSerializer(serializers.ModelSerializer):
    customer_name = serializers.SerializerMethodField()
    address = serializers.SerializerMethodField()
    inspector_name = serializers.SerializerMethodField()
    photos = serializers.SerializerMethodField()
    class Meta:
        model = Inspection
        fields = ('id','customer','property','lead','appointment','inspector','title','inspection_type','status','condition','scheduled_at','started_at','completed_at','weather','temperature_f','roof_material','roof_brand','roof_color','roof_age_years','roof_area_sqft','roof_perimeter_ft','ridge_length_ft','eave_length_ft','roof_facets','pitch','checklist','findings','recommendations','summary','notes','customer_name','address','inspector_name','photos','created_at','updated_at')
        read_only_fields = ('id','created_at','updated_at')
    def get_customer_name(self,obj):
        source = obj.customer.lead or obj.customer
        return (source.first_name+' '+source.last_name).strip()
    def get_address(self,obj):
        p = obj.property.source_lead or obj.property
        return ', '.join(x for x in (getattr(p,'property_street',None) or getattr(p,'street',''),getattr(p,'property_city',None) or getattr(p,'city',''),getattr(p,'property_state',None) or getattr(p,'state','')) if x)
    def get_inspector_name(self,obj):
        if not obj.inspector: return ''
        u=obj.inspector.user
        return (u.get_full_name() or u.email)
    def get_photos(self,obj):
        return [{'id':str(p.id),'caption':p.caption,'url':f'/api/inspections/{obj.id}/photos/{p.id}/'} for p in obj.photos.all()]
    def validate_checklist(self,value):
        if not isinstance(value,dict) or any(k not in CHECK_ITEMS or v not in CHECK_STATES for k,v in value.items()):
            raise serializers.ValidationError('Checklist must map supported items to valid condition values.')
        return value
    def validate_findings(self,value):
        if not isinstance(value,list) or len(value)>100 or any(not isinstance(x,str) or len(x)>1000 for x in value):
            raise serializers.ValidationError('Findings must be up to 100 text entries (1000 characters each).')
        return value
    def validate(self,data):
        org=self.context['organization']
        original=self.instance
        customer=data.get('customer', original.customer if original else None)
        prop=data.get('property', original.property if original else None)
        lead=data.get('lead', original.lead if original else None)
        appointment=data.get('appointment',original.appointment if original else None)
        inspector=data.get('inspector',original.inspector if original else None)
        if not customer or customer.organization_id!=org.id: raise serializers.ValidationError({'customer':'Select a customer in this workspace.'})
        if not prop or prop.customer_id!=customer.id: raise serializers.ValidationError({'property':'Property must belong to selected customer.'})
        if lead and (lead.organization_id!=org.id or (customer.lead_id and lead.id!=customer.lead_id)):
            raise serializers.ValidationError({'lead':'Lead must belong to this customer and workspace.'})
        if appointment and (appointment.organization_id!=org.id or (appointment.customer_id and appointment.customer_id!=customer.id) or (appointment.property_id and appointment.property_id!=prop.id)):
            raise serializers.ValidationError({'appointment':'Appointment must belong to this customer and property.'})
        if inspector and (inspector.organization_id!=org.id or not inspector.is_active):
            raise serializers.ValidationError({'inspector':'Select an active team member from this workspace.'})
        status=data.get('status',original.status if original else 'draft')
        condition=data.get('condition',original.condition if original else '')
        if status=='completed' and not condition:
            raise serializers.ValidationError({'condition':'Overall roof condition required for completion.'})
        return data
