"""
reports/urls.py
===============
URL configuration for the reports application.
"""

from django.urls import path
from . import views

app_name = 'reports'

urlpatterns = [
    path('', views.index, name='index'),
]
