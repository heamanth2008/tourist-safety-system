from datetime import timedelta
from django.test import TestCase, Client
from django.contrib.auth import get_user_model
from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from incidents.models import Incident
from emergency.models import SOSAlert
from core.models import AuditLog
from .views import get_analytics_data

User = get_user_model()


class AnalyticsAndReportingTests(TestCase):
    def setUp(self):
        self.client = Client()
        self.admin = User.objects.create_superuser(
            email="admin_analytics@example.com",
            password="AdminPassword123!",
        )
        self.tourist1 = User.objects.create_user(
            email="tourist1@example.com",
            password="Password123!",
            role=User.ROLE_TOURIST,
        )
        self.tourist2 = User.objects.create_user(
            email="tourist2@example.com",
            password="Password123!",
            role=User.ROLE_TOURIST,
        )

        # Create incidents in varied statuses
        self.inc1 = Incident.objects.create(
            tourist=self.tourist1,
            title="Theft Incident",
            incident_type=Incident.TYPE_THEFT,
            status=Incident.STATUS_PENDING,
        )
        self.inc2 = Incident.objects.create(
            tourist=self.tourist1,
            title="Medical Incident",
            incident_type=Incident.TYPE_MEDICAL,
            status=Incident.STATUS_RESOLVED,
            resolved_at=timezone.now(),
        )
        self.inc3 = Incident.objects.create(
            tourist=self.tourist2,
            title="Lost Belongings",
            incident_type=Incident.TYPE_MISSING_BELONGINGS,
            status=Incident.STATUS_ASSIGNED,
        )

        # Create SOS alerts with acknowledgement times
        t_now = timezone.now()
        sos1 = SOSAlert.objects.create(
            tourist=self.tourist1,
            alert_message="SOS 1",
            status=SOSAlert.STATUS_ACKNOWLEDGED,
            created_at=t_now - timedelta(minutes=10),
            acknowledged_at=t_now - timedelta(minutes=6),  # 4 minutes duration
        )
        # Update created_at directly
        SOSAlert.objects.filter(id=sos1.id).update(created_at=t_now - timedelta(minutes=10))

    def test_analytics_metrics_strictly_match_db_counts(self):
        """Mandatory Phase 8 verification gate: numbers match database counts."""
        data = get_analytics_data()

        # Check total tourists count
        self.assertEqual(data["total_tourists"], User.objects.filter(role=User.ROLE_TOURIST).count())
        self.assertEqual(data["total_tourists"], 2)

        # Check total incidents count
        self.assertEqual(data["total_incidents"], Incident.objects.count())
        self.assertEqual(data["total_incidents"], 3)

        # Check status breakdowns
        self.assertEqual(data["pending_count"], Incident.objects.filter(status=Incident.STATUS_PENDING).count())
        self.assertEqual(data["pending_count"], 1)

        self.assertEqual(data["assigned_count"], Incident.objects.filter(status=Incident.STATUS_ASSIGNED).count())
        self.assertEqual(data["assigned_count"], 1)

        self.assertEqual(data["resolved_count"], Incident.objects.filter(status=Incident.STATUS_RESOLVED).count())
        self.assertEqual(data["resolved_count"], 1)

        # Check total SOS
        self.assertEqual(data["total_sos"], SOSAlert.objects.count())
        self.assertEqual(data["total_sos"], 1)

        # Check average acknowledgement time
        self.assertEqual(data["avg_ack_minutes"], 4.0)

    def test_csv_export_endpoint_and_audit_logging(self):
        self.client.force_login(self.admin)
        res = self.client.get(reverse("analytics:export_csv"))
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res["Content-Type"], "text/csv")
        content = res.content.decode("utf-8")

        # Verify CSV headers and incident rows
        self.assertIn("Incident ID", content)
        self.assertIn("Theft Incident", content)
        self.assertIn("tourist1@example.com", content)

        # Verify AuditLog row was written
        self.assertTrue(
            AuditLog.objects.filter(
                action="INCIDENTS_CSV_EXPORTED",
                user=self.admin,
            ).exists()
        )

    def test_analytics_rest_api_endpoint(self):
        self.client.force_login(self.admin)
        res = self.client.get(reverse("analytics:api_analytics"))
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        json_data = res.json()
        self.assertEqual(json_data["total_tourists"], 2)
        self.assertEqual(json_data["total_incidents"], 3)
