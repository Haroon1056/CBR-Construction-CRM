from django.db.models import Q
from rest_framework import serializers
from accounts.models import Membership
from apps.projects.models import Project
from .models import Crew, CrewMember, CrewAssignment, CrewAvailability, CrewTimeEntry


def active_member(org, identifier):
    return Membership.objects.filter(pk=identifier, organization=org, is_active=True).select_related('user').first()


def display_name(member):
    return member.user.get_full_name() or member.user.email


class CrewMemberSerializer(serializers.ModelSerializer):
    membership = serializers.PrimaryKeyRelatedField(queryset=Membership.objects.all())
    name = serializers.SerializerMethodField()
    class Meta:
        model = CrewMember
        fields = ('id','membership','name','role','hourly_rate','joined_at')
        read_only_fields = ('id','name','joined_at')
    def get_name(self,obj): return display_name(obj.membership)
    def validate_membership(self,value):
        if value.organization_id != self.context['organization'].id or not value.is_active:
            raise serializers.ValidationError('Member must be active in this workspace.')
        return value


class CrewSerializer(serializers.ModelSerializer):
    members = CrewMemberSerializer(many=True, read_only=True)
    member_ids = serializers.ListField(child=serializers.UUIDField(), write_only=True, required=False)
    member_roles = serializers.DictField(child=serializers.ChoiceField(choices=['Crew Lead','Roofer','Helper','Inspector','Member']),write_only=True,required=False)
    member_count = serializers.SerializerMethodField()
    class Meta:
        model = Crew
        fields = ('id','name','crew_type','description','home_base','vehicle','skills','work_start','work_end',
                  'overtime_rate','travel_buffer_minutes','notes','active','member_ids','member_roles','member_count','members','created_at','updated_at')
        read_only_fields = ('id','member_count','members','created_at','updated_at')
    def get_member_count(self,obj): return obj.members.count()
    def validate_name(self,value):
        if not value.strip(): raise serializers.ValidationError('Crew name is required.')
        value=value.strip()
        found=Crew.objects.filter(organization=self.context['organization'],name__iexact=value)
        if self.instance:found=found.exclude(pk=self.instance.pk)
        if found.exists():raise serializers.ValidationError('A crew with this name already exists.')
        return value
    def validate_skills(self,value):
        if not isinstance(value,list) or len(value)>30 or any(not isinstance(s,str) or len(s)>60 for s in value):
            raise serializers.ValidationError('Skills must be a list of up to 30 short names.')
        return list(dict.fromkeys(value))
    def validate_member_ids(self,ids):
        if len(ids)>50 or len(ids)!=len(set(ids)): raise serializers.ValidationError('Select unique members (maximum 50).')
        org=self.context['organization']
        if Membership.objects.filter(pk__in=ids,organization=org,is_active=True).count()!=len(ids):
            raise serializers.ValidationError('All selected members must belong to this organization.')
        return ids
    def validate(self,attrs):
        roles=attrs.get('member_roles',{})
        ids=attrs.get('member_ids',None)
        if len(roles)>50:raise serializers.ValidationError({'member_roles':'Too many role assignments.'})
        effective_ids=set(str(x) for x in ids) if ids is not None else (set(str(x) for x in self.instance.members.values_list('membership_id',flat=True)) if self.instance else set())
        if any(key not in effective_ids for key in roles):raise serializers.ValidationError({'member_roles':'Every role must reference a selected crew member.'})
        start=attrs.get('work_start',getattr(self.instance,'work_start',None))
        end=attrs.get('work_end',getattr(self.instance,'work_end',None))
        if start and end and end<=start: raise serializers.ValidationError({'work_end':'Shift end must be later than start.'})
        return attrs
    def create(self,validated_data):
        ids=validated_data.pop('member_ids',[])
        roles=validated_data.pop('member_roles',{})
        obj=Crew.objects.create(**validated_data)
        CrewMember.objects.bulk_create([CrewMember(crew=obj,membership_id=mid,role=roles.get(str(mid),'Member')) for mid in ids])
        return obj
    def update(self,obj,validated_data):
        ids=validated_data.pop('member_ids',None)
        roles=validated_data.pop('member_roles',{})
        for key,value in validated_data.items(): setattr(obj,key,value)
        obj.save()
        if ids is not None:
            obj.members.exclude(membership_id__in=ids).delete()
            existing=set(obj.members.values_list('membership_id',flat=True))
            CrewMember.objects.bulk_create([CrewMember(crew=obj,membership_id=mid,role=roles.get(str(mid),'Member')) for mid in ids if mid not in existing])
        for member_id,member_role in roles.items():
            obj.members.filter(membership_id=member_id).update(role=member_role)
        return obj


class AssignmentSerializer(serializers.ModelSerializer):
    crew_name = serializers.CharField(source='crew.name',read_only=True)
    project_number = serializers.SerializerMethodField()
    project_title = serializers.CharField(source='project.title',read_only=True)
    property_address = serializers.CharField(source='project.property_address_snapshot',read_only=True)
    crew = serializers.PrimaryKeyRelatedField(queryset=Crew.objects.all())
    project = serializers.PrimaryKeyRelatedField(queryset=Project.objects.all())
    class Meta:
        model=CrewAssignment
        fields=('id','crew','crew_name','project','project_number','project_title','property_address','start_at','end_at','status','notes','created_at')
        read_only_fields=('id','crew_name','project_number','project_title','property_address','created_at')
    def get_project_number(self,obj): return 'PRJ-'+str(obj.project_id)[:6].upper()
    def validate(self,attrs):
        org=self.context['organization']
        crew=attrs.get('crew',getattr(self.instance,'crew',None))
        project=attrs.get('project',getattr(self.instance,'project',None))
        start=attrs.get('start_at',getattr(self.instance,'start_at',None))
        end=attrs.get('end_at',getattr(self.instance,'end_at',None))
        status=attrs.get('status',getattr(self.instance,'status','scheduled'))
        if crew is None or crew.organization_id!=org.id or not crew.active: raise serializers.ValidationError({'crew':'Select an active crew from your workspace.'})
        if project is None or project.organization_id!=org.id or project.status in ('completed','cancelled'):
            raise serializers.ValidationError({'project':'Select an open project in your workspace.'})
        if not start or not end or end<=start: raise serializers.ValidationError({'end_at':'End must be later than start.'})
        if status!='cancelled':
            conflicts=CrewAssignment.objects.filter(crew=crew,start_at__lt=end,end_at__gt=start).exclude(status='cancelled')
            if self.instance: conflicts=conflicts.exclude(pk=self.instance.pk)
            if conflicts.exists(): raise serializers.ValidationError({'start_at':'Crew has an overlapping assignment.'})
            unavailable=CrewAvailability.objects.filter(membership__crew_team_links__crew=crew,
                status__in=('leave','unavailable'),start_at__lt=end,end_at__gt=start).exists()
            if unavailable: raise serializers.ValidationError({'start_at':'A crew member is unavailable in that time window.'})
        return attrs


class AvailabilitySerializer(serializers.ModelSerializer):
    member_name=serializers.SerializerMethodField()
    membership=serializers.PrimaryKeyRelatedField(queryset=Membership.objects.all())
    class Meta:
        model=CrewAvailability
        fields=('id','membership','member_name','start_at','end_at','status','reason')
        read_only_fields=('id','member_name')
    def get_member_name(self,obj): return display_name(obj.membership)
    def validate(self,attrs):
        member=attrs['membership']
        if member.organization_id!=self.context['organization'].id or not member.is_active:
            raise serializers.ValidationError({'membership':'Invalid organization member.'})
        if attrs['end_at']<=attrs['start_at']: raise serializers.ValidationError({'end_at':'End must be later than start.'})
        if attrs['status'] in ('leave','unavailable'):
            overlapping=CrewAssignment.objects.filter(crew__members__membership=member,start_at__lt=attrs['end_at'],end_at__gt=attrs['start_at']).exclude(status='cancelled')
            if overlapping.exists():raise serializers.ValidationError({'start_at':'Member already has a scheduled crew assignment in this period.'})
        return attrs


class TimeEntrySerializer(serializers.ModelSerializer):
    member_name=serializers.SerializerMethodField()
    project_title=serializers.CharField(source='project.title',read_only=True)
    crew_name=serializers.CharField(source='crew.name',read_only=True)
    membership=serializers.PrimaryKeyRelatedField(queryset=Membership.objects.all())
    crew=serializers.PrimaryKeyRelatedField(queryset=Crew.objects.all())
    project=serializers.PrimaryKeyRelatedField(queryset=Project.objects.all())
    hours=serializers.SerializerMethodField()
    cost=serializers.SerializerMethodField()
    class Meta:
        model=CrewTimeEntry
        fields=('id','membership','member_name','crew','crew_name','project','project_title','start_at','end_at','break_minutes','hourly_rate_snapshot','notes','hours','cost')
        read_only_fields=('id','member_name','crew_name','project_title','hours','cost')
    def get_member_name(self,obj): return display_name(obj.membership)
    def _hours(self,obj): return max(0,((obj.end_at-obj.start_at).total_seconds()/3600)-(obj.break_minutes/60))
    def get_hours(self,obj): return round(self._hours(obj),2)
    def get_cost(self,obj): return str(round(self._hours(obj)*float(obj.hourly_rate_snapshot),2))
    def validate(self,attrs):
        org=self.context['organization']
        member=attrs['membership'];crew=attrs['crew'];project=attrs['project']
        if member.organization_id!=org.id or not member.is_active or crew.organization_id!=org.id or project.organization_id!=org.id:
            raise serializers.ValidationError('All records must belong to the same active workspace.')
        if project.status in ('completed','cancelled'): raise serializers.ValidationError('Cannot log time on closed projects.')
        if not CrewMember.objects.filter(crew=crew,membership=member).exists(): raise serializers.ValidationError({'membership':'Member is not on this crew.'})
        if attrs['end_at']<=attrs['start_at']: raise serializers.ValidationError({'end_at':'End must be later than start.'})
        minutes=(attrs['end_at']-attrs['start_at']).total_seconds()/60
        if minutes>1440 or attrs.get('break_minutes',0)>=minutes: raise serializers.ValidationError({'break_minutes':'Entry must be under 24 hours with a valid break.'})
        if CrewTimeEntry.objects.filter(membership=member,start_at__lt=attrs['end_at'],end_at__gt=attrs['start_at']).exists():
            raise serializers.ValidationError({'start_at':'Overlapping time entry for this member.'})
        return attrs
