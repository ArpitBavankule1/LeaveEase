"""
calendar_management/admin.py
============================
Admin configuration for AcademicCalendar model.
"""

from django.contrib import admin
from .models import AcademicCalendar


@admin.register(AcademicCalendar)
class AcademicCalendarAdmin(admin.ModelAdmin):
    list_display = ('title', 'event_type', 'department', 'start_date', 'end_date', 'maintained_by', 'created_at')
    list_filter = ('event_type', 'department', 'start_date')
    search_fields = ('title', 'description', 'maintained_by__username')
