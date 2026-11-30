from django.urls import path
from . import views

app_name = "tourists"

urlpatterns = [
    path("profile/", views.profile_view, name="profile"),
    path("contacts/", views.contacts_list_view, name="contacts"),
    path("contacts/add/", views.contact_create_view, name="contact_add"),
    path("contacts/<int:contact_id>/edit/", views.contact_edit_view, name="contact_edit"),
    path("contacts/<int:contact_id>/delete/", views.contact_delete_view, name="contact_delete"),
    # API endpoints
    path("api/profile/", views.ProfileAPIView.as_view(), name="api_profile"),
    path("api/contacts/", views.ContactListCreateAPIView.as_view(), name="api_contacts_list_create"),
    path("api/contacts/<int:contact_id>/", views.ContactDetailAPIView.as_view(), name="api_contact_detail"),
]
