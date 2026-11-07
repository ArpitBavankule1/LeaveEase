"""
attendance/urls.py
==================
URL configuration for the attendance application.
"""

from django.urls import path
from . import views

app_name = 'attendance'

urlpatterns = [
    path('', views.index, name='index'),
]
