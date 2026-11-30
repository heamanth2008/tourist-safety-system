from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static
from accounts import views as account_views

urlpatterns = [
    # Built-in developer Django admin
    path("django-admin/", admin.site.urls),

    # Core public landing and informational routes
    path("", include("core.urls")),

    # Authentication routes
    path("auth/", include("accounts.urls")),

    # Tourist modules (Profile, Contacts, Dashboard, Location, SOS, Incidents, Notifications)
    path("tourist/dashboard/", account_views.tourist_dashboard, name="tourist_dashboard"),
    path("tourist/", include("tourists.urls")),
    path("tourist/", include("locations.urls")),
    path("", include("emergency.urls")),
    path("", include("incidents.urls")),
    path("", include("notifications.urls")),

    # Admin Panel routes & Analytics
    path("", include("analytics.urls")),

    # Response Team routes
    path("response/", include("teams.urls")),
]

handler400 = "core.views.bad_request_view"
handler403 = "core.views.permission_denied_view"
handler404 = "core.views.page_not_found_view"
handler500 = "core.views.server_error_view"

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
