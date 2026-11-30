import uuid
from rest_framework import serializers
from django.utils import timezone
from .models import SOSAlert
from incidents.models import Incident


class SOSCreateSerializer(serializers.Serializer):
    client_request_id = serializers.UUIDField(required=True)
    alert_message = serializers.CharField(max_length=255, required=False, default="Emergency SOS Triggered")
    category = serializers.ChoiceField(choices=Incident.TYPE_CHOICES, required=False, default=Incident.TYPE_OTHER)
    latitude = serializers.DecimalField(max_digits=10, decimal_places=7, required=False, allow_null=True)
    longitude = serializers.DecimalField(max_digits=10, decimal_places=7, required=False, allow_null=True)
    location_text = serializers.CharField(max_length=255, required=False, allow_blank=True, default="")
    location_recorded_at = serializers.DateTimeField(required=False, allow_null=True)


class SOSAlertDetailSerializer(serializers.ModelSerializer):
    incident_id = serializers.IntegerField(source="incident.id", read_only=True)
    tourist_name = serializers.CharField(source="tourist.tourist_profile.full_name", read_only=True)
    tourist_phone = serializers.CharField(source="tourist.tourist_profile.mobile_number", read_only=True)
    assigned_team = serializers.SerializerMethodField()
    is_location_stale = serializers.SerializerMethodField()

    class Meta:
        model = SOSAlert
        fields = [
            "id",
            "client_request_id",
            "incident_id",
            "tourist_name",
            "tourist_phone",
            "alert_message",
            "latitude",
            "longitude",
            "location_text",
            "location_recorded_at",
            "status",
            "created_at",
            "acknowledged_at",
            "cancelled_at",
            "cancel_reason",
            "assigned_team",
            "is_location_stale",
        ]

    def get_assigned_team(self, obj):
        if obj.incident:
            assignment = obj.incident.assignments.filter(
                assignment_status__in=["ASSIGNED", "ACCEPTED", "IN_PROGRESS"]
            ).first()
            if assignment:
                return {
                    "team_name": assignment.team.team_name,
                    "contact_number": assignment.team.contact_number,
                    "assignment_status": assignment.assignment_status,
                }
        return None

    def get_is_location_stale(self, obj):
        if not obj.location_recorded_at:
            return False
        return (timezone.now() - obj.location_recorded_at).total_seconds() > 300  # 5 minutes
