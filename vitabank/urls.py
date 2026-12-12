"""
URL configuration for Vita Blood Bank project.
"""

from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static

urlpatterns = [
    # Built-in Django Admin Interface
    path('django-admin/', admin.site.urls),

    # Feature Apps
    path('', include('apps.core.urls', namespace='core')),
    path('accounts/', include('apps.accounts.urls', namespace='accounts')),
    path('blood-bank/', include('apps.blood_bank.urls', namespace='blood_bank')),
    path('support/', include('apps.support.urls', namespace='support')),
    path('notifications/', include('apps.notifications.urls', namespace='notifications')),
]

if settings.DEBUG:
    urlpatterns += static(settings.STATIC_URL, document_root=settings.STATIC_ROOT)
