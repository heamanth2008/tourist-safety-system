from rest_framework import serializers
from incidents.models import Incident
from .models import ResponseNote, IncidentAssignment


class ResponseNoteSerializer(serializers.ModelSerializer):
    author_email = serializers.EmailField(source="author.email", read_only=True)
    team_name = serializers.CharField(source="team.team_name", read_only=True)

    class Meta:
        model = ResponseNote
        fields = ["id", "author_email", "team_name", "note", "created_at"]


class DataMinimizedIncidentSerializer(serializers.ModelSerializer):
    """
    Strict data-minimization serializer for response team personnel per Section 3.
    Exposes only tourist name, contact number, incident details, and authorized coordinates.
    Never exposes email, full profile, or emergency contacts.
    """
    tourist_name = serializers.SerializerMethodField()
    tourist_phone = serializers.SerializerMethodField()
    response_notes = ResponseNoteSerializer(many=True, read_only=True)

    class Meta:
        model = Incident
        fields = [
            "id",
            "tourist_name",
            "tourist_phone",
            "incident_type",
            "title",
            "description",
            "latitude",
            "longitude",
            "location_text",
            "incident_datetime",
            "priority",
            "status",
            "created_at",
            "response_notes",
        ]

    def get_tourist_name(self, obj):
        profile = getattr(obj.tourist, "tourist_profile", None)
        return profile.full_name if profile else "Tourist"

    def get_tourist_phone(self, obj):
        profile = getattr(obj.tourist, "tourist_profile", None)
        return obj.contact_info or (profile.mobile_number if profile else "")
