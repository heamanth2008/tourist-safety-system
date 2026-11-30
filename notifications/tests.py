from django.test import TestCase, Client
from django.contrib.auth import get_user_model
from django.urls import reverse
from rest_framework import status
from .models import Notification
from .services import notify

User = get_user_model()


class NotificationCenterTests(TestCase):
    def setUp(self):
        self.client = Client()
        self.user = User.objects.create_user(
            email="notif_user@example.com",
            password="Password123!",
            role=User.ROLE_TOURIST,
        )
        self.client.force_login(self.user)

    def test_unread_count_and_mark_read_apis(self):
        # Create notifications via service
        notify(self.user, "Alert 1", "Message 1", Notification.TYPE_REGISTRATION)
        n2 = notify(self.user, "Alert 2", "Message 2", Notification.TYPE_INCIDENT)

        # Check unread count
        count_res = self.client.get(reverse("notifications:api_unread_count"))
        self.assertEqual(count_res.status_code, status.HTTP_200_OK)
        self.assertEqual(count_res.json()["unread_count"], 2)

        # Mark single as read
        read_res = self.client.post(reverse("notifications:api_mark_read", args=[n2.id]))
        self.assertEqual(read_res.status_code, status.HTTP_200_OK)

        n2.refresh_from_db()
        self.assertTrue(n2.is_read)

        # Check updated count
        count_res2 = self.client.get(reverse("notifications:api_unread_count"))
        self.assertEqual(count_res2.json()["unread_count"], 1)

        # Mark all as read
        all_read_res = self.client.post(reverse("notifications:api_read_all"))
        self.assertEqual(all_read_res.status_code, status.HTTP_200_OK)

        count_res3 = self.client.get(reverse("notifications:api_unread_count"))
        self.assertEqual(count_res3.json()["unread_count"], 0)
