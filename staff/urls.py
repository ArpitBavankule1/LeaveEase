"""
staff/urls.py
=============
URL configuration for the staff application.
"""

from django.urls import path
from . import views

app_name = 'staff'

urlpatterns = [
    path('', views.index, name='index'),
]
