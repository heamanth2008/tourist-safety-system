from datetime import timedelta
from django.core.management.base import BaseCommand
from django.utils import timezone
from django.conf import settings
from locations.models import Location
from core.models import AuditLog


class Command(BaseCommand):
    help = "Purges obsolete location records according to data retention policies."

    def add_arguments(self, parser):
        parser.add_argument(
            "--dry-run",
            action="store_true",
            help="Simulate the purge without deleting records.",
        )

    def handle(self, *args, **options):
        dry_run = options.get("dry_run", False)
        now = timezone.now()

        location_retention_days = getattr(settings, "LOCATION_RETENTION_DAYS", 30)
        incident_retention_days = getattr(settings, "INCIDENT_LOCATION_RETENTION_DAYS", 90)

        sharing_cutoff = now - timedelta(days=location_retention_days)
        incident_cutoff = now - timedelta(days=incident_retention_days)

        # 1. Purge standard sharing locations older than sharing_cutoff
        sharing_query = Location.objects.filter(
            source=Location.SOURCE_SHARING,
            recorded_at__lt=sharing_cutoff,
        )
        sharing_count = sharing_query.count()

        # 2. Purge emergency/incident locations older than incident_cutoff
        emergency_query = Location.objects.filter(
            source__in=[Location.SOURCE_SOS, Location.SOURCE_INCIDENT],
            recorded_at__lt=incident_cutoff,
        )
        emergency_count = emergency_query.count()

        total_count = sharing_count + emergency_count

        if dry_run:
            self.stdout.write(
                self.style.WARNING(
                    f"[DRY RUN] Would purge {sharing_count} standard locations (> {location_retention_days} days) "
                    f"and {emergency_count} emergency/incident locations (> {incident_retention_days} days)."
                )
            )
            return

        # Perform actual purge
        sharing_query.delete()
        emergency_query.delete()

        # Log to audit trail
        AuditLog.objects.create(
            user=None,
            action="PURGE_OLD_LOCATIONS",
            entity_type="Location",
            details=f"Purged {sharing_count} sharing locations and {emergency_count} emergency/incident locations.",
        )

        self.stdout.write(
            self.style.SUCCESS(
                f"Successfully purged {total_count} obsolete location records ({sharing_count} standard, {emergency_count} emergency/incident)."
            )
        )
