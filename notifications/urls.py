from django.urls import path
from . import views

app_name = "notifications"

urlpatterns = [
    path("notifications/", views.notifications_view, name="list"),
    # API endpoints
    path("api/notifications/unread-count/", views.UnreadCountAPIView.as_view(), name="api_unread_count"),
    path("api/notifications/", views.NotificationListAPIView.as_view(), name="api_list"),
    path("api/notifications/<int:notification_id>/read/", views.MarkNotificationReadAPIView.as_view(), name="api_mark_read"),
    path("api/notifications/read-all/", views.MarkAllReadAPIView.as_view(), name="api_read_all"),
]
