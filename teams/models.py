from django.db import models
from django.conf import settings
from django.utils import timezone
from incidents.models import Incident


class ResponseTeam(models.Model):
    STATUS_AVAILABLE = "AVAILABLE"
    STATUS_BUSY = "BUSY"
    STATUS_OFFLINE = "OFFLINE"

    STATUS_CHOICES = [
        (STATUS_AVAILABLE, "Available"),
        (STATUS_BUSY, "Busy"),
        (STATUS_OFFLINE, "Offline"),
    ]

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="response_team",
    )
    team_name = models.CharField(max_length=150)
    contact_number = models.CharField(max_length=20)
    availability_status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default=STATUS_AVAILABLE,
        db_index=True,
    )
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        verbose_name = "Response Team"
        verbose_name_plural = "Response Teams"

    def __str__(self):
        return f"{self.team_name} [{self.get_availability_status_display()}]"


class IncidentAssignment(models.Model):
    STATUS_ASSIGNED = "ASSIGNED"
    STATUS_ACCEPTED = "ACCEPTED"
    STATUS_DECLINED = "DECLINED"
    STATUS_IN_PROGRESS = "IN_PROGRESS"
    STATUS_COMPLETED = "COMPLETED"
    STATUS_REASSIGNED = "REASSIGNED"

    STATUS_CHOICES = [
        (STATUS_ASSIGNED, "Assigned"),
        (STATUS_ACCEPTED, "Accepted"),
        (STATUS_DECLINED, "Declined"),
        (STATUS_IN_PROGRESS, "In Progress"),
        (STATUS_COMPLETED, "Completed"),
        (STATUS_REASSIGNED, "Reassigned"),
    ]

    incident = models.ForeignKey(
        Incident,
        on_delete=models.CASCADE,
        related_name="assignments",
    )
    team = models.ForeignKey(
        ResponseTeam,
        on_delete=models.PROTECT,
        related_name="assignments",
    )
    assigned_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name="team_dispatches",
    )
    assigned_at = models.DateTimeField(default=timezone.now)
    assignment_status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default=STATUS_ASSIGNED,
        db_index=True,
    )
    accepted_at = models.DateTimeField(blank=True, null=True)
    notes = models.TextField(blank=True, default="")

    class Meta:
        verbose_name = "Incident Assignment"
        verbose_name_plural = "Incident Assignments"
        ordering = ["-assigned_at"]

    def __str__(self):
        return f"Assignment: {self.incident.title} -> {self.team.team_name} ({self.assignment_status})"


class ResponseNote(models.Model):
    incident = models.ForeignKey(
        Incident,
        on_delete=models.CASCADE,
        related_name="response_notes",
    )
    team = models.ForeignKey(
        ResponseTeam,
        on_delete=models.CASCADE,
        related_name="notes",
        null=True,
        blank=True,
    )
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
    )
    note = models.TextField()
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        verbose_name = "Response Note"
        verbose_name_plural = "Response Notes"
        ordering = ["created_at"]

    def __str__(self):
        return f"Note on {self.incident.title} at {self.created_at}"
