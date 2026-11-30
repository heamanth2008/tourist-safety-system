from django.shortcuts import render
from django.http import JsonResponse
from django.db import connection


def landing(request):
    return render(request, "landing.html")


def about(request):
    return render(request, "about.html")


def features(request):
    return render(request, "features.html")


def contact(request):
    return render(request, "contact.html")


def privacy(request):
    return render(request, "privacy.html")


def health_check(request):
    db_ok = False
    try:
        connection.ensure_connection()
        db_ok = True
    except Exception as e:
        db_error = str(e)
    else:
        db_error = None

    status_code = 200 if db_ok else 503
    return JsonResponse(
        {
            "status": "healthy" if db_ok else "unhealthy",
            "database": "connected" if db_ok else "disconnected",
            "error": db_error,
        },
        status=status_code,
    )



def bad_request_view(request, exception=None):
    return render(request, "400.html", status=400)


def permission_denied_view(request, exception=None):
    return render(request, "403.html", status=403)


def page_not_found_view(request, exception=None):
    return render(request, "404.html", status=404)


def server_error_view(request):
    return render(request, "500.html", status=500)
