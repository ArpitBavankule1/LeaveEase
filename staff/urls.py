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

    # Detail & Review Routes (Mentor)
    path('mentor/students/<int:pk>/', views.mentor_student_detail, name='mentor_student_detail'),
    path('mentor/application/<int:pk>/', views.mentor_application_detail, name='mentor_application_detail'),

    # Class Teacher Dashboard Routes (5 Core Sections)
    path('teacher/', views.teacher_overview, name='teacher_overview'),
    path('teacher/pending/', views.teacher_pending_requests, name='teacher_pending'),
    path('teacher/approved/', views.teacher_approved_requests, name='teacher_approved'),
    path('teacher/rejected/', views.teacher_rejected_requests, name='teacher_rejected'),
    path('teacher/students/', views.teacher_student_profiles, name='teacher_students'),

    # Detail & Review Routes (Class Teacher)
    path('teacher/students/<int:pk>/', views.teacher_student_detail, name='teacher_student_detail'),
    path('teacher/application/<int:pk>/', views.teacher_application_detail, name='teacher_application_detail'),

    # Secure proof document download
    path('document/<int:pk>/download/', views.download_document, name='download_document'),
]
