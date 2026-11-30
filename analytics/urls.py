from django.urls import path
from . import views

app_name = "analytics"

urlpatterns = [
    path("panel/reports/", views.admin_reports_view, name="reports"),
    path("panel/reports/export-csv/", views.export_incidents_csv_view, name="export_csv"),
    path("api/admin/analytics/", views.AdminAnalyticsAPIView.as_view(), name="api_analytics"),
]
