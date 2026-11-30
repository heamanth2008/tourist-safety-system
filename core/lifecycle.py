from django.core.exceptions import ValidationError
from django.utils import timezone
from django.db import transaction
from incidents.models import Incident, StatusHistory
from core.models import AuditLog
from notifications.services import notify
from notifications.models import Notification

# Allowed Status Transitions Map
# Key: current status, Value: set of allowed next statuses
ALLOWED_TRANSITIONS = {
    Incident.STATUS_PENDING: {
        Incident.STATUS_ACKNOWLEDGED,
        Incident.STATUS_ASSIGNED,
        Incident.STATUS_CANCELLED,
    },
    Incident.STATUS_ACKNOWLEDGED: {
        Incident.STATUS_ASSIGNED,
        Incident.STATUS_RESPONDING,
        Incident.STATUS_CANCELLED,
    },
    Incident.STATUS_ASSIGNED: {
        Incident.STATUS_RESPONDING,
        Incident.STATUS_RESOLVED,
    },
    Incident.STATUS_RESPONDING: {
        Incident.STATUS_RESOLVED,
    },
    Incident.STATUS_RESOLVED: {
        Incident.STATUS_CLOSED,
        Incident.STATUS_RESPONDING,  # Re-opening if issue persists
    },
    Incident.STATUS_CLOSED: set(),   # Terminal state
    Incident.STATUS_CANCELLED: set(), # Terminal state
}


def can_transition(old_status, new_status, is_tourist=False):
    """Check whether a transition from old_status to new_status is allowed."""
    if new_status == Incident.STATUS_CANCELLED and not is_tourist:
        return False
    allowed = ALLOWED_TRANSITIONS.get(old_status, set())
    return new_status in allowed


@transaction.atomic
def transition_incident_status(incident, new_status, user, note="", ip_address=""):
    """
    Executes an incident status transition.
    Validates allowed transition, updates Incident, records StatusHistory,
    creates an AuditLog record, and triggers appropriate notifications.
    """
    old_status = incident.status
    if old_status == new_status:
        return incident

    is_tourist = (user == incident.tourist)

    # Cancel rule: tourist can cancel only while PENDING or ACKNOWLEDGED
    if new_status == Incident.STATUS_CANCELLED:
        if not is_tourist:
            raise ValidationError("Only the reporting tourist may cancel this alert/incident.")
        if old_status not in (Incident.STATUS_PENDING, Incident.STATUS_ACKNOWLEDGED):
            raise ValidationError("Alerts can only be cancelled while in Pending or Acknowledged status.")

    if not can_transition(old_status, new_status, is_tourist=is_tourist):
        raise ValidationError(
            f"Invalid status transition from '{old_status}' to '{new_status}'."
        )

    # Update incident
    incident.status = new_status
    if new_status == Incident.STATUS_RESOLVED:
        incident.resolved_at = timezone.now()
        if note:
            incident.resolution_notes = note
    incident.save(update_fields=["status", "resolved_at", "resolution_notes", "updated_at"])

    # Update linked SOSAlert status if one exists
    if hasattr(incident, "sos_alert") and incident.sos_alert:
        sos = incident.sos_alert
        if new_status == Incident.STATUS_ACKNOWLEDGED:
            sos.status = sos.STATUS_ACKNOWLEDGED
            sos.acknowledged_at = timezone.now()
        elif new_status == Incident.STATUS_CANCELLED:
            sos.status = sos.STATUS_CANCELLED
            sos.cancelled_at = timezone.now()
            sos.cancel_reason = note
        elif new_status in (Incident.STATUS_RESPONDING, Incident.STATUS_RESOLVED):
            sos.status = getattr(sos, f"STATUS_{new_status}", sos.status)
        sos.save()

    # Record StatusHistory
    StatusHistory.objects.create(
        incident=incident,
        old_status=old_status,
        new_status=new_status,
        changed_by=user,
        note=note,
        changed_at=timezone.now(),
    )

    # Record AuditLog
    AuditLog.objects.create(
        user=user,
        action=f"INCIDENT_STATUS_{new_status}",
        entity_type="Incident",
        entity_id=str(incident.id),
        details=f"Status transitioned from {old_status} to {new_status}. Note: {note}",
        ip_address=ip_address,
    )

    # Dispatch Notifications
    status_display = incident.get_status_display()
    if is_tourist and new_status == Incident.STATUS_CANCELLED:
        # Notify admins that tourist cancelled
        from accounts.models import User
        admins = User.objects.filter(role=User.ROLE_ADMIN)
        for admin in admins:
            notify(
                user=admin,
                title=f"SOS Alert Cancelled: #{incident.id}",
                message=f"Tourist {incident.tourist.email} cancelled their emergency alert. Reason: {note or 'None provided'}",
                notification_type=Notification.TYPE_STATUS_UPDATE,
                related_incident=incident,
            )
    else:
        # Notify tourist of update
        notify(
            user=incident.tourist,
            title=f"Incident Update: Status is now {status_display}",
            message=f"Your incident '{incident.title}' status was updated to {status_display}. {note}",
            notification_type=Notification.TYPE_STATUS_UPDATE,
            related_incident=incident,
        )

    return incident
