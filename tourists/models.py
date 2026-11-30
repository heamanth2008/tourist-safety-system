import os
from django.db import models
from django.conf import settings
from django.core.exceptions import ValidationError
from django.utils import timezone


def validate_profile_photo(image):
    file_size = image.size
    limit_mb = 2
    if file_size > limit_mb * 1024 * 1024:
        raise ValidationError(f"Maximum photo file size is {limit_mb} MB.")

    valid_extensions = [".jpg", ".jpeg", ".png"]
    ext = os.path.splitext(image.name)[1].lower()
    if ext not in valid_extensions:
        raise ValidationError("Only JPEG and PNG image formats are allowed.")


class TouristProfile(models.Model):
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="tourist_profile",
    )
    full_name = models.CharField(max_length=150)
    mobile_number = models.CharField(max_length=20)
    profile_photo = models.ImageField(
        upload_to="profiles/%Y/%m/",
        blank=True,
        null=True,
        validators=[validate_profile_photo],
    )
    privacy_policy_accepted = models.BooleanField(default=False)
    privacy_policy_accepted_at = models.DateTimeField(blank=True, null=True)
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        verbose_name = "Tourist Profile"
        verbose_name_plural = "Tourist Profiles"

    def __str__(self):
        return f"{self.full_name} ({self.user.email})"


class EmergencyContact(models.Model):
    profile = models.ForeignKey(
        TouristProfile,
        on_delete=models.CASCADE,
        related_name="emergency_contacts",
    )
    contact_name = models.CharField(max_length=120)
    relationship = models.CharField(max_length=60)
    phone_number = models.CharField(max_length=20)
    is_primary = models.BooleanField(default=False)
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        verbose_name = "Emergency Contact"
        verbose_name_plural = "Emergency Contacts"
        indexes = [
            models.Index(fields=["profile", "is_primary"]),
        ]

    def save(self, *args, **kwargs):
        # Enforce at most one primary emergency contact per tourist profile
        if self.is_primary:
            EmergencyContact.objects.filter(
                profile=self.profile, is_primary=True
            ).exclude(pk=self.pk).update(is_primary=False)
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.contact_name} ({self.relationship}) - {'Primary' if self.is_primary else 'Secondary'}"
