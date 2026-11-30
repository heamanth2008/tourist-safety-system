from django.urls import path
from . import views

app_name = "emergency"

urlpatterns = [
    path("emergency/sos/", views.sos_trigger_view, name="sos_trigger"),
    path("emergency/sos/<int:alert_id>/status/", views.sos_status_view, name="sos_status"),
    # API endpoints
    path("api/sos/create/", views.SOSCreateAPIView.as_view(), name="api_sos_create"),
    path("api/sos/<int:alert_id>/", views.SOSDetailAPIView.as_view(), name="api_sos_detail"),
    path("api/sos/<int:alert_id>/cancel/", views.SOSCancelAPIView.as_view(), name="api_sos_cancel"),
]
