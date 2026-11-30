from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.utils import timezone
from django.http import Http404
from django.db import transaction
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from accounts.models import User
from accounts.decorators import tourist_required
from core.permissions import IsTourist, IsOwnerOrAdmin
from core.models import AuditLog
from notifications.services import notify
from notifications.models import Notification
from locations.models import Location
from .models import Incident, StatusHistory
from .forms import IncidentReportForm
from .serializers import IncidentSerializer


@tourist_required
def report_incident_view(request):
    profile = getattr(request.user, "tourist_profile", None)
    initial_contact = profile.mobile_number if profile else ""

    if request.method == "POST":
        form = IncidentReportForm(request.POST, request.FILES)
        if form.is_valid():
            with transaction.atomic():
                incident = form.save(commit=False)
                incident.tourist = request.user
                incident.status = Incident.STATUS_PENDING
                incident.priority = Incident.PRIORITY_MEDIUM
                incident.save()

                # If coordinates given, save location record
                if incident.latitude and incident.longitude:
                    Location.objects.create(
                        tourist=request.user,
                        latitude=incident.latitude,
                        longitude=incident.longitude,
                        source=Location.SOURCE_INCIDENT,
                    )

                # Initial status history
                StatusHistory.objects.create(
                    incident=incident,
                    old_status=Incident.STATUS_PENDING,
                    new_status=Incident.STATUS_PENDING,
                    changed_by=request.user,
                    note="Incident reported by tourist.",
                )

                # Audit Log
                AuditLog.objects.create(
                    user=request.user,
                    action="INCIDENT_REPORTED",
                    entity_type="Incident",
                    entity_id=str(incident.id),
                    details=f"Incident '{incident.title}' reported.",
                    ip_address=request.META.get("REMOTE_ADDR", ""),
                )

                # Notify Admins
                for admin in User.objects.filter(role=User.ROLE_ADMIN):
                    notify(
                        user=admin,
                        title=f"New Incident #{incident.id}: {incident.title}",
                        message=f"Reported by {request.user.email} [{incident.get_incident_type_display()}].",
                        notification_type=Notification.TYPE_INCIDENT,
                        related_incident=incident,
                    )

            messages.success(request, f"Incident report #{incident.id} recorded. Our coordination team has been notified.")
            return redirect("incidents:detail", incident_id=incident.id)
    else:
        form = IncidentReportForm(initial={"contact_info": initial_contact, "incident_datetime": timezone.now().strftime("%Y-%m-%dT%H:%M")})

    return render(request, "tourist/report_incident.html", {"form": form})


@tourist_required
def incident_history_view(request):
    incidents = Incident.objects.filter(tourist=request.user).order_by("-created_at")
    return render(request, "tourist/history.html", {"incidents": incidents})


@tourist_required
def incident_detail_view(request, incident_id):
    incident = get_object_or_404(Incident, id=incident_id, tourist=request.user)
    status_history = incident.status_history.all()
    assigned_team = None
    active_assignment = incident.assignments.filter(
        assignment_status__in=["ASSIGNED", "ACCEPTED", "IN_PROGRESS"]
    ).first()
    if active_assignment:
        assigned_team = active_assignment.team

    return render(
        request,
        "tourist/incident_detail.html",
        {
            "incident": incident,
            "status_history": status_history,
            "assigned_team": assigned_team,
        },
    )


@tourist_required
def incident_edit_view(request, incident_id):
    incident = get_object_or_404(Incident, id=incident_id, tourist=request.user)
    # Tourists may edit only while status is PENDING per Section 6.6
    if incident.status != Incident.STATUS_PENDING:
        messages.error(request, "This incident can no longer be edited as response handling has already started.")
        return redirect("incidents:detail", incident_id=incident.id)

    if request.method == "POST":
        form = IncidentReportForm(request.POST, request.FILES, instance=incident)
        if form.is_valid():
            form.save()
            messages.success(request, "Incident details updated.")
            return redirect("incidents:detail", incident_id=incident.id)
    else:
        form = IncidentReportForm(instance=incident)

    return render(request, "tourist/report_incident.html", {"form": form, "is_edit": True, "incident": incident})


# --- DRF API Views for Incidents ---

class IncidentListCreateAPIView(APIView):
    permission_classes = [IsTourist]

    def get(self, request):
        incidents = Incident.objects.filter(tourist=request.user).order_by("-created_at")
        serializer = IncidentSerializer(incidents, many=True)
        return Response(serializer.data)

    def post(self, request):
        serializer = IncidentSerializer(data=request.data)
        if serializer.is_valid():
            with transaction.atomic():
                incident = serializer.save(tourist=request.user, status=Incident.STATUS_PENDING)
                StatusHistory.objects.create(
                    incident=incident,
                    old_status=Incident.STATUS_PENDING,
                    new_status=Incident.STATUS_PENDING,
                    changed_by=request.user,
                    note="Incident created via API.",
                )
            return Response(IncidentSerializer(incident).data, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class IncidentDetailAPIView(APIView):
    permission_classes = [IsOwnerOrAdmin]

    def get_object(self, incident_id, user):
        incident = get_object_or_404(Incident, id=incident_id)
        if incident.tourist != user and not user.is_admin_role:
            raise Http404("Incident not found.")
        return incident

    def get(self, request, incident_id):
        incident = self.get_object(incident_id, request.user)
        return Response(IncidentSerializer(incident).data)

    def put(self, request, incident_id):
        incident = self.get_object(incident_id, request.user)
        if incident.status != Incident.STATUS_PENDING and not request.user.is_admin_role:
            return Response({"error": "Cannot edit incident once in progress."}, status=status.HTTP_400_BAD_REQUEST)
        serializer = IncidentSerializer(incident, data=request.data, partial=True)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
