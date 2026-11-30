import uuid
from django.test import TestCase, Client
from django.contrib.auth import get_user_model
from django.urls import reverse
from rest_framework import status
from incidents.models import Incident
from notifications.models import Notification
from .models import SOSAlert

User = get_user_model()


class SOSEmergencyEngineTests(TestCase):
    def setUp(self):
        self.client = Client()
        self.tourist = User.objects.create_user(
            email="sos_tourist@example.com",
            password="Password123!",
            role=User.ROLE_TOURIST,
        )
        self.admin = User.objects.create_user(
            email="admin_sos@example.com",
            password="Password123!",
            role=User.ROLE_ADMIN,
        )
        self.client.force_login(self.tourist)

    def test_atomic_sos_creation_and_admin_notification(self):
        req_id = str(uuid.uuid4())
        res = self.client.post(
            reverse("emergency:api_sos_create"),
            data={
                "client_request_id": req_id,
                "alert_message": "Immediate help needed",
                "category": Incident.TYPE_MEDICAL,
                "latitude": "12.9716000",
                "longitude": "77.5946000",
            },
            content_type="application/json",
        )
        self.assertEqual(res.status_code, status.HTTP_201_CREATED)

        # Verify SOSAlert and linked Incident
        sos = SOSAlert.objects.get(client_request_id=req_id)
        self.assertIsNotNone(sos.incident)
        self.assertEqual(sos.incident.incident_type, Incident.TYPE_MEDICAL)
        self.assertEqual(sos.incident.priority, Incident.PRIORITY_HIGH)
        self.assertEqual(sos.incident.status, Incident.STATUS_PENDING)

        # Verify Admin Notification was dispatched
        self.assertTrue(
            Notification.objects.filter(
                user=self.admin,
                notification_type=Notification.TYPE_SOS,
                related_incident=sos.incident,
            ).exists()
        )

    def test_idempotent_sos_submission(self):
        req_id = str(uuid.uuid4())
        payload = {
            "client_request_id": req_id,
            "alert_message": "Test idempotency",
        }

        # First request
        res1 = self.client.post(
            reverse("emergency:api_sos_create"),
            data=payload,
            content_type="application/json",
        )
        self.assertEqual(res1.status_code, status.HTTP_201_CREATED)
        first_alert_id = res1.json()["alert"]["id"]

        # Duplicate request with same UUID
        res2 = self.client.post(
            reverse("emergency:api_sos_create"),
            data=payload,
            content_type="application/json",
        )
        self.assertEqual(res2.status_code, status.HTTP_200_OK)
        self.assertTrue(res2.json().get("idempotent"))
        self.assertEqual(res2.json()["alert"]["id"], first_alert_id)
        # Total alerts count should remain 1
        self.assertEqual(SOSAlert.objects.filter(client_request_id=req_id).count(), 1)

    def test_cancel_sos_alert(self):
        req_id = str(uuid.uuid4())
        res = self.client.post(
            reverse("emergency:api_sos_create"),
            data={"client_request_id": req_id, "alert_message": "Accidental push"},
            content_type="application/json",
        )
        alert_id = res.json()["alert"]["id"]

        # Cancel alert while PENDING
        cancel_res = self.client.post(
            reverse("emergency:api_sos_cancel", args=[alert_id]),
            data={"reason": "False alarm, I am safe"},
            content_type="application/json",
        )
        self.assertEqual(cancel_res.status_code, status.HTTP_200_OK)

        sos = SOSAlert.objects.get(id=alert_id)
        self.assertEqual(sos.status, SOSAlert.STATUS_CANCELLED)
        self.assertEqual(sos.incident.status, Incident.STATUS_CANCELLED)
