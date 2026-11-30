from django.urls import path
from . import views

app_name = "incidents"

urlpatterns = [
    path("incidents/report/", views.report_incident_view, name="report"),
    path("incidents/history/", views.incident_history_view, name="history"),
    path("incidents/<int:incident_id>/", views.incident_detail_view, name="detail"),
    path("incidents/<int:incident_id>/edit/", views.incident_edit_view, name="edit"),
    # API endpoints
    path("api/incidents/", views.IncidentListCreateAPIView.as_view(), name="api_list_create"),
    path("api/incidents/<int:incident_id>/", views.IncidentDetailAPIView.as_view(), name="api_detail"),
]
