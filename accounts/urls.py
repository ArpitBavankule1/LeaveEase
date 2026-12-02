"""
accounts/urls.py
================
URL configuration for the accounts app.

All paths are prefixed with ``/accounts/`` via the project-level include.
"""

from django.urls import path

from . import views

app_name = 'accounts'

urlpatterns = [
    # Standard Authentication (Login remains standard username + password)
    path('login/', views.login_view, name='login'),
    path('logout/', views.logout_view, name='logout'),

    # Email OTP Registration Workflow (Brevo Transactional Email)
    path('register/', views.register_view, name='register'),
    path('check-email/', views.check_email_view, name='check_email'),
    path('register/verify-otp/', views.verify_otp_view, name='verify_otp'),
    path('register/complete/', views.complete_registration_view, name='complete_registration'),
    path('register/resend-otp/', views.resend_otp_view, name='resend_otp'),
    path('resend-otp/', views.resend_otp_view, name='resend_otp_direct'),

    # Registration shortcut links
    path('register/student/', views.register_student, name='register_student'),
    path('register/staff/', views.register_staff, name='register_staff'),
    path('register/staff/verify-otp/', views.verify_staff_otp_view, name='verify_staff_otp'),

    # Password Management
    path('set-password/', views.set_password_view, name='set_password'),
    path('update-password/', views.set_password_view, name='update_password'),
    path('forgot-password/', views.forgot_password_view, name='forgot_password'),
    path('reset-password/', views.reset_password_view, name='reset_password'),

    # Dashboards (Role-based & dedicated endpoints)
    path('dashboard/', views.dashboard, name='dashboard'),
    path('dashboard/student/', views.student_dashboard, name='student_dashboard'),
    path('dashboard/mentor/', views.mentor_dashboard, name='mentor_dashboard'),
    path('dashboard/teacher/', views.class_teacher_dashboard, name='class_teacher_dashboard'),
    path('dashboard/hod/', views.hod_dashboard, name='hod_dashboard'),
    path('profile/', views.profile_view, name='profile'),
]
