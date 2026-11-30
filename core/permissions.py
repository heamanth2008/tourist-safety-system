from rest_framework import permissions
from django.http import Http404


class IsTourist(permissions.BasePermission):
    def has_permission(self, request, view):
        return bool(request.user and request.user.is_authenticated and request.user.role == "TOURIST")


class IsAdminRole(permissions.BasePermission):
    def has_permission(self, request, view):
        return bool(request.user and request.user.is_authenticated and (request.user.role == "ADMIN" or request.user.is_superuser))


class IsResponseTeam(permissions.BasePermission):
    def has_permission(self, request, view):
        return bool(request.user and request.user.is_authenticated and request.user.role == "RESPONSE_TEAM")


class IsOwnerOrAdmin(permissions.BasePermission):
    """Allows access only to the object owner or an admin."""
    def has_object_permission(self, request, view, obj):
        if not request.user or not request.user.is_authenticated:
            return False
        if request.user.role == "ADMIN" or request.user.is_superuser:
            return True
        owner = getattr(obj, "user", None) or getattr(obj, "tourist", None)
        if hasattr(obj, "profile"):
            owner = obj.profile.user
        return owner == request.user


class IsAssignedTeamOrAdmin(permissions.BasePermission):
    """Response team sees only their assigned incident, admin sees all; others receive 404."""
    def has_object_permission(self, request, view, obj):
        if not request.user or not request.user.is_authenticated:
            raise Http404("Incident not found.")
        if request.user.role == "ADMIN" or request.user.is_superuser:
            return True
        if request.user.role == "RESPONSE_TEAM":
            team = getattr(request.user, "response_team", None)
            if team and obj.assignments.filter(team=team).exists():
                return True
        raise Http404("Incident not found.")
