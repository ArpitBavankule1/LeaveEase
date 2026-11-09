"""
attendance/admin.py
===================
Admin configuration for attendance models.
"""

from django.contrib import admin
from .models import AttendanceRecord, TeachingDay, DailyAttendance


@admin.register(AttendanceRecord)
class AttendanceRecordAdmin(admin.ModelAdmin):
    list_display = ('student', 'present_days', 'teaching_days', 'percentage', 'is_low_attendance', 'updated_at')
    search_fields = ('student__roll_number', 'student__user__username', 'student__user__first_name')
    list_filter = ('student__batch', 'student__section')


@admin.register(TeachingDay)
class TeachingDayAdmin(admin.ModelAdmin):
    list_display = ('date', 'batch', 'section', 'department', 'declared_by', 'created_at')
    search_fields = ('description', 'declared_by__username')
    list_filter = ('batch', 'section', 'department')


@admin.register(DailyAttendance)
class DailyAttendanceAdmin(admin.ModelAdmin):
    list_display = ('student', 'date', 'status', 'recorded_by', 'created_at')
    search_fields = ('student__roll_number', 'student__user__first_name', 'student__user__last_name')
    list_filter = ('status', 'date')
