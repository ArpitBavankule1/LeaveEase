"""
attendance/admin.py
===================
Admin configuration for AttendanceRecord model.
"""

from django.contrib import admin
from .models import AttendanceRecord


@admin.register(AttendanceRecord)
class AttendanceRecordAdmin(admin.ModelAdmin):
    list_display = ('student', 'attended_classes', 'total_classes', 'percentage', 'is_low_attendance', 'updated_at')
    search_fields = ('student__roll_number', 'student__user__username', 'student__user__first_name')
