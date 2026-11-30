from datetime import timedelta
from django.shortcuts import render, get_object_or_404, redirect
from django.contrib import messages
from django.core.paginator import Paginator
from django.utils import timezone
from django.db import transaction
from django.db.models import Q
from accounts.models import User
from accounts.decorators import admin_required
from incidents.models import Incident, StatusHistory
from emergency.models import SOSAlert
from teams.models import ResponseTeam, IncidentAssignment, ResponseNote
from locations.models import Location, SharingSession
from core.models import AuditLog
from core.lifecycle import transition_incident_status
from notifications.services import notify
from notifications.models import Notification


@admin_required
def admin_dashboard_view(request):
    unack_sos_count = SOSAlert.objects.filter(status=SOSAlert.STATUS_PENDING).count()
    active_incidents_count = Incident.objects.filter(
        status__in=[Incident.STATUS_PENDING, Incident.STATUS_ACKNOWLEDGED, Incident.STATUS_ASSIGNED, Incident.STATUS_RESPONDING]
    ).count()
    available_teams_count = ResponseTeam.objects.filter(availability_status=ResponseTeam.STATUS_AVAILABLE).count()

    recent_alerts = SOSAlert.objects.select_related("tourist", "incident").order_by("-created_at")[:5]
    recent_incidents = Incident.objects.select_related("tourist").order_by("-created_at")[:5]

    return render(
        request,
        "admin_panel/dashboard.html",
        {
            "unack_sos_count": unack_sos_count,
            "active_incidents_count": active_incidents_count,
            "available_teams_count": available_teams_count,
            "recent_alerts": recent_alerts,
            "recent_incidents": recent_incidents,
        },
    )


@admin_required
def admin_incident_queue_view(request):
    qs = Incident.objects.select_related("tourist", "tourist__tourist_profile", "sos_alert").all()

    # Search query
    q = request.GET.get("q", "").strip()
    if q:
        qs = qs.filter(
            Q(title__icontains=q) |
            Q(description__icontains=q) |
            Q(tourist__email__icontains=q) |
            Q(location_text__icontains=q)
        )

    # Status filter
    status_filter = request.GET.get("status", "").strip()
    if status_filter:
        qs = qs.filter(status=status_filter)

    # Priority filter
    priority_filter = request.GET.get("priority", "").strip()
    if priority_filter:
        qs = qs.filter(priority=priority_filter)

    # Category filter
    category_filter = request.GET.get("category", "").strip()
    if category_filter:
        qs = qs.filter(incident_type=category_filter)

    # Order: unacknowledged pending SOS first, then newest
    qs = qs.order_by(
        "-priority",
        "-created_at",
    )

    paginator = Paginator(qs, 15)
    page_number = request.GET.get("page", 1)
    page_obj = paginator.get_page(page_number)

    return render(
        request,
        "admin_panel/incidents.html",
        {
            "page_obj": page_obj,
            "status_choices": Incident.STATUS_CHOICES,
            "priority_choices": Incident.PRIORITY_CHOICES,
            "category_choices": Incident.TYPE_CHOICES,
            "selected_status": status_filter,
            "selected_priority": priority_filter,
            "selected_category": category_filter,
            "search_query": q,
        },
    )


@admin_required
def admin_incident_detail_view(request, incident_id):
    incident = get_object_or_404(
        Incident.objects.select_related("tourist", "tourist__tourist_profile", "sos_alert"),
        id=incident_id,
    )

    available_teams = ResponseTeam.objects.all().order_by("availability_status", "team_name")
    status_history = incident.status_history.select_related("changed_by").all()
    assignments = incident.assignments.select_related("team", "assigned_by").all()
    response_notes = incident.response_notes.select_related("author", "team").all()

    # Calculate location age
    loc_age_str = "N/A"
    if incident.incident_datetime:
        age_delta = timezone.now() - incident.incident_datetime
        minutes = int(age_delta.total_seconds() / 60)
        if minutes < 60:
            loc_age_str = f"{minutes} min ago"
        else:
            loc_age_str = f"{int(minutes / 60)} hr {minutes % 60} min ago"

    return render(
        request,
        "admin_panel/incident_detail.html",
        {
            "incident": incident,
            "available_teams": available_teams,
            "status_history": status_history,
            "assignments": assignments,
            "response_notes": response_notes,
            "loc_age_str": loc_age_str,
            "status_choices": Incident.STATUS_CHOICES,
            "priority_choices": Incident.PRIORITY_CHOICES,
        },
    )


@admin_required
def admin_assign_team_view(request, incident_id):
    if request.method != "POST":
        return redirect("core:admin_incident_detail", incident_id=incident_id)

    incident = get_object_or_404(Incident, id=incident_id)
    team_id = request.POST.get("team_id")
    override = request.POST.get("override_busy") == "on"
    notes = request.POST.get("notes", "").strip()

    team = get_object_or_404(ResponseTeam, id=team_id)

    if team.availability_status != ResponseTeam.STATUS_AVAILABLE and not override:
        messages.error(request, f"Team '{team.team_name}' is currently {team.get_availability_status_display()}. Check 'Override' to dispatch anyway.")
        return redirect("core:admin_incident_detail", incident_id=incident_id)

    with transaction.atomic():
        # Mark previous active assignments as REASSIGNED
        IncidentAssignment.objects.filter(
            incident=incident,
            assignment_status__in=[IncidentAssignment.STATUS_ASSIGNED, IncidentAssignment.STATUS_ACCEPTED, IncidentAssignment.STATUS_IN_PROGRESS],
        ).update(assignment_status=IncidentAssignment.STATUS_REASSIGNED)

        # Create new assignment
        assignment = IncidentAssignment.objects.create(
            incident=incident,
            team=team,
            assigned_by=request.user,
            assigned_at=timezone.now(),
            assignment_status=IncidentAssignment.STATUS_ASSIGNED,
            notes=notes,
        )

        # Transition status to ASSIGNED if currently PENDING or ACKNOWLEDGED
        if incident.status in (Incident.STATUS_PENDING, Incident.STATUS_ACKNOWLEDGED):
            transition_incident_status(
                incident=incident,
                new_status=Incident.STATUS_ASSIGNED,
                user=request.user,
                note=f"Dispatched to team: {team.team_name}. Notes: {notes}",
                ip_address=request.META.get("REMOTE_ADDR", ""),
            )

        # Update team availability to BUSY
        team.availability_status = ResponseTeam.STATUS_BUSY
        team.save(update_fields=["availability_status"])

        # Notify team user
        notify(
            user=team.user,
            title=f"🚨 New Incident Assignment: #{incident.id}",
            message=f"You have been assigned to incident '{incident.title}' ({incident.get_priority_display()} Priority).",
            notification_type=Notification.TYPE_ASSIGNMENT,
            related_incident=incident,
        )

        # Audit log
        AuditLog.objects.create(
            user=request.user,
            action="TEAM_ASSIGNED",
            entity_type="IncidentAssignment",
            entity_id=str(assignment.id),
            details=f"Team {team.team_name} assigned to Incident #{incident.id}.",
            ip_address=request.META.get("REMOTE_ADDR", ""),
        )

    messages.success(request, f"Response team '{team.team_name}' assigned to incident #{incident.id}.")
    return redirect("core:admin_incident_detail", incident_id=incident.id)


@admin_required
def admin_status_update_view(request, incident_id):
    if request.method != "POST":
        return redirect("core:admin_incident_detail", incident_id=incident_id)

    incident = get_object_or_404(Incident, id=incident_id)
    new_status = request.POST.get("status")
    new_priority = request.POST.get("priority")
    note = request.POST.get("note", "").strip()

    try:
        # Update priority if changed
        if new_priority and new_priority != incident.priority:
            old_p = incident.priority
            incident.priority = new_priority
            incident.save(update_fields=["priority"])
            AuditLog.objects.create(
                user=request.user,
                action="PRIORITY_CHANGED",
                entity_type="Incident",
                entity_id=str(incident.id),
                details=f"Priority changed from {old_p} to {new_priority}.",
            )

        # Update status if changed
        if new_status and new_status != incident.status:
            transition_incident_status(
                incident=incident,
                new_status=new_status,
                user=request.user,
                note=note,
                ip_address=request.META.get("REMOTE_ADDR", ""),
            )

        messages.success(request, f"Incident #{incident.id} updated successfully.")
    except Exception as e:
        messages.error(request, f"Status update failed: {str(e)}")

    return redirect("core:admin_incident_detail", incident_id=incident.id)


@admin_required
def admin_tourists_list_view(request):
    tourists = User.objects.filter(role=User.ROLE_TOURIST).select_related("tourist_profile").order_by("-created_at")

    q = request.GET.get("q", "").strip()
    if q:
        tourists = tourists.filter(
            Q(email__icontains=q) |
            Q(tourist_profile__full_name__icontains=q) |
            Q(tourist_profile__mobile_number__icontains=q)
        )

    return render(request, "admin_panel/tourists.html", {"tourists": tourists, "query": q})


@admin_required
def admin_toggle_user_active_view(request, user_id):
    if request.method == "POST":
        target_user = get_object_or_404(User, id=user_id)
        if target_user.is_superuser:
            messages.error(request, "Cannot deactivate a superuser account.")
            return redirect("core:admin_tourists")

        target_user.is_active = not target_user.is_active
        target_user.save(update_fields=["is_active"])

        state_str = "activated" if target_user.is_active else "deactivated"
        AuditLog.objects.create(
            user=request.user,
            action=f"USER_{state_str.upper()}",
            entity_type="User",
            entity_id=str(target_user.id),
            details=f"User {target_user.email} was {state_str}.",
        )
        messages.success(request, f"User {target_user.email} has been {state_str}.")

    return redirect("core:admin_tourists")


@admin_required
def admin_teams_list_view(request):
    teams = ResponseTeam.objects.select_related("user").all().order_by("team_name")

    if request.method == "POST":
        team_name = request.POST.get("team_name", "").strip()
        email = request.POST.get("email", "").strip().lower()
        contact_number = request.POST.get("contact_number", "").strip()
        password = request.POST.get("password", "").strip()

        if User.objects.filter(email=email).exists():
            messages.error(request, "A user account with this email already exists.")
        elif not team_name or not contact_number or not password:
            messages.error(request, "All fields are required to register a response team.")
        else:
            with transaction.atomic():
                user = User.objects.create_user(
                    email=email,
                    password=password,
                    role=User.ROLE_RESPONSE_TEAM,
                )
                team = ResponseTeam.objects.create(
                    user=user,
                    team_name=team_name,
                    contact_number=contact_number,
                    availability_status=ResponseTeam.STATUS_AVAILABLE,
                )
                AuditLog.objects.create(
                    user=request.user,
                    action="TEAM_CREATED",
                    entity_type="ResponseTeam",
                    entity_id=str(team.id),
                    details=f"Response team {team.team_name} created.",
                )
            messages.success(request, f"Response team '{team_name}' registered successfully.")
            return redirect("core:admin_teams")

    return render(request, "admin_panel/teams.html", {"teams": teams})


@admin_required
def admin_location_monitoring_view(request):
    # Only show tourists with an active sharing session or an active SOS alert per Section 6.9 & Section 10
    active_sessions = SharingSession.objects.filter(is_active=True).select_related("tourist")
    active_session_user_ids = active_sessions.values_list("tourist_id", flat=True)

    active_sos_alerts = SOSAlert.objects.filter(
        status__in=[SOSAlert.STATUS_PENDING, SOSAlert.STATUS_ACKNOWLEDGED, SOSAlert.STATUS_RESPONDING]
    ).select_related("tourist")
    active_sos_user_ids = active_sos_alerts.values_list("tourist_id", flat=True)

    authorized_user_ids = set(active_session_user_ids) | set(active_sos_user_ids)

    # Fetch newest location for each authorized user
    active_markers = []
    for uid in authorized_user_ids:
        loc = Location.objects.filter(tourist_id=uid).order_by("-recorded_at").first()
        if loc:
            user = User.objects.get(id=uid)
            profile = getattr(user, "tourist_profile", None)
            is_sos = uid in active_sos_user_ids
            active_markers.append({
                "id": loc.id,
                "lat": float(loc.latitude),
                "lon": float(loc.longitude),
                "tourist_name": profile.full_name if profile else user.email,
                "recorded_at": loc.recorded_at.strftime("%H:%M:%S"),
                "is_sos": is_sos,
            })

    return render(request, "admin_panel/location_map.html", {"active_markers": active_markers})


@admin_required
def admin_audit_logs_view(request):
    logs = AuditLog.objects.select_related("user").all().order_by("-created_at")

    action_filter = request.GET.get("action", "").strip()
    if action_filter:
        logs = logs.filter(action__icontains=action_filter)

    paginator = Paginator(logs, 25)
    page_number = request.GET.get("page", 1)
    page_obj = paginator.get_page(page_number)

    return render(request, "admin_panel/audit_logs.html", {"page_obj": page_obj, "action_filter": action_filter})
