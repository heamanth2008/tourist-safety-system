from .models import Notification


def notify(user, title, message, notification_type=Notification.TYPE_INCIDENT, related_incident=None):
    """
    Central notification helper function used across all modules.
    Creates an in-app notification row for the recipient user.
    """
    if not user:
        return None
    return Notification.objects.create(
        user=user,
        title=title,
        message=message,
        notification_type=notification_type,
        related_incident=related_incident,
    )


def send_email_notification(to_email, subject, body):
    """Email notification interface stub (disabled or console controlled)."""
    # Stubs per Section 6.8
    pass


def send_sms_notification(phone_number, message):
    """SMS notification interface stub per Section 6.8."""
    # Stubs per Section 6.8 - never claim real emergency dispatch integration
    pass
