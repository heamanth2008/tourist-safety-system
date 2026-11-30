from django import forms
from .models import TouristProfile, EmergencyContact, validate_profile_photo
from accounts.forms import validate_phone


class TouristProfileForm(forms.ModelForm):
    class Meta:
        model = TouristProfile
        fields = ["full_name", "mobile_number", "profile_photo"]
        widgets = {
            "full_name": forms.TextInput(attrs={"class": "form-input", "placeholder": "Full Name"}),
            "mobile_number": forms.TextInput(attrs={"class": "form-input", "placeholder": "+1234567890"}),
            "profile_photo": forms.FileInput(attrs={"class": "form-file"}),
        }

    def clean_mobile_number(self):
        return validate_phone(self.cleaned_data["mobile_number"])

    def clean_profile_photo(self):
        photo = self.cleaned_data.get("profile_photo")
        if photo and hasattr(photo, "size"):
            validate_profile_photo(photo)
        return photo


class EmergencyContactForm(forms.ModelForm):
    class Meta:
        model = EmergencyContact
        fields = ["contact_name", "relationship", "phone_number", "is_primary"]
        widgets = {
            "contact_name": forms.TextInput(attrs={"class": "form-input", "placeholder": "Contact Name"}),
            "relationship": forms.TextInput(attrs={"class": "form-input", "placeholder": "e.g. Spouse, Parent, Friend"}),
            "phone_number": forms.TextInput(attrs={"class": "form-input", "placeholder": "+1234567890"}),
            "is_primary": forms.CheckboxInput(attrs={"style": "margin-right: 0.5rem;"}),
        }

    def clean_phone_number(self):
        return validate_phone(self.cleaned_data["phone_number"])
