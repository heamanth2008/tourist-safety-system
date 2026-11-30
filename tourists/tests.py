from django.test import TestCase, Client
from django.contrib.auth import get_user_model
from django.urls import reverse
from rest_framework import status
from .models import TouristProfile, EmergencyContact

User = get_user_model()


class TouristProfileAndContactsTests(TestCase):
    def setUp(self):
        self.client = Client()
        self.user = User.objects.create_user(
            email="tourist_p3@example.com",
            password="Password123!",
            role=User.ROLE_TOURIST,
        )
        self.profile = TouristProfile.objects.create(
            user=self.user,
            full_name="Sarah Connor",
            mobile_number="+15551234567",
            privacy_policy_accepted=True,
        )
        self.client.force_login(self.user)

    def test_profile_view_and_update(self):
        response = self.client.get(reverse("tourists:profile"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Sarah Connor")

        # Update profile
        update_res = self.client.post(reverse("tourists:profile"), data={
            "full_name": "Sarah Connor Updated",
            "mobile_number": "+15559876543",
        })
        self.assertEqual(update_res.status_code, 302)
        self.profile.refresh_from_db()
        self.assertEqual(self.profile.full_name, "Sarah Connor Updated")
        self.assertEqual(self.profile.mobile_number, "+15559876543")

    def test_emergency_contact_crud_and_single_primary_enforcement(self):
        # 1. Add first contact (Primary)
        add_res1 = self.client.post(reverse("tourists:contact_add"), data={
            "contact_name": "John Connor",
            "relationship": "Son",
            "phone_number": "+15551112222",
            "is_primary": "on",
        })
        self.assertEqual(add_res1.status_code, 302)
        c1 = EmergencyContact.objects.get(contact_name="John Connor")
        self.assertTrue(c1.is_primary)

        # 2. Add second contact also marked Primary
        add_res2 = self.client.post(reverse("tourists:contact_add"), data={
            "contact_name": "Kyle Reese",
            "relationship": "Partner",
            "phone_number": "+15553334444",
            "is_primary": "on",
        })
        self.assertEqual(add_res2.status_code, 302)
        c2 = EmergencyContact.objects.get(contact_name="Kyle Reese")
        self.assertTrue(c2.is_primary)

        # c1 should automatically have been updated to not primary
        c1.refresh_from_db()
        self.assertFalse(c1.is_primary)

        # 3. Edit contact
        edit_res = self.client.post(reverse("tourists:contact_edit", args=[c1.id]), data={
            "contact_name": "John Connor Jr.",
            "relationship": "Son",
            "phone_number": "+15551119999",
        })
        self.assertEqual(edit_res.status_code, 302)
        c1.refresh_from_db()
        self.assertEqual(c1.contact_name, "John Connor Jr.")

        # 4. Delete contact
        del_res = self.client.post(reverse("tourists:contact_delete", args=[c1.id]))
        self.assertEqual(del_res.status_code, 302)
        self.assertFalse(EmergencyContact.objects.filter(id=c1.id).exists())

    def test_profile_and_contacts_rest_api(self):
        # Profile API
        api_profile = self.client.get(reverse("tourists:api_profile"))
        self.assertEqual(api_profile.status_code, status.HTTP_200_OK)
        self.assertEqual(api_profile.json()["full_name"], "Sarah Connor")

        # Create contact via API
        api_post = self.client.post(
            reverse("tourists:api_contacts_list_create"),
            data={"contact_name": "API Contact", "relationship": "Friend", "phone_number": "+15558887777", "is_primary": True},
            content_type="application/json",
        )
        self.assertEqual(api_post.status_code, status.HTTP_201_CREATED)
        created_id = api_post.json()["id"]

        # Read contact via API
        api_detail = self.client.get(reverse("tourists:api_contact_detail", args=[created_id]))
        self.assertEqual(api_detail.status_code, status.HTTP_200_OK)
        self.assertEqual(api_detail.json()["contact_name"], "API Contact")
