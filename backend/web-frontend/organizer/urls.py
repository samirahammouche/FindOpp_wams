from django.urls import path

from . import views

app_name = 'organizer'

urlpatterns = [
    path('', views.overview, name='overview'),
    path('publications/', views.publications, name='publications'),
    path('publications/new/', views.publication_create, name='publication_create'),
    path('publications/<int:publication_id>/edit/', views.publication_edit, name='publication_edit'),
    path('profile/', views.profile, name='profile'),
    path('profile/edit/', views.profile_edit, name='profile_edit'),
]
