"""
attendance/urls.py
==================
URL configuration for the student attendance module.
"""

from django.urls import path
from . import views

app_name = 'attendance'

urlpatterns = [
    # Attendance Overview Hub
    path('', views.attendance_overview, name='overview'),

    # Record Daily Student Attendance
    path('record/', views.record_attendance, name='record_attendance'),

    # Manage Teaching Days (HOD)
    path('teaching-days/', views.manage_teaching_days, name='manage_teaching_days'),
    path('teaching-days/<int:pk>/delete/', views.delete_teaching_day, name='delete_teaching_day'),

    # Red List (<75%)
    path('red-list/', views.red_list, name='red_list'),

    # Periodic Reports (Monthly, 3-Month, 6-Month)
    path('reports/', views.attendance_reports, name='reports'),

    # Student Attendance Detail
    path('student/<int:pk>/', views.student_attendance_detail, name='student_detail'),
]
