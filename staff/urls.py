"""
staff/urls.py
=============
URL configuration for the staff application (Mentor, Class Teacher, HOD).
"""

from django.urls import path
from . import views

app_name = 'staff'

urlpatterns = [
    # Fallback staff landing
    path('', views.mentor_overview, name='index'),

    # Mentor Dashboard Routes (5 Core Sections)
    path('mentor/', views.mentor_overview, name='mentor_overview'),
    path('mentor/pending/', views.mentor_pending_requests, name='mentor_pending'),
    path('mentor/approved/', views.mentor_approved_requests, name='mentor_approved'),
    path('mentor/rejected/', views.mentor_rejected_requests, name='mentor_rejected'),
    path('mentor/students/', views.mentor_student_profiles, name='mentor_students'),

    # Detail & Review Routes
    path('mentor/students/<int:pk>/', views.mentor_student_detail, name='mentor_student_detail'),
    path('mentor/application/<int:pk>/', views.mentor_application_detail, name='mentor_application_detail'),

    # Secure proof document download
    path('document/<int:pk>/download/', views.download_document, name='download_document'),
]
