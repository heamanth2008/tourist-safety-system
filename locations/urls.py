from django.urls import path
from . import views

app_name = "locations"

urlpatterns = [
    path("location/", views.location_dashboard_view, name="dashboard"),
    # API endpoints
    path("api/location/start/", views.StartSharingAPIView.as_view(), name="api_start_sharing"),
    path("api/location/share/", views.ShareLocationAPIView.as_view(), name="api_share_location"),
    path("api/location/stop-sharing/", views.StopSharingAPIView.as_view(), name="api_stop_sharing"),
    path("api/location/latest/", views.LatestLocationAPIView.as_view(), name="api_latest_location"),
]
