"""
students/urls.py
================
URL routing for the complete LeaveEase Student Dashboard:
- /students/ (Overview)
- /students/apply/ (Apply for Leave)
- /students/applications/ (My Applications)
- /students/applications/pending/ (Pending Applications)
- /students/applications/approved/ (Approved Applications)
- /students/applications/rejected/ (Rejected Applications)
- /students/track/<pk>/ (Track Application)
- /students/profile/ (Profile)
- /students/document/<pk>/download/ (Secure Document Download)
"""

from django.urls import path
from . import views

app_name = 'students'

urlpatterns = [
    # 1. Overview
    path('', views.student_dashboard_overview, name='overview'),
    path('dashboard/', views.student_dashboard_overview, name='dashboard'),

    # 2. Apply for Leave
    path('apply/', views.apply_leave, name='apply_leave'),

    # 3. My Applications (All)
    path('applications/', views.my_applications, name='my_applications'),

    # 4. Pending Applications
    path('applications/pending/', views.pending_applications, name='pending_applications'),

    # 5. Approved Applications
    path('applications/approved/', views.approved_applications, name='approved_applications'),

    # 6. Rejected Applications
    path('applications/rejected/', views.rejected_applications, name='rejected_applications'),

    # 7. Track Application
    path('track/<int:pk>/', views.track_application, name='track_application'),

    # 8. Profile, Printable Form & Protected Photograph
    path('profile/', views.student_profile_view, name='profile'),
    path('profile/print/', views.student_profile_print_view, name='profile_print'),
    path('photo/<int:pk>/', views.student_photo_view, name='student_photo'),

    # Secure proof document download
    path('document/<int:pk>/download/', views.download_document, name='download_document'),
]
