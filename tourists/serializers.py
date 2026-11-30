from rest_framework import serializers
from .models import TouristProfile, EmergencyContact


class EmergencyContactSerializer(serializers.ModelSerializer):
    class Meta:
        model = EmergencyContact
        fields = ["id", "contact_name", "relationship", "phone_number", "is_primary", "created_at"]
        read_only_fields = ["id", "created_at"]


class TouristProfileSerializer(serializers.ModelSerializer):
    email = serializers.EmailField(source="user.email", read_only=True)
    emergency_contacts = EmergencyContactSerializer(many=True, read_only=True)

    class Meta:
        model = TouristProfile
        fields = ["id", "email", "full_name", "mobile_number", "profile_photo", "created_at", "emergency_contacts"]
        read_only_fields = ["id", "email", "created_at"]
