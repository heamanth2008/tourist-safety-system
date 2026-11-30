from django.shortcuts import render
from django.utils import timezone
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from accounts.decorators import tourist_required
from core.permissions import IsTourist
from .models import Location, SharingSession
from .serializers import (
    LocationUpdateSerializer,
    LocationDetailSerializer,
    SharingSessionSerializer,
)


@tourist_required
def location_dashboard_view(request):
    active_session = SharingSession.objects.filter(tourist=request.user, is_active=True).first()
    latest_location = Location.objects.filter(tourist=request.user).order_by("-recorded_at").first()

    return render(
        request,
        "tourist/location.html",
        {
            "active_session": active_session,
            "latest_location": latest_location,
        },
    )


class StartSharingAPIView(APIView):
    permission_classes = [IsTourist]

    def post(self, request):
        session = SharingSession.objects.create(
            tourist=request.user,
            is_active=True,
            started_at=timezone.now(),
        )
        serializer = SharingSessionSerializer(session)
        return Response(
            {"message": "Location sharing session activated.", "session": serializer.data},
            status=status.HTTP_201_CREATED,
        )


class ShareLocationAPIView(APIView):
    permission_classes = [IsTourist]

    def post(self, request):
        active_session = SharingSession.objects.filter(tourist=request.user, is_active=True).first()
        if not active_session:
            return Response(
                {"error": "No active sharing session. You must start sharing before uploading coordinates."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        serializer = LocationUpdateSerializer(data=request.data)
        if not serializer.is_valid():
            return Response({"error": "Invalid coordinates", "details": serializer.errors}, status=status.HTTP_400_BAD_REQUEST)

        cd = serializer.validated_data
        location = Location.objects.create(
            tourist=request.user,
            latitude=cd["latitude"],
            longitude=cd["longitude"],
            accuracy=cd.get("accuracy"),
            recorded_at=cd.get("recorded_at", timezone.now()),
            sharing_session_id=str(active_session.session_id),
            source=Location.SOURCE_SHARING,
        )

        return Response(
            {"message": "Location updated.", "location": LocationDetailSerializer(location).data},
            status=status.HTTP_200_OK,
        )


class StopSharingAPIView(APIView):
    permission_classes = [IsTourist]

    def post(self, request):
        updated_count = SharingSession.objects.filter(
            tourist=request.user, is_active=True
        ).update(is_active=False, ended_at=timezone.now())

        return Response(
            {"message": "Location sharing stopped. No further location data will be collected.", "sessions_ended": updated_count},
            status=status.HTTP_200_OK,
        )


class LatestLocationAPIView(APIView):
    permission_classes = [IsTourist]

    def get(self, request):
        latest = Location.objects.filter(tourist=request.user).order_by("-recorded_at").first()
        active_session = SharingSession.objects.filter(tourist=request.user, is_active=True).first()

        data = {
            "is_sharing_active": bool(active_session),
            "session_id": str(active_session.session_id) if active_session else None,
            "location": LocationDetailSerializer(latest).data if latest else None,
        }
        return Response(data, status=status.HTTP_200_OK)
