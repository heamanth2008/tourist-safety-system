from django.test import TestCase, Client
from django.contrib.auth import get_user_model
from django.urls import reverse
from rest_framework import status
from .models import Incident

User = get_user_model()


class IncidentReportingTests(TestCase):
    def setUp(self):
        self.client = Client()
        self.tourist1 = User.objects.create_user(
            email="t1_inc@example.com",
            password="Password123!",
            role=User.ROLE_TOURIST,
        )
        self.tourist2 = User.objects.create_user(
            email="t2_inc@example.com",
            password="Password123!",
            role=User.ROLE_TOURIST,
        )
        self.client.force_login(self.tourist1)

    def test_report_incident_and_permission_isolation(self):
        # 1. Report incident
        post_res = self.client.post(
            reverse("incidents:report"),
            data={
                "incident_type": Incident.TYPE_THEFT,
                "title": "Lost Backpack",
                "description": "Left backpack at café near central plaza",
                "incident_datetime": "2026-11-30T10:00",
                "location_text": "Central Plaza Café",
            },
        )
        self.assertEqual(post_res.status_code, 302)
        incident = Incident.objects.get(title="Lost Backpack")
        self.assertEqual(incident.tourist, self.tourist1)

        # 2. Tourist 1 can view own incident detail
        detail_res1 = self.client.get(reverse("incidents:detail", args=[incident.id]))
        self.assertEqual(detail_res1.status_code, 200)

        # 3. Tourist 2 cannot view Tourist 1's incident (returns 404 per Section 3)
        self.client.force_login(self.tourist2)
        detail_res2 = self.client.get(reverse("incidents:detail", args=[incident.id]))
        self.assertEqual(detail_res2.status_code, 404)

    def test_incident_edit_only_while_pending(self):
        incident = Incident.objects.create(
            tourist=self.tourist1,
            title="Initial Title",
            description="Initial Description",
            status=Incident.STATUS_PENDING,
        )

        # Can edit while PENDING
        edit_res1 = self.client.post(
            reverse("incidents:edit", args=[incident.id]),
            data={
                "incident_type": Incident.TYPE_OTHER,
                "title": "Updated Title",
                "description": "Updated Description",
                "incident_datetime": "2026-11-30T10:00",
            },
        )
        self.assertEqual(edit_res1.status_code, 302)
        incident.refresh_from_db()
        self.assertEqual(incident.title, "Updated Title")

        # Set status to ACKNOWLEDGED - edit should be blocked
        incident.status = Incident.STATUS_ACKNOWLEDGED
        incident.save()

        edit_res2 = self.client.post(
            reverse("incidents:edit", args=[incident.id]),
            data={"title": "Should Not Update", "description": "Blocked"},
        )
        self.assertEqual(edit_res2.status_code, 302)
        incident.refresh_from_db()
        self.assertEqual(incident.title, "Updated Title")  # Title did not change
