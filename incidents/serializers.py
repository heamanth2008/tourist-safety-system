from rest_framework import serializers
from django.utils import timezone
from .models import Incident, StatusHistory


class StatusHistorySerializer(serializers.ModelSerializer):
    changed_by_email = serializers.EmailField(source="changed_by.email", read_only=True)

    class Meta:
        model = StatusHistory
        fields = ["id", "old_status", "new_status", "changed_by_email", "note", "changed_at"]


class IncidentSerializer(serializers.ModelSerializer):
    tourist_email = serializers.EmailField(source="tourist.email", read_only=True)
    tourist_name = serializers.CharField(source="tourist.tourist_profile.full_name", read_only=True)
    status_history = StatusHistorySerializer(many=True, read_only=True)

    class Meta:
        model = Incident
        fields = [
            "id",
            "tourist_email",
            "tourist_name",
            "incident_type",
            "title",
            "description",
            "latitude",
            "longitude",
            "location_text",
            "incident_datetime",
            "priority",
            "status",
            "contact_info",
            "attachment",
            "created_at",
            "updated_at",
            "resolved_at",
            "resolution_notes",
            "status_history",
        ]
        read_only_fields = ["id", "status", "created_at", "updated_at", "resolved_at"]

    def validate_incident_datetime(self, value):
        if value > timezone.now() + timezone.timedelta(minutes=5):
            raise serializers.ValidationError("Incident date-time cannot be in the future.")
        return value
