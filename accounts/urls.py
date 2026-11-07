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
    # Authentication
    path('login/', views.login_view, name='login'),
    path('logout/', views.logout_view, name='logout'),

    # Registration
    path('register/', views.register_student, name='register_student'),
    path('register/staff/', views.register_staff, name='register_staff'),

    # Dashboard & Profile
    path('dashboard/', views.dashboard, name='dashboard'),
    path('profile/', views.profile_view, name='profile'),
]
