"""
URL configuration for LeaveEase project.

Routes top-level URLs to the appropriate app.
"""

from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path('admin/', admin.site.urls),
    path('accounts/', include('accounts.urls')),
    path('leaves/', include('leaves.urls')),
    path('', include('core.urls')),
]
