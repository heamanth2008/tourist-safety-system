from django.urls import path
from . import views

app_name = "teams"

urlpatterns = [
    path("dashboard/", views.team_dashboard_view, name="dashboard"),
    path("incidents/<int:incident_id>/", views.team_incident_detail_view, name="incident_detail"),
    path("assignments/<int:assignment_id>/accept/", views.team_accept_assignment_view, name="accept_assignment"),
    path("assignments/<int:assignment_id>/decline/", views.team_decline_assignment_view, name="decline_assignment"),
    path("incidents/<int:incident_id>/status/", views.team_update_status_view, name="update_status"),
    path("incidents/<int:incident_id>/notes/", views.team_add_note_view, name="add_note"),
    path("history/", views.team_history_view, name="history"),
    # API endpoints
    path("api/team/assignments/", views.TeamAssignmentsAPIView.as_view(), name="api_assignments"),
    path("api/team/incidents/<int:incident_id>/", views.TeamIncidentDetailAPIView.as_view(), name="api_incident_detail"),
    path("api/team/update-status/", views.TeamUpdateStatusAPIView.as_view(), name="api_update_status"),
    path("api/team/response-notes/", views.TeamResponseNotesAPIView.as_view(), name="api_response_notes"),
    path("api/team/assignments/<int:assignment_id>/accept/", views.TeamAcceptAssignmentAPIView.as_view(), name="api_accept_assignment"),
]
