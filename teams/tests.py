from django.test import TestCase, Client
from django.contrib.auth import get_user_model
from django.urls import reverse
from rest_framework import status
from incidents.models import Incident
from tourists.models import TouristProfile
from .models import ResponseTeam, IncidentAssignment, ResponseNote
from .serializers import DataMinimizedIncidentSerializer

User = get_user_model()


class ResponseTeamOperationsTests(TestCase):
    def setUp(self):
        self.client = Client()
        self.tourist = User.objects.create_user(email="t_secret@example.com", password="Pass123!", role=User.ROLE_TOURIST)
        TouristProfile.objects.create(user=self.tourist, full_name="Private Tourist", mobile_number="+15557778888")

        self.team_user1 = User.objects.create_user(email="team1@example.com", password="Pass123!", role=User.ROLE_RESPONSE_TEAM)
        self.team1 = ResponseTeam.objects.create(user=self.team_user1, team_name="Rescue 1", contact_number="+15551112222")

        self.team_user2 = User.objects.create_user(email="team2@example.com", password="Pass123!", role=User.ROLE_RESPONSE_TEAM)
        self.team2 = ResponseTeam.objects.create(user=self.team_user2, team_name="Rescue 2", contact_number="+15553334444")

        # Incident assigned to Team 1
        self.incident1 = Incident.objects.create(
            tourist=self.tourist,
            title="Rescue on Hill",
            description="Twisted ankle on hill trail",
            status=Incident.STATUS_ASSIGNED,
            priority=Incident.PRIORITY_HIGH,
        )
        self.assignment1 = IncidentAssignment.objects.create(
            incident=self.incident1,
            team=self.team1,
            assignment_status=IncidentAssignment.STATUS_ASSIGNED,
        )

        # Incident assigned to Team 2
        self.incident2 = Incident.objects.create(
            tourist=self.tourist,
            title="Unrelated Incident",
            description="Belongs to team 2",
            status=Incident.STATUS_ASSIGNED,
        )
        self.assignment2 = IncidentAssignment.objects.create(
            incident=self.incident2,
            team=self.team2,
            assignment_status=IncidentAssignment.STATUS_ASSIGNED,
        )

    def test_team_assigned_access_and_unassigned_404(self):
        self.client.force_login(self.team_user1)

        # Team 1 can view incident 1 (assigned)
        res_assigned = self.client.get(reverse("teams:incident_detail", args=[self.incident1.id]))
        self.assertEqual(res_assigned.status_code, 200)

        # Team 1 cannot view incident 2 (unassigned) -> returns 404 per Section 3
        res_unassigned = self.client.get(reverse("teams:incident_detail", args=[self.incident2.id]))
        self.assertEqual(res_unassigned.status_code, 404)

    def test_team_accept_assignment_transitions_status(self):
        self.client.force_login(self.team_user1)
        res = self.client.post(reverse("teams:accept_assignment", args=[self.assignment1.id]))
        self.assertEqual(res.status_code, 302)

        self.assignment1.refresh_from_db()
        self.incident1.refresh_from_db()
        self.assertEqual(self.assignment1.assignment_status, IncidentAssignment.STATUS_ACCEPTED)
        self.assertEqual(self.incident1.status, Incident.STATUS_RESPONDING)

    def test_team_resolve_incident_frees_team(self):
        self.client.force_login(self.team_user1)
        self.team1.availability_status = ResponseTeam.STATUS_BUSY
        self.team1.save()

        # Update status to RESOLVED
        res = self.client.post(
            reverse("teams:update_status", args=[self.incident1.id]),
            data={"status": Incident.STATUS_RESOLVED, "note": "Victim assisted safely."},
        )
        self.assertEqual(res.status_code, 302)

        self.incident1.refresh_from_db()
        self.team1.refresh_from_db()
        self.assignment1.refresh_from_db()

        self.assertEqual(self.incident1.status, Incident.STATUS_RESOLVED)
        self.assertEqual(self.assignment1.assignment_status, IncidentAssignment.STATUS_COMPLETED)
        self.assertEqual(self.team1.availability_status, ResponseTeam.STATUS_AVAILABLE)

    def test_data_minimization_contract(self):
        serializer = DataMinimizedIncidentSerializer(self.incident1)
        data = serializer.data

        # Allowed fields
        self.assertIn("tourist_name", data)
        self.assertIn("tourist_phone", data)
        self.assertEqual(data["tourist_name"], "Private Tourist")

        # Prohibited fields must NOT be present in serializer output
        self.assertNotIn("tourist_email", data)
        self.assertNotIn("email", data)
        self.assertNotIn("emergency_contacts", data)
        self.assertNotIn("full_profile", data)
