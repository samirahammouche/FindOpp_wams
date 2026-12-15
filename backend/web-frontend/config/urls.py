from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path('django-admin/', admin.site.urls),
    path('', include('core.urls')),
    path('', include('accounts.urls')),
    path('events/', include('events.urls')),
    path('organizer/', include('organizer.urls')),
    path('organizer/', include('organizer.urls')),
    path('dashboard/', include('dashboard.urls')),

]
