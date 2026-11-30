import uuid
from django.db import models
from django.conf import settings
from django.utils import timezone
from incidents.models import Incident


class SOSAlert(models.Model):
    STATUS_PENDING = "PENDING"
    STATUS_ACKNOWLEDGED = "ACKNOWLEDGED"
    STATUS_RESPONDING = "RESPONDING"
    STATUS_RESOLVED = "RESOLVED"
    STATUS_CANCELLED = "CANCELLED"

    STATUS_CHOICES = [
        (STATUS_PENDING, "Pending"),
        (STATUS_ACKNOWLEDGED, "Acknowledged"),
        (STATUS_RESPONDING, "Responding"),
        (STATUS_RESOLVED, "Resolved"),
        (STATUS_CANCELLED, "Cancelled"),
    ]

    tourist = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="sos_alerts",
    )
    incident = models.OneToOneField(
        Incident,
        on_delete=models.CASCADE,
        related_name="sos_alert",
        blank=True,
        null=True,
    )
    client_request_id = models.UUIDField(default=uuid.uuid4, unique=True, db_index=True)
    alert_message = models.CharField(max_length=255, blank=True, default="Emergency SOS triggered")
    latitude = models.DecimalField(max_digits=10, decimal_places=7, blank=True, null=True)
    longitude = models.DecimalField(max_digits=10, decimal_places=7, blank=True, null=True)
    location_text = models.CharField(max_length=255, blank=True, default="")
    location_recorded_at = models.DateTimeField(blank=True, null=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default=STATUS_PENDING, db_index=True)
    created_at = models.DateTimeField(default=timezone.now, db_index=True)
    acknowledged_at = models.DateTimeField(blank=True, null=True)
    cancelled_at = models.DateTimeField(blank=True, null=True)
    cancel_reason = models.TextField(blank=True, default="")

    class Meta:
        verbose_name = "SOS Alert"
        verbose_name_plural = "SOS Alerts"
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["status"]),
            models.Index(fields=["created_at"]),
        ]

    def __str__(self):
        return f"SOS by {self.tourist.email} [{self.get_status_display()}] - {self.created_at}"
