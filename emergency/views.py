import uuid
from datetime import timedelta
from django.shortcuts import render, redirect, get_object_or_404
from django.utils import timezone
from django.db import transaction
from django.http import Http404
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from accounts.models import User
from accounts.decorators import tourist_required
from core.permissions import IsTourist
from core.models import AuditLog
from core.lifecycle import transition_incident_status
from incidents.models import Incident, StatusHistory
from locations.models import Location
from notifications.services import notify
from notifications.models import Notification
from .models import SOSAlert
from .serializers import SOSCreateSerializer, SOSAlertDetailSerializer


@tourist_required
def sos_trigger_view(request):
    # Check if tourist has an active alert
    active_alert = SOSAlert.objects.filter(
        tourist=request.user,
        status__in=[SOSAlert.STATUS_PENDING, SOSAlert.STATUS_ACKNOWLEDGED, SOSAlert.STATUS_RESPONDING],
    ).order_by("-created_at").first()

    categories = Incident.TYPE_CHOICES
    profile = getattr(request.user, "tourist_profile", None)

    return render(
        request,
        "tourist/sos.html",
        {
            "active_alert": active_alert,
            "categories": categories,
            "profile": profile,
        },
    )


@tourist_required
def sos_status_view(request, alert_id):
    alert = get_object_or_404(SOSAlert, id=alert_id, tourist=request.user)
    status_history = alert.incident.status_history.all() if alert.incident else []

    assigned_team = None
    if alert.incident:
        assignment = alert.incident.assignments.filter(
            assignment_status__in=["ASSIGNED", "ACCEPTED", "IN_PROGRESS"]
        ).first()
        if assignment:
            assigned_team = assignment.team

    return render(
        request,
        "tourist/sos_status.html",
        {
            "alert": alert,
            "status_history": status_history,
            "assigned_team": assigned_team,
        },
    )


class SOSCreateAPIView(APIView):
    permission_classes = [IsTourist]

    def post(self, request):
        serializer = SOSCreateSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(
                {"error": "Invalid SOS parameters", "details": serializer.errors},
                status=status.HTTP_400_BAD_REQUEST,
            )

        cd = serializer.validated_data
        client_request_id = cd["client_request_id"]

        # 1. Idempotency Check: Existing client_request_id returns existing record
        existing_by_req_id = SOSAlert.objects.filter(client_request_id=client_request_id).first()
        if existing_by_req_id:
            return Response(
                {
                    "message": "Existing SOS alert retrieved (idempotent request).",
                    "idempotent": True,
                    "alert": SOSAlertDetailSerializer(existing_by_req_id).data,
                },
                status=status.HTTP_200_OK,
            )

        # 2. Window Guard: Block second active SOS within 60 seconds
        recent_window = timezone.now() - timedelta(seconds=60)
        recent_active_sos = SOSAlert.objects.filter(
            tourist=request.user,
            status__in=[SOSAlert.STATUS_PENDING, SOSAlert.STATUS_ACKNOWLEDGED, SOSAlert.STATUS_RESPONDING],
            created_at__gte=recent_window,
        ).first()

        if recent_active_sos:
            return Response(
                {
                    "message": "An active SOS alert was already submitted recently. Showing current alert.",
                    "existing_active": True,
                    "alert": SOSAlertDetailSerializer(recent_active_sos).data,
                },
                status=status.HTTP_200_OK,
            )

        # 3. Atomic SOS & Incident Creation
        with transaction.atomic():
            profile = getattr(request.user, "tourist_profile", None)
            phone = profile.mobile_number if profile else ""

            # Create linked Incident
            incident = Incident.objects.create(
                tourist=request.user,
                incident_type=cd.get("category", Incident.TYPE_OTHER),
                title=f"EMERGENCY SOS: {cd.get('alert_message', 'Distress Signal')}",
                description=f"Automated SOS Alert triggered by tourist {request.user.email}. Details: {cd.get('alert_message')}",
                latitude=cd.get("latitude"),
                longitude=cd.get("longitude"),
                location_text=cd.get("location_text", ""),
                incident_datetime=timezone.now(),
                priority=Incident.PRIORITY_HIGH,
                status=Incident.STATUS_PENDING,
                contact_info=phone,
            )

            # Create SOSAlert
            sos_alert = SOSAlert.objects.create(
                tourist=request.user,
                incident=incident,
                client_request_id=client_request_id,
                alert_message=cd.get("alert_message", "Emergency SOS triggered"),
                latitude=cd.get("latitude"),
                longitude=cd.get("longitude"),
                location_text=cd.get("location_text", ""),
                location_recorded_at=cd.get("location_recorded_at", timezone.now()),
                status=SOSAlert.STATUS_PENDING,
            )

            # Store location history point if coordinates present
            if cd.get("latitude") and cd.get("longitude"):
                Location.objects.create(
                    tourist=request.user,
                    latitude=cd["latitude"],
                    longitude=cd["longitude"],
                    accuracy=None,
                    recorded_at=timezone.now(),
                    source=Location.SOURCE_SOS,
                )

            # Initial StatusHistory
            StatusHistory.objects.create(
                incident=incident,
                old_status=Incident.STATUS_PENDING,
                new_status=Incident.STATUS_PENDING,
                changed_by=request.user,
                note="SOS emergency alert submitted by tourist.",
            )

            # AuditLog
            AuditLog.objects.create(
                user=request.user,
                action="SOS_TRIGGERED",
                entity_type="SOSAlert",
                entity_id=str(sos_alert.id),
                details=f"SOS alert #{sos_alert.id} created with Incident #{incident.id}.",
                ip_address=request.META.get("REMOTE_ADDR", ""),
            )

            # Dispatch notification to all ADMIN users
            admins = User.objects.filter(role=User.ROLE_ADMIN)
            for admin_user in admins:
                notify(
                    user=admin_user,
                    title=f"🚨 CRITICAL SOS ALERT #{sos_alert.id}",
                    message=f"Tourist {request.user.email} triggered an emergency SOS: '{sos_alert.alert_message}'.",
                    notification_type=Notification.TYPE_SOS,
                    related_incident=incident,
                )

            # Confirm notification for the tourist
            notify(
                user=request.user,
                title="SOS Alert Received",
                message="Your emergency alert has been recorded in the system. Responders have been notified.",
                notification_type=Notification.TYPE_SOS,
                related_incident=incident,
            )

        return Response(
            {
                "message": "SOS alert recorded successfully.",
                "alert": SOSAlertDetailSerializer(sos_alert).data,
            },
            status=status.HTTP_201_CREATED,
        )


class SOSDetailAPIView(APIView):
    permission_classes = [IsTourist]

    def get(self, request, alert_id):
        alert = get_object_or_404(SOSAlert, id=alert_id)
        # Check permissions: owner or admin
        if alert.tourist != request.user and not request.user.is_admin_role:
            raise Http404("Alert not found.")
        return Response(SOSAlertDetailSerializer(alert).data)


class SOSCancelAPIView(APIView):
    permission_classes = [IsTourist]

    def post(self, request, alert_id):
        alert = get_object_or_404(SOSAlert, id=alert_id, tourist=request.user)
        reason = request.data.get("reason", "").strip() or "Tourist cancelled accidental SOS"

        try:
            transition_incident_status(
                incident=alert.incident,
                new_status=Incident.STATUS_CANCELLED,
                user=request.user,
                note=reason,
                ip_address=request.META.get("REMOTE_ADDR", ""),
            )
            alert.refresh_from_db()
            return Response(
                {"message": "SOS alert cancelled.", "alert": SOSAlertDetailSerializer(alert).data},
                status=status.HTTP_200_OK,
            )
        except Exception as e:
            return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)
