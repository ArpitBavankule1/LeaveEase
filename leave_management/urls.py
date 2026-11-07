"""
leave_management/urls.py
========================
URL configuration for the leave_management application.
"""

from django.urls import path
from . import views

app_name = 'leave_management'

urlpatterns = [
    path('', views.index, name='index'),
]
