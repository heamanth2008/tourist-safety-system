from django.test import TestCase, Client
from django.contrib.auth import get_user_model
from django.urls import reverse
from django.core.cache import cache
from tourists.models import TouristProfile, EmergencyContact
from notifications.models import Notification

User = get_user_model()


class AuthAndRegistrationTests(TestCase):
    def setUp(self):
        self.client = Client()
        cache.clear()
        self.reg_data = {
            "full_name": "Alice Tourist",
            "email": "alice@example.com",
            "mobile_number": "+1234567890",
            "password": "SecurePassword123!",
            "confirm_password": "SecurePassword123!",
            "emergency_contact_name": "Bob Emergency",
            "emergency_contact_relationship": "Brother",
            "emergency_contact_number": "+1987654321",
            "privacy_policy_accepted": "on",
        }

    def test_successful_tourist_registration(self):
        response = self.client.post(reverse("accounts:register"), data=self.reg_data)
        self.assertEqual(response.status_code, 302)  # Redirects to login
        self.assertTrue(User.objects.filter(email="alice@example.com").exists())

        user = User.objects.get(email="alice@example.com")
        self.assertEqual(user.role, User.ROLE_TOURIST)
        self.assertTrue(hasattr(user, "tourist_profile"))

        profile = user.tourist_profile
        self.assertEqual(profile.full_name, "Alice Tourist")
        self.assertTrue(profile.privacy_policy_accepted)

        contacts = profile.emergency_contacts.all()
        self.assertEqual(contacts.count(), 1)
        primary = contacts.first()
        self.assertEqual(primary.contact_name, "Bob Emergency")
        self.assertTrue(primary.is_primary)

        # Check welcome notification
        self.assertTrue(Notification.objects.filter(user=user, notification_type=Notification.TYPE_REGISTRATION).exists())

    def test_registration_password_mismatch(self):
        bad_data = self.reg_data.copy()
        bad_data["confirm_password"] = "MismatchedPassword123!"
        response = self.client.post(reverse("accounts:register"), data=bad_data)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Passwords do not match.")
        self.assertFalse(User.objects.filter(email="alice@example.com").exists())

    def test_registration_privacy_required(self):
        bad_data = self.reg_data.copy()
        del bad_data["privacy_policy_accepted"]
        response = self.client.post(reverse("accounts:register"), data=bad_data)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "You must accept the privacy policy to register.")

    def test_login_and_role_redirect(self):
        user = User.objects.create_user(email="test@example.com", password="Password123!", role=User.ROLE_TOURIST)
        TouristProfile.objects.create(user=user, full_name="Test User", mobile_number="+1234567890")

        response = self.client.post(reverse("accounts:login"), data={
            "email": "test@example.com",
            "password": "Password123!"
        })
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.url, "/tourist/dashboard/")

    def test_login_rate_limiting_lockout(self):
        User.objects.create_user(email="lockout@example.com", password="CorrectPassword123!", role=User.ROLE_TOURIST)

        # Fail 5 times
        for _ in range(5):
            self.client.post(reverse("accounts:login"), data={
                "email": "lockout@example.com",
                "password": "WrongPassword!"
            })

        # 6th attempt should be locked out
        response = self.client.post(reverse("accounts:login"), data={
            "email": "lockout@example.com",
            "password": "CorrectPassword123!"  # Even with correct password, blocked
        })
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "temporarily locked")

    def test_role_based_access_control(self):
        tourist = User.objects.create_user(email="t1@example.com", password="Pass123!", role=User.ROLE_TOURIST)
        TouristProfile.objects.create(user=tourist, full_name="T1", mobile_number="+1234567890")

        admin = User.objects.create_user(email="admin@example.com", password="Pass123!", role=User.ROLE_ADMIN)
        team_user = User.objects.create_user(email="team@example.com", password="Pass123!", role=User.ROLE_RESPONSE_TEAM)
        from teams.models import ResponseTeam
        ResponseTeam.objects.create(user=team_user, team_name="Test Team", contact_number="+15551234567")

        # Tourist accessing admin dashboard -> 403 Forbidden
        self.client.force_login(tourist)
        res_admin = self.client.get(reverse("core:admin_dashboard"))
        self.assertEqual(res_admin.status_code, 403)

        # Tourist accessing response dashboard -> 403 Forbidden
        res_team = self.client.get(reverse("teams:dashboard"))
        self.assertEqual(res_team.status_code, 403)

        # Tourist accessing tourist dashboard -> 200 OK
        res_tourist = self.client.get(reverse("tourist_dashboard"))
        self.assertEqual(res_tourist.status_code, 200)

        # Response team accessing admin dashboard -> 403 Forbidden
        self.client.force_login(team_user)
        self.assertEqual(self.client.get(reverse("core:admin_dashboard")).status_code, 403)
        self.assertEqual(self.client.get(reverse("teams:dashboard")).status_code, 200)

        # Admin accessing admin dashboard -> 200 OK
        self.client.force_login(admin)
        self.assertEqual(self.client.get(reverse("core:admin_dashboard")).status_code, 200)
