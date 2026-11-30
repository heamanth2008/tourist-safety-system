from django.test import TestCase, Client
from django.contrib.auth import get_user_model
from django.urls import reverse
from rest_framework import status
from incidents.models import Incident
from teams.models import ResponseTeam, IncidentAssignment
from locations.models import Location, SharingSession
from emergency.models import SOSAlert
from core.models import AuditLog

User = get_user_model()


class CorePublicAndAdminTests(TestCase):
    def setUp(self):
        self.client = Client()
        self.admin = User.objects.create_superuser(
            email="admin_test@example.com",
            password="AdminPassword123!",
        )
        self.tourist = User.objects.create_user(
            email="tourist_test@example.com",
            password="Password123!",
            role=User.ROLE_TOURIST,
        )
        self.team_user = User.objects.create_user(
            email="team_test@example.com",
            password="Password123!",
            role=User.ROLE_RESPONSE_TEAM,
        )
        self.team = ResponseTeam.objects.create(
            user=self.team_user,
            team_name="Alpha Rescue",
            contact_number="+15559998888",
            availability_status=ResponseTeam.STATUS_AVAILABLE,
        )

    def test_admin_dashboard_and_queue_access(self):
        # Tourist cannot access admin queue (403)
        self.client.force_login(self.tourist)
        res_t = self.client.get(reverse("core:admin_incidents"))
        self.assertEqual(res_t.status_code, 403)

        # Admin can access admin queue (200)
        self.client.force_login(self.admin)
        res_a = self.client.get(reverse("core:admin_incidents"))
        self.assertEqual(res_a.status_code, 200)

    def test_admin_assign_team_and_status_update(self):
        self.client.force_login(self.admin)
        incident = Incident.objects.create(
            tourist=self.tourist,
            title="Lost Tourist in Forest",
            description="Needs search party assistance",
            status=Incident.STATUS_PENDING,
            priority=Incident.PRIORITY_HIGH,
        )

        # Assign team
        assign_res = self.client.post(
            reverse("core:admin_assign_team", args=[incident.id]),
            data={"team_id": self.team.id, "notes": "Search sector 4"},
        )
        self.assertEqual(assign_res.status_code, 302)

        incident.refresh_from_db()
        self.team.refresh_from_db()
        self.assertEqual(incident.status, Incident.STATUS_ASSIGNED)
        self.assertEqual(self.team.availability_status, ResponseTeam.STATUS_BUSY)
        self.assertTrue(IncidentAssignment.objects.filter(incident=incident, team=self.team).exists())

        # Update status to RESPONDING via admin
        status_res = self.client.post(
            reverse("core:admin_status_update", args=[incident.id]),
            data={"status": Incident.STATUS_RESPONDING, "priority": Incident.PRIORITY_CRITICAL, "note": "Team deployed on site"},
        )
        self.assertEqual(status_res.status_code, 302)

        incident.refresh_from_db()
        self.assertEqual(incident.status, Incident.STATUS_RESPONDING)
        self.assertEqual(incident.priority, Incident.PRIORITY_CRITICAL)

    def test_admin_toggle_user_active(self):
        self.client.force_login(self.admin)
        self.assertTrue(self.tourist.is_active)

        # Deactivate
        toggle_res = self.client.post(reverse("core:admin_toggle_active", args=[self.tourist.id]))
        self.assertEqual(toggle_res.status_code, 302)
        self.tourist.refresh_from_db()
        self.assertFalse(self.tourist.is_active)
        self.assertTrue(AuditLog.objects.filter(action="USER_DEACTIVATED").exists())

    def test_admin_location_monitoring_only_authorized(self):
        self.client.force_login(self.admin)

        # Non-sharing tourist location should NOT appear
        Location.objects.create(
            tourist=self.tourist,
            latitude="12.0",
            longitude="77.0",
            source=Location.SOURCE_SHARING,
        )
        res1 = self.client.get(reverse("core:admin_locations"))
        self.assertEqual(res1.status_code, 200)
        self.assertEqual(len(res1.context["active_markers"]), 0)

        # Activate sharing session -> now it appears
        SharingSession.objects.create(tourist=self.tourist, is_active=True)
        res2 = self.client.get(reverse("core:admin_locations"))
        self.assertEqual(res2.status_code, 200)
        self.assertEqual(len(res2.context["active_markers"]), 1)
