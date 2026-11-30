import csv
import json
from datetime import timedelta
from django.shortcuts import render
from django.http import HttpResponse
from django.utils import timezone
from django.db.models import Count, Avg, F, ExpressionWrapper, fields
from rest_framework.views import APIView
from rest_framework.response import Response
from accounts.models import User
from accounts.decorators import admin_required
from core.permissions import IsAdminRole
from core.models import AuditLog
from incidents.models import Incident
from emergency.models import SOSAlert


def get_analytics_data():
    """Calculates all metrics and datasets purely from live database records."""
    total_tourists = User.objects.filter(role=User.ROLE_TOURIST).count()
    total_incidents = Incident.objects.count()
    total_sos = SOSAlert.objects.count()

    pending_count = Incident.objects.filter(status=Incident.STATUS_PENDING).count()
    acknowledged_count = Incident.objects.filter(status=Incident.STATUS_ACKNOWLEDGED).count()
    assigned_count = Incident.objects.filter(status=Incident.STATUS_ASSIGNED).count()
    responding_count = Incident.objects.filter(status=Incident.STATUS_RESPONDING).count()
    resolved_count = Incident.objects.filter(status=Incident.STATUS_RESOLVED).count()
    closed_count = Incident.objects.filter(status=Incident.STATUS_CLOSED).count()
    cancelled_count = Incident.objects.filter(status=Incident.STATUS_CANCELLED).count()

    # Calculate average acknowledgement time (in minutes) for SOS alerts
    ack_sos = SOSAlert.objects.filter(acknowledged_at__isnull=False)
    if ack_sos.exists():
        total_seconds = sum(
            (sos.acknowledged_at - sos.created_at).total_seconds()
            for sos in ack_sos
        )
        avg_ack_minutes = round((total_seconds / ack_sos.count()) / 60.0, 1)
    else:
        avg_ack_minutes = 0.0

    # Incidents by Category
    category_counts = (
        Incident.objects.values("incident_type")
        .annotate(count=Count("id"))
        .order_by("-count")
    )
    categories_map = dict(Incident.TYPE_CHOICES)
    cat_labels = [categories_map.get(c["incident_type"], c["incident_type"]) for c in category_counts]
    cat_values = [c["count"] for c in category_counts]

    # Incidents by Status
    status_counts = (
        Incident.objects.values("status")
        .annotate(count=Count("id"))
        .order_by("status")
    )
    status_map = dict(Incident.STATUS_CHOICES)
    status_labels = [status_map.get(s["status"], s["status"]) for s in status_counts]
    status_values = [s["count"] for s in status_counts]

    # 30-day timeline trend
    now = timezone.now()
    thirty_days_ago = now - timedelta(days=30)
    timeline_counts = (
        Incident.objects.filter(created_at__gte=thirty_days_ago)
        .values("created_at__date")
        .annotate(count=Count("id"))
        .order_by("created_at__date")
    )
    trend_labels = [str(t["created_at__date"]) for t in timeline_counts]
    trend_values = [t["count"] for t in timeline_counts]

    return {
        "total_tourists": total_tourists,
        "total_incidents": total_incidents,
        "total_sos": total_sos,
        "pending_count": pending_count,
        "acknowledged_count": acknowledged_count,
        "assigned_count": assigned_count,
        "responding_count": responding_count,
        "resolved_count": resolved_count,
        "closed_count": closed_count,
        "cancelled_count": cancelled_count,
        "avg_ack_minutes": avg_ack_minutes,
        "cat_labels_json": json.dumps(cat_labels),
        "cat_values_json": json.dumps(cat_values),
        "status_labels_json": json.dumps(status_labels),
        "status_values_json": json.dumps(status_values),
        "trend_labels_json": json.dumps(trend_labels),
        "trend_values_json": json.dumps(trend_values),
    }


@admin_required
def admin_reports_view(request):
    data = get_analytics_data()
    return render(request, "admin_panel/reports.html", {"data": data})


@admin_required
def export_incidents_csv_view(request):
    """Secure, audit-logged CSV export of all recorded incidents per Section 6.9."""
    response = HttpResponse(content_type="text/csv")
    filename = f"incidents_export_{timezone.now().strftime('%Y%m%d_%H%M%S')}.csv"
    response["Content-Disposition"] = f'attachment; filename="{filename}"'

    writer = csv.writer(response)
    writer.writerow([
        "Incident ID",
        "Type",
        "Title",
        "Tourist Email",
        "Priority",
        "Status",
        "Latitude",
        "Longitude",
        "Location Description",
        "Reported Time",
        "Resolved Time",
        "Resolution Notes",
    ])

    incidents = Incident.objects.select_related("tourist").order_by("-created_at")
    for inc in incidents:
        writer.writerow([
            inc.id,
            inc.get_incident_type_display(),
            inc.title,
            inc.tourist.email,
            inc.get_priority_display(),
            inc.get_status_display(),
            inc.latitude or "",
            inc.longitude or "",
            inc.location_text,
            inc.created_at.strftime("%Y-%m-%d %H:%M:%S"),
            inc.resolved_at.strftime("%Y-%m-%d %H:%M:%S") if inc.resolved_at else "",
            inc.resolution_notes,
        ])

    # Log to AuditLog
    AuditLog.objects.create(
        user=request.user,
        action="INCIDENTS_CSV_EXPORTED",
        entity_type="Incident",
        details=f"Exported {incidents.count()} records to CSV.",
        ip_address=request.META.get("REMOTE_ADDR", ""),
    )

    return response


class AdminAnalyticsAPIView(APIView):
    permission_classes = [IsAdminRole]

    def get(self, request):
        data = get_analytics_data()
        return Response({
            "total_tourists": data["total_tourists"],
            "total_incidents": data["total_incidents"],
            "total_sos": data["total_sos"],
            "pending_count": data["pending_count"],
            "assigned_count": data["assigned_count"],
            "responding_count": data["responding_count"],
            "resolved_count": data["resolved_count"],
            "avg_acknowledgement_minutes": data["avg_ack_minutes"],
        })
