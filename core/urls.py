from django.urls import path
from . import views
from . import admin_views
from . import admin_api

app_name = "core"

urlpatterns = [
    # Public views
    path("", views.landing, name="landing"),
    path("about/", views.about, name="about"),
    path("features/", views.features, name="features"),
    path("contact/", views.contact, name="contact"),
    path("privacy/", views.privacy, name="privacy"),
    path("health/", views.health_check, name="health_check"),

    # Admin Panel Views
    path("panel/dashboard/", admin_views.admin_dashboard_view, name="admin_dashboard"),
    path("panel/incidents/", admin_views.admin_incident_queue_view, name="admin_incidents"),
    path("panel/incidents/<int:incident_id>/", admin_views.admin_incident_detail_view, name="admin_incident_detail"),
    path("panel/incidents/<int:incident_id>/assign/", admin_views.admin_assign_team_view, name="admin_assign_team"),
    path("panel/incidents/<int:incident_id>/status/", admin_views.admin_status_update_view, name="admin_status_update"),
    path("panel/tourists/", admin_views.admin_tourists_list_view, name="admin_tourists"),
    path("panel/tourists/<int:user_id>/toggle-active/", admin_views.admin_toggle_user_active_view, name="admin_toggle_active"),
    path("panel/teams/", admin_views.admin_teams_list_view, name="admin_teams"),
    path("panel/locations/", admin_views.admin_location_monitoring_view, name="admin_locations"),
    path("panel/audit-logs/", admin_views.admin_audit_logs_view, name="admin_audit_logs"),

    # Admin REST API endpoints
    path("api/admin/incidents/", admin_api.AdminQueueAPIView.as_view(), name="api_admin_queue"),
    path("api/admin/assign-team/", admin_api.AdminAssignTeamAPIView.as_view(), name="api_admin_assign_team"),
    path("api/admin/incident-status/", admin_api.AdminIncidentStatusAPIView.as_view(), name="api_admin_status_update"),
    path("api/admin/active-locations/", admin_api.AdminActiveLocationsAPIView.as_view(), name="api_admin_active_locations"),
]
