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
    # Authentication & OTP Workflow
    path('login/', views.login_view, name='login'),
    path('logout/', views.logout_view, name='logout'),
    path('register/', views.register_view, name='register'),
    path('resend-otp/', views.resend_otp_view, name='resend_otp'),
    path('update-password/', views.update_password_view, name='update_password'),
    path('forgot-password/', views.forgot_password_view, name='forgot_password'),
    path('reset-password/', views.reset_password_view, name='reset_password'),

    # Backward compatibility registration endpoints
    path('register/student/', views.register_student, name='register_student'),
    path('register/staff/', views.register_staff, name='register_staff'),

    # Dashboards (Role-based & dedicated endpoints)
    path('dashboard/', views.dashboard, name='dashboard'),
    path('dashboard/student/', views.student_dashboard, name='student_dashboard'),
    path('dashboard/mentor/', views.mentor_dashboard, name='mentor_dashboard'),
    path('dashboard/teacher/', views.class_teacher_dashboard, name='class_teacher_dashboard'),
    path('dashboard/hod/', views.hod_dashboard, name='hod_dashboard'),
    path('profile/', views.profile_view, name='profile'),
]
