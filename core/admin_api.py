from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.db import transaction
from core.permissions import IsAdminRole
from core.models import AuditLog
from core.lifecycle import transition_incident_status
from incidents.models import Incident
from emergency.models import SOSAlert
from teams.models import ResponseTeam, IncidentAssignment
from locations.models import Location, SharingSession
from accounts.models import User
from notifications.services import notify
from notifications.models import Notification


class AdminQueueAPIView(APIView):
    permission_classes = [IsAdminRole]

    def get(self, request):
        incidents = Incident.objects.select_related("tourist", "tourist__tourist_profile", "sos_alert").order_by("-priority", "-created_at")[:50]
        data = [
            {
                "id": inc.id,
                "title": inc.title,
                "category": inc.incident_type,
                "priority": inc.priority,
                "status": inc.status,
                "tourist_email": inc.tourist.email,
                "tourist_name": getattr(getattr(inc.tourist, "tourist_profile", None), "full_name", ""),
                "is_sos": hasattr(inc, "sos_alert") and inc.sos_alert is not None,
                "created_at": inc.created_at.isoformat(),
            }
            for inc in incidents
        ]
        return Response(data)


class AdminAssignTeamAPIView(APIView):
    permission_classes = [IsAdminRole]

    def post(self, request):
        incident_id = request.data.get("incident_id")
        team_id = request.data.get("team_id")
        notes = request.data.get("notes", "").strip()

        incident = get_object_or_404(Incident, id=incident_id)
        team = get_object_or_404(ResponseTeam, id=team_id)

        with transaction.atomic():
            # Mark previous active assignments as REASSIGNED
            IncidentAssignment.objects.filter(
                incident=incident,
                assignment_status__in=[IncidentAssignment.STATUS_ASSIGNED, IncidentAssignment.STATUS_ACCEPTED, IncidentAssignment.STATUS_IN_PROGRESS],
            ).update(assignment_status=IncidentAssignment.STATUS_REASSIGNED)

            assignment = IncidentAssignment.objects.create(
                incident=incident,
                team=team,
                assigned_by=request.user,
                assigned_at=timezone.now(),
                assignment_status=IncidentAssignment.STATUS_ASSIGNED,
                notes=notes,
            )

            if incident.status in (Incident.STATUS_PENDING, Incident.STATUS_ACKNOWLEDGED):
                transition_incident_status(
                    incident=incident,
                    new_status=Incident.STATUS_ASSIGNED,
                    user=request.user,
                    note=f"Assigned to team {team.team_name} via API.",
                )

            team.availability_status = ResponseTeam.STATUS_BUSY
            team.save(update_fields=["availability_status"])

            notify(
                user=team.user,
                title=f"Incident Assignment: #{incident.id}",
                message=f"Assigned to '{incident.title}' ({incident.get_priority_display()} priority).",
                notification_type=Notification.TYPE_ASSIGNMENT,
                related_incident=incident,
            )

        return Response({"message": "Team assigned successfully.", "assignment_id": assignment.id})


class AdminIncidentStatusAPIView(APIView):
    permission_classes = [IsAdminRole]

    def put(self, request):
        incident_id = request.data.get("incident_id")
        new_status = request.data.get("status")
        note = request.data.get("note", "").strip()

        incident = get_object_or_404(Incident, id=incident_id)

        try:
            transition_incident_status(
                incident=incident,
                new_status=new_status,
                user=request.user,
                note=note,
                ip_address=request.META.get("REMOTE_ADDR", ""),
            )
            return Response({"message": f"Incident status transitioned to {new_status}."})
        except Exception as e:
            return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)


class AdminActiveLocationsAPIView(APIView):
    permission_classes = [IsAdminRole]

    def get(self, request):
        active_sessions = SharingSession.objects.filter(is_active=True).values_list("tourist_id", flat=True)
        active_sos = SOSAlert.objects.filter(
            status__in=[SOSAlert.STATUS_PENDING, SOSAlert.STATUS_ACKNOWLEDGED, SOSAlert.STATUS_RESPONDING]
        ).values_list("tourist_id", flat=True)

        user_ids = set(active_sessions) | set(active_sos)
        markers = []

        for uid in user_ids:
            loc = Location.objects.filter(tourist_id=uid).order_by("-recorded_at").first()
            if loc:
                user = User.objects.get(id=uid)
                markers.append({
                    "user_id": uid,
                    "email": user.email,
                    "lat": float(loc.latitude),
                    "lon": float(loc.longitude),
                    "recorded_at": loc.recorded_at.isoformat(),
                    "is_sos": uid in active_sos,
                })
        return Response(markers)
