import re
from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.utils import timezone
from django.db import transaction
from tourists.models import TouristProfile, EmergencyContact, validate_profile_photo
from notifications.services import notify
from notifications.models import Notification

User = get_user_model()

PHONE_REGEX = re.compile(r"^\+?[0-9]{7,15}$")


def validate_phone(value):
    cleaned = value.strip().replace(" ", "").replace("-", "")
    if not PHONE_REGEX.match(cleaned):
        raise ValidationError("Enter a valid phone number (7 to 15 digits, optional leading +).")
    return cleaned


class TouristRegistrationForm(forms.Form):
    full_name = forms.CharField(
        max_length=150,
        required=True,
        widget=forms.TextInput(attrs={"class": "form-input", "placeholder": "Jane Doe"}),
    )
    email = forms.EmailField(
        required=True,
        widget=forms.EmailInput(attrs={"class": "form-input", "placeholder": "jane.doe@example.com"}),
    )
    mobile_number = forms.CharField(
        max_length=20,
        required=True,
        widget=forms.TextInput(attrs={"class": "form-input", "placeholder": "+1234567890"}),
    )
    password = forms.CharField(
        required=True,
        widget=forms.PasswordInput(attrs={"class": "form-input", "placeholder": "At least 8 characters"}),
    )
    confirm_password = forms.CharField(
        required=True,
        widget=forms.PasswordInput(attrs={"class": "form-input", "placeholder": "Confirm password"}),
    )
    emergency_contact_name = forms.CharField(
        max_length=120,
        required=True,
        widget=forms.TextInput(attrs={"class": "form-input", "placeholder": "John Doe"}),
    )
    emergency_contact_relationship = forms.CharField(
        max_length=60,
        required=True,
        widget=forms.TextInput(attrs={"class": "form-input", "placeholder": "Spouse / Parent / Friend"}),
    )
    emergency_contact_number = forms.CharField(
        max_length=20,
        required=True,
        widget=forms.TextInput(attrs={"class": "form-input", "placeholder": "+1987654321"}),
    )
    profile_photo = forms.ImageField(
        required=False,
        widget=forms.FileInput(attrs={"class": "form-file"}),
    )
    privacy_policy_accepted = forms.BooleanField(
        required=True,
        error_messages={"required": "You must accept the privacy policy to register."},
    )

    def clean_email(self):
        email = self.cleaned_data.get("email").strip().lower()
        if User.objects.filter(email=email).exists():
            raise ValidationError("An account with this email already exists.")
        return email

    def clean_mobile_number(self):
        return validate_phone(self.cleaned_data.get("mobile_number"))

    def clean_emergency_contact_number(self):
        return validate_phone(self.cleaned_data.get("emergency_contact_number"))

    def clean_profile_photo(self):
        photo = self.cleaned_data.get("profile_photo")
        if photo:
            validate_profile_photo(photo)
        return photo

    def clean(self):
        cleaned_data = super().clean()
        password = cleaned_data.get("password")
        confirm_password = cleaned_data.get("confirm_password")

        if password and confirm_password:
            if password != confirm_password:
                self.add_error("confirm_password", "Passwords do not match.")
            else:
                validate_password(password)
        return cleaned_data

    @transaction.atomic
    def save(self):
        cd = self.cleaned_data
        # 1. Create User
        user = User.objects.create_user(
            email=cd["email"],
            password=cd["password"],
            role=User.ROLE_TOURIST,
        )

        # 2. Create TouristProfile
        profile = TouristProfile.objects.create(
            user=user,
            full_name=cd["full_name"].strip(),
            mobile_number=cd["mobile_number"],
            profile_photo=cd.get("profile_photo"),
            privacy_policy_accepted=True,
            privacy_policy_accepted_at=timezone.now(),
        )

        # 3. Create Primary EmergencyContact
        EmergencyContact.objects.create(
            profile=profile,
            contact_name=cd["emergency_contact_name"].strip(),
            relationship=cd["emergency_contact_relationship"].strip(),
            phone_number=cd["emergency_contact_number"],
            is_primary=True,
        )

        # 4. Generate Welcome Notification
        notify(
            user=user,
            title="Registration Successful",
            message="Welcome to the Tourist Safety Monitoring System. Your account and emergency contacts have been set up.",
            notification_type=Notification.TYPE_REGISTRATION,
        )

        return user


class LoginForm(forms.Form):
    email = forms.EmailField(
        required=True,
        widget=forms.EmailInput(attrs={"class": "form-input", "placeholder": "your.email@example.com", "autocomplete": "email"}),
    )
    password = forms.CharField(
        required=True,
        widget=forms.PasswordInput(attrs={"class": "form-input", "placeholder": "Your password", "autocomplete": "current-password"}),
    )
