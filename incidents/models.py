import os
from django.db import models
from django.conf import settings
from django.utils import timezone
from django.core.exceptions import ValidationError


def validate_incident_attachment(file):
    limit_mb = 5
    if file.size > limit_mb * 1024 * 1024:
        raise ValidationError(f"Maximum attachment size is {limit_mb} MB.")
    ext = os.path.splitext(file.name)[1].lower()
    valid_extensions = [".jpg", ".jpeg", ".png", ".pdf"]
    if ext not in valid_extensions:
        raise ValidationError("Only JPG, PNG, and PDF files are permitted.")


class Incident(models.Model):
    TYPE_MEDICAL = "MEDICAL_EMERGENCY"
    TYPE_ACCIDENT = "ACCIDENT"
    TYPE_LOST_TOURIST = "LOST_TOURIST"
    TYPE_THEFT = "THEFT"
    TYPE_HARASSMENT = "HARASSMENT_SAFETY"
    TYPE_MISSING_BELONGINGS = "MISSING_BELONGINGS"
    TYPE_NATURAL_HAZARD = "NATURAL_HAZARD"
    TYPE_OTHER = "OTHER_EMERGENCY"

    TYPE_CHOICES = [
        (TYPE_MEDICAL, "Medical Emergency"),
        (TYPE_ACCIDENT, "Accident"),
        (TYPE_LOST_TOURIST, "Lost Tourist"),
        (TYPE_THEFT, "Theft"),
        (TYPE_HARASSMENT, "Harassment / Safety"),
        (TYPE_MISSING_BELONGINGS, "Missing Belongings"),
        (TYPE_NATURAL_HAZARD, "Natural Hazard"),
        (TYPE_OTHER, "Other Emergency"),
    ]

    PRIORITY_LOW = "LOW"
    PRIORITY_MEDIUM = "MEDIUM"
    PRIORITY_HIGH = "HIGH"
    PRIORITY_CRITICAL = "CRITICAL"

    PRIORITY_CHOICES = [
        (PRIORITY_LOW, "Low"),
        (PRIORITY_MEDIUM, "Medium"),
        (PRIORITY_HIGH, "High"),
        (PRIORITY_CRITICAL, "Critical"),
    ]

    STATUS_PENDING = "PENDING"
    STATUS_ACKNOWLEDGED = "ACKNOWLEDGED"
    STATUS_ASSIGNED = "ASSIGNED"
    STATUS_RESPONDING = "RESPONDING"
    STATUS_RESOLVED = "RESOLVED"
    STATUS_CLOSED = "CLOSED"
    STATUS_CANCELLED = "CANCELLED"

    STATUS_CHOICES = [
        (STATUS_PENDING, "Pending"),
        (STATUS_ACKNOWLEDGED, "Acknowledged"),
        (STATUS_ASSIGNED, "Assigned"),
        (STATUS_RESPONDING, "Responding"),
        (STATUS_RESOLVED, "Resolved"),
        (STATUS_CLOSED, "Closed"),
        (STATUS_CANCELLED, "Cancelled"),
    ]

    tourist = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="reported_incidents",
    )
    incident_type = models.CharField(max_length=40, choices=TYPE_CHOICES, default=TYPE_OTHER)
    title = models.CharField(max_length=200)
    description = models.TextField()
    latitude = models.DecimalField(max_digits=10, decimal_places=7, blank=True, null=True)
    longitude = models.DecimalField(max_digits=10, decimal_places=7, blank=True, null=True)
    location_text = models.CharField(max_length=255, blank=True, default="")
    incident_datetime = models.DateTimeField(default=timezone.now)
    priority = models.CharField(max_length=20, choices=PRIORITY_CHOICES, default=PRIORITY_MEDIUM, db_index=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default=STATUS_PENDING, db_index=True)
    contact_info = models.CharField(max_length=100, blank=True, default="")
    attachment = models.FileField(
        upload_to="incident_attachments/%Y/%m/",
        blank=True,
        null=True,
        validators=[validate_incident_attachment],
    )
    created_at = models.DateTimeField(default=timezone.now, db_index=True)
    updated_at = models.DateTimeField(auto_now=True)
    resolved_at = models.DateTimeField(blank=True, null=True)
    resolution_notes = models.TextField(blank=True, default="")

    class Meta:
        verbose_name = "Incident"
        verbose_name_plural = "Incidents"
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["status"]),
            models.Index(fields=["priority"]),
            models.Index(fields=["created_at"]),
            models.Index(fields=["tourist"]),
        ]

    def __str__(self):
        return f"[{self.get_priority_display()}] {self.title} ({self.get_status_display()})"


class StatusHistory(models.Model):
    incident = models.ForeignKey(
        Incident,
        on_delete=models.CASCADE,
        related_name="status_history",
    )
    old_status = models.CharField(max_length=20, choices=Incident.STATUS_CHOICES)
    new_status = models.CharField(max_length=20, choices=Incident.STATUS_CHOICES)
    changed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
    )
    note = models.TextField(blank=True, default="")
    changed_at = models.DateTimeField(default=timezone.now)

    class Meta:
        verbose_name = "Status History"
        verbose_name_plural = "Status Histories"
        ordering = ["changed_at"]

    def __str__(self):
        return f"{self.old_status} -> {self.new_status} at {self.changed_at}"
