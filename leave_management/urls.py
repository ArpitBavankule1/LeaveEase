"""
leave_management/urls.py
========================
URL routing for leave management, applications, and document downloads.
"""

from django.urls import path
from students import views as student_views

app_name = 'leave_management'

urlpatterns = [
    path('apply/', student_views.apply_leave, name='apply_leave'),
    path('applications/', student_views.my_applications, name='my_applications'),
    path('track/<int:pk>/', student_views.track_application, name='track_application'),
    path('document/<int:pk>/download/', student_views.download_document, name='download_document'),
]
