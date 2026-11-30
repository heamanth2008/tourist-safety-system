import time
from django.shortcuts import render, redirect
from django.contrib.auth import authenticate, login, logout
from django.contrib import messages
from django.views.decorators.http import require_http_methods
from django.core.cache import cache
from django.conf import settings
from .forms import TouristRegistrationForm, LoginForm
from .decorators import (
    get_role_dashboard_url,
    tourist_required,
    admin_required,
    response_team_required,
)


def get_client_ip(request):
    x_forwarded_for = request.META.get("HTTP_X_FORWARDED_FOR")
    if x_forwarded_for:
        return x_forwarded_for.split(",")[0].strip()
    return request.META.get("REMOTE_ADDR", "unknown")


def get_lockout_key(ip, email):
    return f"login_attempts_{ip}_{email.lower().strip()}"


def register_view(request):
    if request.user.is_authenticated:
        return redirect(get_role_dashboard_url(request.user))

    if request.method == "POST":
        form = TouristRegistrationForm(request.POST, request.FILES)
        if form.is_valid():
            user = form.save()
            messages.success(request, "Registration successful! You may now log in with your email and password.")
            return redirect("accounts:login")
    else:
        form = TouristRegistrationForm()

    return render(request, "auth/register.html", {"form": form})


def login_view(request):
    if request.user.is_authenticated:
        return redirect(get_role_dashboard_url(request.user))

    ip = get_client_ip(request)

    if request.method == "POST":
        form = LoginForm(request.POST)
        if form.is_valid():
            email = form.cleaned_data["email"].strip().lower()
            password = form.cleaned_data["password"]

            cache_key = get_lockout_key(ip, email)
            attempt_data = cache.get(cache_key, {"count": 0, "lockout_until": 0})
            current_time = time.time()

            # Check if currently locked out
            if attempt_data["lockout_until"] > current_time:
                remaining_minutes = int((attempt_data["lockout_until"] - current_time) / 60) + 1
                messages.error(
                    request,
                    f"Too many failed login attempts. Your account/IP is temporarily locked for {remaining_minutes} minute(s)."
                )
                return render(request, "auth/login.html", {"form": form})

            user = authenticate(request, username=email, password=password)

            if user is not None:
                if not user.is_active:
                    messages.error(request, "This account has been deactivated. Please contact support.")
                    return render(request, "auth/login.html", {"form": form})

                # Reset rate limiter upon successful authentication
                cache.delete(cache_key)
                login(request, user)
                return redirect(get_role_dashboard_url(user))
            else:
                # Failed login - increment attempt counter
                new_count = attempt_data["count"] + 1
                max_attempts = getattr(settings, "LOGIN_MAX_ATTEMPTS", 5)
                lockout_minutes = getattr(settings, "LOGIN_LOCKOUT_MINUTES", 15)

                if new_count >= max_attempts:
                    lockout_until = current_time + (lockout_minutes * 60)
                    cache.set(cache_key, {"count": new_count, "lockout_until": lockout_until}, lockout_minutes * 60)
                    messages.error(
                        request,
                        f"Too many failed login attempts. You are temporarily locked out for {lockout_minutes} minutes."
                    )
                else:
                    cache.set(cache_key, {"count": new_count, "lockout_until": 0}, lockout_minutes * 60)
                    messages.error(request, "Invalid email or password.")
    else:
        form = LoginForm()

    return render(request, "auth/login.html", {"form": form})


@require_http_methods(["POST"])
def logout_view(request):
    logout(request)
    messages.info(request, "You have been logged out.")
    return redirect("core:landing")


# Role-protected Dashboards
@tourist_required
def tourist_dashboard(request):
    profile = getattr(request.user, "tourist_profile", None)
    contacts = profile.emergency_contacts.all() if profile else []
    notifications = request.user.notifications.all()[:5]
    return render(request, "tourist/dashboard.html", {
        "profile": profile,
        "contacts": contacts,
        "notifications": notifications,
    })


@admin_required
def admin_dashboard(request):
    return render(request, "admin_panel/dashboard.html", {})


@response_team_required
def response_dashboard(request):
    return render(request, "response/dashboard.html", {})
