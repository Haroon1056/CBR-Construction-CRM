
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from rest_framework import serializers

from .models import User, Organization
from .avatar_utils import avatar_url


class ProfileSerializer(serializers.ModelSerializer):
    google_connected = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = [
            "id",
            "email",
            "first_name",
            "last_name",
            "phone",
            "google_connected",
            "avatar_url",
            "email_verified",
        ]
        read_only_fields = [
            "id",
            "email",
            "google_connected",
            "avatar_url",
            "email_verified",
        ]

    def get_google_connected(self, obj):
        return bool(obj.google_subject)

    def validate_first_name(self, value):
        if not value.strip():
            raise serializers.ValidationError(
                "First name is required."
            )
        return value.strip()

    def validate_last_name(self, value):
        if not value.strip():
            raise serializers.ValidationError(
                "Last name is required."
            )
        return value.strip()

    avatar_url = serializers.SerializerMethodField()

    def get_avatar_url(self, obj):
        return avatar_url(obj)


class CompanySerializer(serializers.ModelSerializer):
    class Meta:
        model = Organization
        fields = [
            "id",
            "name",
            "business_email",
            "phone",
            "website",
            "street_address",
            "city",
            "state",
            "postal_code",
            "country",
            "timezone",
        ]
        read_only_fields = ["id",]
        extra_kwargs = {
            "name": {
                "min_length": 2,
                "allow_blank": False,
            },
        }

    def validate_name(self, value):
        return value.strip()

    def validate_timezone(self, value):
        try:
            ZoneInfo(value)
        except (ZoneInfoNotFoundError, ValueError, TypeError):
            raise serializers.ValidationError(
                "Enter a valid timezone, such as America/Chicago."
            )
        return value
