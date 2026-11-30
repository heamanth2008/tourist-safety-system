from django.db import models
from django.conf import settings
from django.utils import timezone


class Notification(models.Model):
    TYPE_REGISTRATION = "REGISTRATION"
    TYPE_SOS = "SOS"
    TYPE_INCIDENT = "INCIDENT"
    TYPE_ASSIGNMENT = "ASSIGNMENT"
    TYPE_STATUS_UPDATE = "STATUS_UPDATE"
    TYPE_RESOLVED = "RESOLVED"

    TYPE_CHOICES = [
        (TYPE_REGISTRATION, "Registration"),
        (TYPE_SOS, "SOS Alert"),
        (TYPE_INCIDENT, "Incident Update"),
        (TYPE_ASSIGNMENT, "Team Assignment"),
        (TYPE_STATUS_UPDATE, "Status Update"),
        (TYPE_RESOLVED, "Resolution"),
    ]

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="notifications",
    )
    title = models.CharField(max_length=200)
    message = models.TextField()
    notification_type = models.CharField(
        max_length=30, choices=TYPE_CHOICES, default=TYPE_INCIDENT
    )
    related_incident = models.ForeignKey(
        "incidents.Incident",
        on_delete=models.SET_NULL,
        blank=True,
        null=True,
        related_name="notifications",
    )
    is_read = models.BooleanField(default=False, db_index=True)
    created_at = models.DateTimeField(default=timezone.now, db_index=True)

    class Meta:
        verbose_name = "Notification"
        verbose_name_plural = "Notifications"
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["user", "is_read"]),
            models.Index(fields=["created_at"]),
        ]

    def __str__(self):
        return f"[{self.notification_type}] {self.title} -> {self.user.email}"
