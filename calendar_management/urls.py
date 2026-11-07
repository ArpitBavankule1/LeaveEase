"""
calendar_management/urls.py
===========================
URL configuration for the calendar_management application.
"""

from django.urls import path
from . import views

app_name = 'calendar_management'

urlpatterns = [
    path('', views.index, name='index'),
]
