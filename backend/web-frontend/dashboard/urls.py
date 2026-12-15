from django.urls import path

from . import views

app_name = "dashboard"

urlpatterns = [
    path("", views.dashboard, name="index"),
    path("organizers/<int:organizer_id>/approve/", views.approve_organizer, name="approve_organizer"),
    path("organizers/<int:organizer_id>/reject/", views.reject_organizer, name="reject_organizer"),
    path("events/<int:event_id>/approve/", views.approve_event, name="approve_event"),
    path("events/<int:event_id>/reject/", views.reject_event, name="reject_event"),
]