"""
calendar_management/urls.py
============================
URL configuration for the academic calendar module.
"""

from django.urls import path
from . import views

app_name = 'calendar_management'

urlpatterns = [
    # Academic Calendar Overview & Date Management
    path('', views.calendar_overview, name='overview'),
    path('add/', views.create_calendar_date, name='create_date'),
    path('teaching-days/', views.teaching_days_list, name='teaching_days'),
    path('holidays/', views.holidays_list, name='holidays'),
    path('<int:pk>/delete/', views.delete_calendar_date, name='delete_date'),
]
