from rest_framework import serializers
from django.utils import timezone
from datetime import timedelta
from .models import Location, SharingSession


class LocationUpdateSerializer(serializers.Serializer):
    latitude = serializers.DecimalField(max_digits=10, decimal_places=7)
    longitude = serializers.DecimalField(max_digits=10, decimal_places=7)
    accuracy = serializers.FloatField(required=False, allow_null=True)
    recorded_at = serializers.DateTimeField(required=False, default=timezone.now)

    def validate_latitude(self, value):
        if not (-90 <= value <= 90):
            raise serializers.ValidationError("Latitude must be between -90 and 90 degrees.")
        return value

    def validate_longitude(self, value):
        if not (-180 <= value <= 180):
            raise serializers.ValidationError("Longitude must be between -180 and 180 degrees.")
        return value

    def validate_accuracy(self, value):
        if value is not None and value < 0:
            raise serializers.ValidationError("Accuracy must be non-negative.")
        return value

    def validate_recorded_at(self, value):
        # Prevent timestamps in the far future (> 5 minutes ahead)
        if value > timezone.now() + timedelta(minutes=5):
            raise serializers.ValidationError("Recorded timestamp cannot be in the future.")
        return value


class LocationDetailSerializer(serializers.ModelSerializer):
    is_stale = serializers.SerializerMethodField()

    class Meta:
        model = Location
        fields = ["id", "latitude", "longitude", "accuracy", "recorded_at", "source", "is_stale"]

    def get_is_stale(self, obj):
        # Stale if older than 5 minutes
        return (timezone.now() - obj.recorded_at) > timedelta(minutes=5)


class SharingSessionSerializer(serializers.ModelSerializer):
    class Meta:
        model = SharingSession
        fields = ["session_id", "started_at", "ended_at", "is_active"]
