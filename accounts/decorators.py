from functools import wraps
from django.shortcuts import redirect
from django.http import HttpResponseForbidden, Http404
from django.contrib.auth.decorators import login_required


def get_role_dashboard_url(user):
    """Determine role-based redirect target."""
    if not user.is_authenticated:
        return "/auth/login/"
    if user.role == "ADMIN" or user.is_superuser:
        return "/panel/dashboard/"
    elif user.role == "RESPONSE_TEAM":
        return "/response/dashboard/"
    return "/tourist/dashboard/"


def role_required(allowed_roles):
    """View decorator restricting access strictly to authorized roles (returns 403 on role mismatch)."""
    if isinstance(allowed_roles, str):
        allowed_roles = [allowed_roles]

    def decorator(view_func):
        @wraps(view_func)
        @login_required(login_url="/auth/login/")
        def _wrapped_view(request, *args, **kwargs):
            user = request.user
            if not user.is_active:
                return HttpResponseForbidden("Your account is deactivated.")
            if user.is_superuser or user.role in allowed_roles:
                return view_func(request, *args, **kwargs)
            return HttpResponseForbidden("Access Denied: You do not have permission to view this page.")
        return _wrapped_view
    return decorator


def tourist_required(view_func):
    return role_required(["TOURIST"])(view_func)


def admin_required(view_func):
    return role_required(["ADMIN"])(view_func)


def response_team_required(view_func):
    return role_required(["RESPONSE_TEAM"])(view_func)
