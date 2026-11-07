"""
core/urls.py
============
URLs for core application (landing page, academic calendar, attendance, reports, management).
"""

from django.urls import path
from . import views

app_name = 'core'

urlpatterns = [
    path('', views.home, name='home'),

    # Academic Calendar
    path('calendar/', views.academic_calendar_view, name='academic_calendar'),
    path('calendar/add/', views.add_calendar_event, name='add_calendar_event'),
    path('calendar/<int:pk>/delete/', views.delete_calendar_event, name='delete_calendar_event'),

    # Attendance Management
    path('attendance/', views.attendance_management_view, name='attendance_management'),
    path('attendance/<int:student_id>/update/', views.update_student_attendance, name='update_student_attendance'),

    # Reports & Analytics
    path('reports/', views.hod_reports_view, name='hod_reports'),

    # Staff & Student Directory Management
    path('management/', views.staff_student_management_view, name='staff_student_management'),
    path('management/student/<int:student_id>/assign/', views.assign_student_reviewers, name='assign_student_reviewers'),
]
