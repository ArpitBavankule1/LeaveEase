"""
core/admin.py
=============
Admin registration for AcademicEvent and AttendanceRecord.
"""

from django.contrib import admin
from .models import AcademicEvent, AttendanceRecord


@admin.register(AcademicEvent)
class AcademicEventAdmin(admin.ModelAdmin):
    list_display = ('title', 'event_type', 'department', 'start_date', 'end_date', 'created_by')
    list_filter = ('event_type', 'department', 'start_date')
    search_fields = ('title', 'description')


@admin.register(AttendanceRecord)
class AttendanceRecordAdmin(admin.ModelAdmin):
    list_display = ('student', 'attended_classes', 'total_classes', 'percentage', 'last_updated')
    search_fields = ('student__roll_number', 'student__user__first_name', 'student__user__last_name')
