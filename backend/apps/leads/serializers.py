"""Serializer validation is never a substitute for server-side tenant checks."""
import re
from decimal import Decimal
from rest_framework import serializers
from accounts.models import Membership
from .models import Lead, LeadNote, LeadTask, LeadActivity


SALES_ROLES = {"owner", "admin", "sales_manager", "sales_rep"}
CONTACT_METHODS = {"phone", "email", "sms", "any"}


class LeadSerializer(serializers.ModelSerializer):
    organization_id = serializers.UUIDField(read_only=True)
    assigned_to = serializers.PrimaryKeyRelatedField(
        queryset=Membership.objects.none(), allow_null=True, required=False,
    )
    assigned_name = serializers.SerializerMethodField()
    created_by_email = serializers.EmailField(source="created_by.email", read_only=True)

    class Meta:
        model = Lead
        fields = (
            "id", "organization_id", "first_name", "last_name", "phone", "email",
            "preferred_contact_methods", "customer_type", "property_street",
            "property_unit", "property_city", "property_state", "property_postal_code",
            "property_country", "source", "source_detail", "status", "priority",
            "service_needed", "roof_type", "urgency", "budget_min", "budget_max",
            "description", "expected_close_date", "team_name", "tags",
            "insurance_related", "storm_damage", "assigned_to", "assigned_name",
            "created_by_email", "archived_at", "created_at", "updated_at",
        )
        read_only_fields = (
            "id", "organization_id", "created_by_email", "assigned_name",
            "archived_at", "created_at", "updated_at",
        )
        extra_kwargs = {"description": {"max_length": 5000}}

    def get_fields(self):
        fields = super().get_fields()
        membership = self.context.get("membership")
        if membership:
            fields["assigned_to"].queryset = Membership.objects.filter(
                organization_id=membership.organization_id, is_active=True,
                user__is_active=True, role__in=SALES_ROLES,
            )
        return fields

    def get_assigned_name(self, obj):
        if not obj.assigned_to:
            return None
        u = obj.assigned_to.user
        return (f"{u.first_name} {u.last_name}".strip() or u.email)

    def validate_phone(self, value):
        value = value.strip()
        if len(re.sub(r"\D", "", value)) < 7:
            raise serializers.ValidationError("Enter a valid phone number (at least 7 digits).")
        return value

    def validate_email(self, value):
        return value.strip().lower()

    def validate_preferred_contact_methods(self, value):
        if not isinstance(value, list) or len(value) > 4 or any(
            not isinstance(x, str) or x not in CONTACT_METHODS for x in value
        ) or len(value) != len(set(value)) or ("any" in value and len(value) > 1):
            raise serializers.ValidationError("Choose distinct phone, email, sms or any preferences.")
        return value

    def validate_tags(self, value):
        if not isinstance(value, list) or len(value) > 20 or any(
            not isinstance(t, str) or not t.strip() or len(t.strip()) > 40 for t in value
        ):
            raise serializers.ValidationError("Use up to 20 non-empty tags of at most 40 characters.")
        cleaned = [x.strip() for x in value]
        if len({t.casefold() for t in cleaned}) != len(cleaned):
            raise serializers.ValidationError("Duplicate tags are not permitted.")
        return cleaned

    def validate(self, attrs):
        attrs = super().validate(attrs)
        low = attrs.get("budget_min", getattr(self.instance, "budget_min", None))
        high = attrs.get("budget_max", getattr(self.instance, "budget_max", None))
        if low is not None and low < Decimal("0") or high is not None and high < Decimal("0"):
            raise serializers.ValidationError({"budget_min": "Budget cannot be negative."})
        if low is not None and high is not None and low > high:
            raise serializers.ValidationError({"budget_max": "Maximum must be at least minimum."})
        # module3c1: Pipeline alone owns entry to, and exit from, closed stages.
        # Re-submitting an unchanged closed status while editing contact details is safe.
        requested = attrs.get("status")
        prior = self.instance.status if self.instance is not None else None
        if requested is not None and requested != prior and (
            requested in (Lead.Status.WON, Lead.Status.LOST) or
            prior in (Lead.Status.WON, Lead.Status.LOST)
        ):
            raise serializers.ValidationError({"status": "Use Sales Pipeline to close or reopen an opportunity."})
        return attrs

    def create(self, validated_data):
        validated_data["phone_digits"] = re.sub(r"\D", "", validated_data["phone"])
        return super().create(validated_data)

    def update(self, instance, validated_data):
        if "phone" in validated_data:
            validated_data["phone_digits"] = re.sub(r"\D", "", validated_data["phone"])
        return super().update(instance, validated_data)


class NoteSerializer(serializers.ModelSerializer):
    author_email = serializers.EmailField(source="author.email", read_only=True)
    class Meta:
        model = LeadNote
        fields = ("id", "body", "author_email", "created_at")
        read_only_fields = ("id", "author_email", "created_at")
    def validate_body(self, value):
        if not value.strip() or len(value) > 5000:
            raise serializers.ValidationError("Enter a note of 1–5000 characters.")
        return value.strip()


class TaskSerializer(serializers.ModelSerializer):
    assigned_to = serializers.PrimaryKeyRelatedField(
        queryset=Membership.objects.none(), required=False, allow_null=True,
    )
    class Meta:
        model = LeadTask
        fields = ("id", "title", "status", "due_at", "assigned_to", "created_at", "updated_at")
        read_only_fields = ("id", "created_at", "updated_at")
    def get_fields(self):
        fields = super().get_fields()
        membership = self.context.get("membership")
        if membership:
            fields["assigned_to"].queryset = Membership.objects.filter(
                organization_id=membership.organization_id, is_active=True, user__is_active=True,
            )
        return fields
    def validate_title(self, value):
        if not value.strip():
            raise serializers.ValidationError("Title is required.")
        return value.strip()


class ActivitySerializer(serializers.ModelSerializer):
    actor_email = serializers.EmailField(source="actor.email", read_only=True)
    class Meta:
        model = LeadActivity
        fields = ("id", "event_type", "summary", "changes", "actor_email", "created_at")
