from django.urls import path, re_path

from . import views

app_name = 'organizer'

urlpatterns = [
    path('', views.overview, name='overview'),
    path('publications/', views.publications, name='publications'),
    path('publications/new/', views.publication_create, name='publication_create'),
    path('publications/<int:publication_id>/edit/', views.publication_edit, name='publication_edit'),
    path('publications/<int:publication_id>/submit/', views.publication_submit, name='publication_submit'),
    path('publications/<int:publication_id>/duplicate/', views.publication_duplicate, name='publication_duplicate'),
    path('publications/<int:publication_id>/delete/', views.publication_delete, name='publication_delete'),
    path('profile/', views.profile, name='profile'),
    path('profile/edit/', views.profile_edit, name='profile_edit'),
    path('settings/', views.settings_view, name='settings'),
    re_path(r'^.*$', views.not_found, name='not_found'),
]
