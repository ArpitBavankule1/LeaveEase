"""
calendar_management/admin.py
============================
Admin configuration for AcademicCalendar model.
"""

from django.contrib import admin
from .models import AcademicCalendar


@admin.register(AcademicCalendar)
class AcademicCalendarAdmin(admin.ModelAdmin):
    list_display = (
        'title',
        'day_type',
        'calendar_date',
        'is_teaching_day',
        'is_holiday',
        'department',
        'maintained_by',
        'created_at',
    )
    list_filter = ('day_type', 'is_teaching_day', 'is_holiday', 'department', 'calendar_date')
    search_fields = ('title', 'description', 'holiday_info', 'teaching_day_info', 'maintained_by__username')
