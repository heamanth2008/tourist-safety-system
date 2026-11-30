from django.shortcuts import render, get_object_or_404, redirect
from django.contrib import messages
from django.http import Http404
from django.utils import timezone
from django.db import transaction
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from accounts.decorators import response_team_required
from core.permissions import IsResponseTeam
from core.models import AuditLog
from core.lifecycle import transition_incident_status
from incidents.models import Incident
from notifications.services import notify
from notifications.models import Notification
from .models import ResponseTeam, IncidentAssignment, ResponseNote
from .serializers import DataMinimizedIncidentSerializer, ResponseNoteSerializer


def get_user_team(user):
    team = getattr(user, "response_team", None)
    if not team:
        raise Http404("Response team profile not configured for this account.")
    return team


@response_team_required
def team_dashboard_view(request):
    team = get_user_team(request.user)

    # Fetch active assignments (ASSIGNED, ACCEPTED, IN_PROGRESS)
    active_assignments = IncidentAssignment.objects.filter(
        team=team,
        assignment_status__in=[IncidentAssignment.STATUS_ASSIGNED, IncidentAssignment.STATUS_ACCEPTED, IncidentAssignment.STATUS_IN_PROGRESS],
    ).select_related("incident", "assigned_by").order_by("-assigned_at")

    return render(
        request,
        "response/dashboard.html",
        {
            "team": team,
            "active_assignments": active_assignments,
        },
    )


@response_team_required
def team_incident_detail_view(request, incident_id):
    team = get_user_team(request.user)

    # Server-side data minimization & authorization check:
    # Must be currently or previously assigned to this team; otherwise 404 per Section 3
    assignment = IncidentAssignment.objects.filter(incident_id=incident_id, team=team).order_by("-assigned_at").first()
    if not assignment:
        raise Http404("Incident not found or not assigned to your unit.")

    incident = assignment.incident
    notes = incident.response_notes.select_related("author", "team").all()

    # Data minimized context:
    profile = getattr(incident.tourist, "tourist_profile", None)
    tourist_name = profile.full_name if profile else "Tourist"
    tourist_contact = incident.contact_info or (profile.mobile_number if profile else "")

    return render(
        request,
        "response/incident_detail.html",
        {
            "team": team,
            "incident": incident,
            "assignment": assignment,
            "notes": notes,
            "tourist_name": tourist_name,
            "tourist_contact": tourist_contact,
        },
    )


@response_team_required
def team_accept_assignment_view(request, assignment_id):
    if request.method != "POST":
        return redirect("teams:dashboard")

    team = get_user_team(request.user)
    assignment = get_object_or_404(IncidentAssignment, id=assignment_id, team=team)

    with transaction.atomic():
        assignment.assignment_status = IncidentAssignment.STATUS_ACCEPTED
        assignment.accepted_at = timezone.now()
        assignment.save(update_fields=["assignment_status", "accepted_at"])

        # Also transition incident to RESPONDING if currently ASSIGNED
        if assignment.incident.status in (Incident.STATUS_PENDING, Incident.STATUS_ACKNOWLEDGED, Incident.STATUS_ASSIGNED):
            transition_incident_status(
                incident=assignment.incident,
                new_status=Incident.STATUS_RESPONDING,
                user=request.user,
                note=f"Assignment accepted by team {team.team_name}. Responders active.",
                ip_address=request.META.get("REMOTE_ADDR", ""),
            )

        AuditLog.objects.create(
            user=request.user,
            action="ASSIGNMENT_ACCEPTED",
            entity_type="IncidentAssignment",
            entity_id=str(assignment.id),
            details=f"Team {team.team_name} accepted assignment #{assignment.id}.",
        )

    messages.success(request, f"Assignment for Incident #{assignment.incident.id} accepted. Field response started.")
    return redirect("teams:incident_detail", incident_id=assignment.incident.id)


@response_team_required
def team_decline_assignment_view(request, assignment_id):
    if request.method != "POST":
        return redirect("teams:dashboard")

    team = get_user_team(request.user)
    assignment = get_object_or_404(IncidentAssignment, id=assignment_id, team=team)
    reason = request.POST.get("reason", "").strip() or "Unavailable / Redeployed"

    with transaction.atomic():
        assignment.assignment_status = IncidentAssignment.STATUS_DECLINED
        assignment.notes = f"Declined: {reason}"
        assignment.save(update_fields=["assignment_status", "notes"])

        # Reset team status to AVAILABLE
        team.availability_status = ResponseTeam.STATUS_AVAILABLE
        team.save(update_fields=["availability_status"])

        # Notify admins
        from accounts.models import User
        for admin in User.objects.filter(role=User.ROLE_ADMIN):
            notify(
                user=admin,
                title=f"⚠️ Assignment Declined: #{assignment.incident.id}",
                message=f"Team {team.team_name} declined assignment. Reason: {reason}",
                notification_type=Notification.TYPE_ASSIGNMENT,
                related_incident=assignment.incident,
            )

        AuditLog.objects.create(
            user=request.user,
            action="ASSIGNMENT_DECLINED",
            entity_type="IncidentAssignment",
            entity_id=str(assignment.id),
            details=f"Team {team.team_name} declined assignment #{assignment.id}. Reason: {reason}",
        )

    messages.warning(request, f"Assignment for Incident #{assignment.incident.id} declined. Coordinators notified.")
    return redirect("teams:dashboard")


@response_team_required
def team_update_status_view(request, incident_id):
    if request.method != "POST":
        return redirect("teams:incident_detail", incident_id=incident_id)

    team = get_user_team(request.user)
    assignment = IncidentAssignment.objects.filter(incident_id=incident_id, team=team).first()
    if not assignment:
        raise Http404("Incident not assigned to your unit.")

    new_status = request.POST.get("status")
    note = request.POST.get("note", "").strip()

    if new_status not in [Incident.STATUS_RESPONDING, Incident.STATUS_RESOLVED]:
        messages.error(request, "Invalid status choice for response team.")
        return redirect("teams:incident_detail", incident_id=incident_id)

    try:
        with transaction.atomic():
            transition_incident_status(
                incident=assignment.incident,
                new_status=new_status,
                user=request.user,
                note=f"[{team.team_name}] {note}",
                ip_address=request.META.get("REMOTE_ADDR", ""),
            )

            if new_status == Incident.STATUS_RESOLVED:
                assignment.assignment_status = IncidentAssignment.STATUS_COMPLETED
                assignment.save(update_fields=["assignment_status"])
                # Free team back to AVAILABLE
                team.availability_status = ResponseTeam.STATUS_AVAILABLE
                team.save(update_fields=["availability_status"])

        messages.success(request, f"Incident status successfully updated to {new_status}.")
    except Exception as e:
        messages.error(request, f"Could not update status: {str(e)}")

    return redirect("teams:incident_detail", incident_id=incident_id)


@response_team_required
def team_add_note_view(request, incident_id):
    if request.method != "POST":
        return redirect("teams:incident_detail", incident_id=incident_id)

    team = get_user_team(request.user)
    assignment = IncidentAssignment.objects.filter(incident_id=incident_id, team=team).first()
    if not assignment:
        raise Http404("Incident not assigned to your unit.")

    note_text = request.POST.get("note", "").strip()
    if note_text:
        ResponseNote.objects.create(
            incident=assignment.incident,
            team=team,
            author=request.user,
            note=note_text,
        )
        messages.success(request, "Field response note added.")

    return redirect("teams:incident_detail", incident_id=incident_id)


@response_team_required
def team_history_view(request):
    team = get_user_team(request.user)
    past_assignments = IncidentAssignment.objects.filter(team=team).select_related("incident").order_by("-assigned_at")
    return render(request, "response/history.html", {"team": team, "assignments": past_assignments})


# --- Response Team REST API Endpoints ---

class TeamAssignmentsAPIView(APIView):
    permission_classes = [IsResponseTeam]

    def get(self, request):
        team = get_user_team(request.user)
        assignments = IncidentAssignment.objects.filter(team=team).select_related("incident")
        data = [
            {
                "assignment_id": a.id,
                "incident_id": a.incident.id,
                "title": a.incident.title,
                "priority": a.incident.priority,
                "status": a.incident.status,
                "assignment_status": a.assignment_status,
                "assigned_at": a.assigned_at.isoformat(),
            }
            for a in assignments
        ]
        return Response(data)


class TeamIncidentDetailAPIView(APIView):
    permission_classes = [IsResponseTeam]

    def get(self, request, incident_id):
        team = get_user_team(request.user)
        assignment = IncidentAssignment.objects.filter(incident_id=incident_id, team=team).first()
        if not assignment:
            raise Http404("Incident not assigned to this team.")
        return Response(DataMinimizedIncidentSerializer(assignment.incident).data)


class TeamUpdateStatusAPIView(APIView):
    permission_classes = [IsResponseTeam]

    def post(self, request):
        team = get_user_team(request.user)
        incident_id = request.data.get("incident_id")
        new_status = request.data.get("status")
        note = request.data.get("note", "").strip()

        assignment = IncidentAssignment.objects.filter(incident_id=incident_id, team=team).first()
        if not assignment:
            raise Http404("Incident not assigned to this team.")

        try:
            with transaction.atomic():
                transition_incident_status(
                    incident=assignment.incident,
                    new_status=new_status,
                    user=request.user,
                    note=f"[{team.team_name}] {note}",
                )
                if new_status == Incident.STATUS_RESOLVED:
                    assignment.assignment_status = IncidentAssignment.STATUS_COMPLETED
                    assignment.save(update_fields=["assignment_status"])
                    team.availability_status = ResponseTeam.STATUS_AVAILABLE
                    team.save(update_fields=["availability_status"])

            return Response({"message": f"Status updated to {new_status}."})
        except Exception as e:
            return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)


class TeamResponseNotesAPIView(APIView):
    permission_classes = [IsResponseTeam]

    def post(self, request):
        team = get_user_team(request.user)
        incident_id = request.data.get("incident_id")
        note_text = request.data.get("note", "").strip()

        assignment = IncidentAssignment.objects.filter(incident_id=incident_id, team=team).first()
        if not assignment:
            raise Http404("Incident not assigned to this team.")

        note = ResponseNote.objects.create(
            incident=assignment.incident,
            team=team,
            author=request.user,
            note=note_text,
        )
        return Response(ResponseNoteSerializer(note).data, status=status.HTTP_201_CREATED)


class TeamAcceptAssignmentAPIView(APIView):
    permission_classes = [IsResponseTeam]

    def post(self, request, assignment_id):
        team = get_user_team(request.user)
        assignment = get_object_or_404(IncidentAssignment, id=assignment_id, team=team)
        assignment.assignment_status = IncidentAssignment.STATUS_ACCEPTED
        assignment.accepted_at = timezone.now()
        assignment.save(update_fields=["assignment_status", "accepted_at"])

        if assignment.incident.status in (Incident.STATUS_PENDING, Incident.STATUS_ACKNOWLEDGED, Incident.STATUS_ASSIGNED):
            transition_incident_status(
                incident=assignment.incident,
                new_status=Incident.STATUS_RESPONDING,
                user=request.user,
                note=f"Accepted by team {team.team_name} via API.",
            )

        return Response({"message": "Assignment accepted.", "assignment_status": assignment.assignment_status})
