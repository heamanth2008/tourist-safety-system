from django.contrib.auth.models import AbstractBaseUser, PermissionsMixin
from django.db import models
from django.utils import timezone
from .managers import UserManager


class User(AbstractBaseUser, PermissionsMixin):
    ROLE_TOURIST = "TOURIST"
    ROLE_ADMIN = "ADMIN"
    ROLE_RESPONSE_TEAM = "RESPONSE_TEAM"

    ROLE_CHOICES = [
        (ROLE_TOURIST, "Tourist"),
        (ROLE_ADMIN, "Admin"),
        (ROLE_RESPONSE_TEAM, "Response Team"),
    ]

    email = models.EmailField(unique=True, db_index=True)
    username = models.CharField(max_length=150, blank=True, null=True)
    role = models.CharField(max_length=20, choices=ROLE_CHOICES, default=ROLE_TOURIST, db_index=True)
    is_active = models.BooleanField(default=True)
    is_staff = models.BooleanField(default=False)
    created_at = models.DateTimeField(default=timezone.now)

    objects = UserManager()

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = []

    class Meta:
        verbose_name = "User"
        verbose_name_plural = "Users"
        indexes = [
            models.Index(fields=["role"]),
            models.Index(fields=["created_at"]),
        ]

    def __str__(self):
        return f"{self.email} ({self.role})"

    @property
    def is_tourist(self):
        return self.role == self.ROLE_TOURIST

    @property
    def is_admin_role(self):
        return self.role == self.ROLE_ADMIN or self.is_superuser

    @property
    def is_response_team(self):
        return self.role == self.ROLE_RESPONSE_TEAM
