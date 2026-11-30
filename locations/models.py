import uuid
from django.db import models
from django.conf import settings
from django.utils import timezone


class SharingSession(models.Model):
    session_id = models.UUIDField(default=uuid.uuid4, unique=True, db_index=True)
    tourist = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="sharing_sessions",
    )
    started_at = models.DateTimeField(default=timezone.now)
    ended_at = models.DateTimeField(blank=True, null=True)
    is_active = models.BooleanField(default=True, db_index=True)

    class Meta:
        verbose_name = "Sharing Session"
        verbose_name_plural = "Sharing Sessions"
        ordering = ["-started_at"]

    def save(self, *args, **kwargs):
        # Enforce only one active session per tourist
        if self.is_active:
            SharingSession.objects.filter(
                tourist=self.tourist, is_active=True
            ).exclude(pk=self.pk).update(is_active=False, ended_at=timezone.now())
        super().save(*args, **kwargs)

    def __str__(self):
        status = "Active" if self.is_active else "Ended"
        return f"Session {self.session_id} - {self.tourist.email} ({status})"


class Location(models.Model):
    SOURCE_SHARING = "SHARING"
    SOURCE_SOS = "SOS"
    SOURCE_INCIDENT = "INCIDENT"

    SOURCE_CHOICES = [
        (SOURCE_SHARING, "Location Sharing"),
        (SOURCE_SOS, "SOS Trigger"),
        (SOURCE_INCIDENT, "Incident Pin"),
    ]

    tourist = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="recorded_locations",
    )
    latitude = models.DecimalField(max_digits=10, decimal_places=7)
    longitude = models.DecimalField(max_digits=10, decimal_places=7)
    accuracy = models.FloatField(blank=True, null=True)
    recorded_at = models.DateTimeField(default=timezone.now, db_index=True)
    sharing_session_id = models.CharField(max_length=100, blank=True, default="")
    source = models.CharField(max_length=20, choices=SOURCE_CHOICES, default=SOURCE_SHARING)

    class Meta:
        verbose_name = "Location"
        verbose_name_plural = "Locations"
        ordering = ["-recorded_at"]
        indexes = [
            models.Index(fields=["tourist", "recorded_at"]),
            models.Index(fields=["source"]),
        ]

    def __str__(self):
        return f"({self.latitude}, {self.longitude}) by {self.tourist.email} at {self.recorded_at}"
