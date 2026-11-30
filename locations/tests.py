from datetime import timedelta
from io import StringIO
from django.test import TestCase, Client
from django.contrib.auth import get_user_model
from django.urls import reverse
from django.utils import timezone
from django.core.management import call_command
from rest_framework import status
from .models import Location, SharingSession

User = get_user_model()


class LocationSharingAndPurgeTests(TestCase):
    def setUp(self):
        self.client = Client()
        self.tourist = User.objects.create_user(
            email="location_tourist@example.com",
            password="Password123!",
            role=User.ROLE_TOURIST,
        )
        self.client.force_login(self.tourist)

    def test_sharing_session_lifecycle(self):
        # 1. Start session
        start_res = self.client.post(reverse("locations:api_start_sharing"))
        self.assertEqual(start_res.status_code, status.HTTP_201_CREATED)
        self.assertTrue(SharingSession.objects.filter(tourist=self.tourist, is_active=True).exists())

        # 2. Upload valid coordinates
        share_res = self.client.post(
            reverse("locations:api_share_location"),
            data={"latitude": "12.9716000", "longitude": "77.5946000", "accuracy": 15.0},
            content_type="application/json",
        )
        self.assertEqual(share_res.status_code, status.HTTP_200_OK)
        self.assertEqual(Location.objects.filter(tourist=self.tourist).count(), 1)

        # 3. Stop session
        stop_res = self.client.post(reverse("locations:api_stop_sharing"))
        self.assertEqual(stop_res.status_code, status.HTTP_200_OK)
        self.assertFalse(SharingSession.objects.filter(tourist=self.tourist, is_active=True).exists())

        # 4. Attempting upload after stopping should be rejected (400)
        reject_res = self.client.post(
            reverse("locations:api_share_location"),
            data={"latitude": "12.9716000", "longitude": "77.5946000"},
            content_type="application/json",
        )
        self.assertEqual(reject_res.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("No active sharing session", reject_res.json()["error"])

    def test_coordinate_validation(self):
        SharingSession.objects.create(tourist=self.tourist, is_active=True)

        # Out-of-bounds latitude (>90)
        res_bad_lat = self.client.post(
            reverse("locations:api_share_location"),
            data={"latitude": "95.0000000", "longitude": "77.0000000"},
            content_type="application/json",
        )
        self.assertEqual(res_bad_lat.status_code, status.HTTP_400_BAD_REQUEST)

        # Negative accuracy (<0)
        res_bad_acc = self.client.post(
            reverse("locations:api_share_location"),
            data={"latitude": "12.0000000", "longitude": "77.0000000", "accuracy": -5.0},
            content_type="application/json",
        )
        self.assertEqual(res_bad_acc.status_code, status.HTTP_400_BAD_REQUEST)

    def test_purge_old_locations_command(self):
        # Create an obsolete location (40 days old)
        old_time = timezone.now() - timedelta(days=40)
        loc_old = Location.objects.create(
            tourist=self.tourist,
            latitude="12.0",
            longitude="77.0",
            source=Location.SOURCE_SHARING,
        )
        Location.objects.filter(id=loc_old.id).update(recorded_at=old_time)

        # Create a fresh location (2 days old)
        fresh_time = timezone.now() - timedelta(days=2)
        loc_fresh = Location.objects.create(
            tourist=self.tourist,
            latitude="13.0",
            longitude="78.0",
            source=Location.SOURCE_SHARING,
        )
        Location.objects.filter(id=loc_fresh.id).update(recorded_at=fresh_time)

        # Execute purge command
        out = StringIO()
        call_command("purge_old_locations", stdout=out)

        # loc_old should be gone, loc_fresh should remain
        self.assertFalse(Location.objects.filter(id=loc_old.id).exists())
        self.assertTrue(Location.objects.filter(id=loc_fresh.id).exists())
