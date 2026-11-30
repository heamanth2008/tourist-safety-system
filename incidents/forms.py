from django import forms
from django.utils import timezone
from .models import Incident, validate_incident_attachment


class IncidentReportForm(forms.ModelForm):
    class Meta:
        model = Incident
        fields = [
            "incident_type",
            "title",
            "description",
            "latitude",
            "longitude",
            "location_text",
            "incident_datetime",
            "contact_info",
            "attachment",
        ]
        widgets = {
            "incident_type": forms.Select(attrs={"class": "form-input"}),
            "title": forms.TextInput(attrs={"class": "form-input", "placeholder": "Brief title of the incident"}),
            "description": forms.Textarea(attrs={"class": "form-input", "rows": 4, "placeholder": "Detailed description of what occurred"}),
            "latitude": forms.HiddenInput(),
            "longitude": forms.HiddenInput(),
            "location_text": forms.TextInput(attrs={"class": "form-input", "placeholder": "Landmark, street name, or location description"}),
            "incident_datetime": forms.DateTimeInput(attrs={"class": "form-input", "type": "datetime-local"}),
            "contact_info": forms.TextInput(attrs={"class": "form-input", "placeholder": "Active phone number or room/hotel name"}),
            "attachment": forms.FileInput(attrs={"class": "form-file"}),
        }

    def clean_incident_datetime(self):
        dt = self.cleaned_data.get("incident_datetime")
        if dt and dt > timezone.now() + timezone.timedelta(minutes=5):
            raise forms.ValidationError("Incident time cannot be in the future.")
        return dt

    def clean_attachment(self):
        att = self.cleaned_data.get("attachment")
        if att and hasattr(att, "size"):
            validate_incident_attachment(att)
        return att
