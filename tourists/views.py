from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.http import Http404
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from accounts.decorators import tourist_required
from core.permissions import IsTourist
from .models import TouristProfile, EmergencyContact
from .forms import TouristProfileForm, EmergencyContactForm
from .serializers import TouristProfileSerializer, EmergencyContactSerializer


@tourist_required
def profile_view(request):
    profile, _ = TouristProfile.objects.get_or_create(
        user=request.user,
        defaults={"full_name": request.user.username or "Tourist User", "mobile_number": ""},
    )

    if request.method == "POST":
        form = TouristProfileForm(request.POST, request.FILES, instance=profile)
        if form.is_valid():
            form.save()
            messages.success(request, "Your profile has been updated successfully.")
            return redirect("tourists:profile")
    else:
        form = TouristProfileForm(instance=profile)

    return render(request, "tourist/profile.html", {"form": form, "profile": profile})


@tourist_required
def contacts_list_view(request):
    profile = get_object_or_404(TouristProfile, user=request.user)
    contacts = profile.emergency_contacts.all()
    return render(request, "tourist/contacts.html", {"contacts": contacts, "profile": profile})


@tourist_required
def contact_create_view(request):
    profile = get_object_or_404(TouristProfile, user=request.user)
    if request.method == "POST":
        form = EmergencyContactForm(request.POST)
        if form.is_valid():
            contact = form.save(commit=False)
            contact.profile = profile
            contact.save()
            messages.success(request, f"Emergency contact '{contact.contact_name}' added successfully.")
            return redirect("tourists:contacts")
    else:
        form = EmergencyContactForm()

    return render(request, "tourist/contact_form.html", {"form": form, "action": "Add Contact"})


@tourist_required
def contact_edit_view(request, contact_id):
    profile = get_object_or_404(TouristProfile, user=request.user)
    contact = get_object_or_404(EmergencyContact, id=contact_id, profile=profile)

    if request.method == "POST":
        form = EmergencyContactForm(request.POST, instance=contact)
        if form.is_valid():
            form.save()
            messages.success(request, f"Emergency contact '{contact.contact_name}' updated.")
            return redirect("tourists:contacts")
    else:
        form = EmergencyContactForm(instance=contact)

    return render(request, "tourist/contact_form.html", {"form": form, "action": "Edit Contact", "contact": contact})


@tourist_required
def contact_delete_view(request, contact_id):
    profile = get_object_or_404(TouristProfile, user=request.user)
    contact = get_object_or_404(EmergencyContact, id=contact_id, profile=profile)

    if request.method == "POST":
        name = contact.contact_name
        contact.delete()
        messages.success(request, f"Emergency contact '{name}' has been deleted.")
        return redirect("tourists:contacts")

    return render(request, "tourist/contact_confirm_delete.html", {"contact": contact})


# --- DRF REST API Endpoints ---

class ProfileAPIView(APIView):
    permission_classes = [IsTourist]

    def get(self, request):
        profile = get_object_or_404(TouristProfile, user=request.user)
        serializer = TouristProfileSerializer(profile)
        return Response(serializer.data)

    def put(self, request):
        profile = get_object_or_404(TouristProfile, user=request.user)
        serializer = TouristProfileSerializer(profile, data=request.data, partial=True)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class ContactListCreateAPIView(APIView):
    permission_classes = [IsTourist]

    def get(self, request):
        profile = get_object_or_404(TouristProfile, user=request.user)
        contacts = profile.emergency_contacts.all()
        serializer = EmergencyContactSerializer(contacts, many=True)
        return Response(serializer.data)

    def post(self, request):
        profile = get_object_or_404(TouristProfile, user=request.user)
        serializer = EmergencyContactSerializer(data=request.data)
        if serializer.is_valid():
            serializer.save(profile=profile)
            return Response(serializer.data, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class ContactDetailAPIView(APIView):
    permission_classes = [IsTourist]

    def get_object(self, contact_id, user):
        profile = get_object_or_404(TouristProfile, user=user)
        return get_object_or_404(EmergencyContact, id=contact_id, profile=profile)

    def get(self, request, contact_id):
        contact = self.get_object(contact_id, request.user)
        serializer = EmergencyContactSerializer(contact)
        return Response(serializer.data)

    def put(self, request, contact_id):
        contact = self.get_object(contact_id, request.user)
        serializer = EmergencyContactSerializer(contact, data=request.data, partial=True)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    def delete(self, request, contact_id):
        contact = self.get_object(contact_id, request.user)
        contact.delete()
        return Response({"message": "Contact deleted successfully."}, status=status.HTTP_204_NO_CONTENT)
