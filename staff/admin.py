"""
staff/admin.py
==============
Admin configuration for StaffProfile model.
"""

from django.contrib import admin
from .models import AcademicPerformanceRecord, MentoringMeetingLog, MentoringRecord, StaffProfile


@admin.register(StaffProfile)
class StaffProfileAdmin(admin.ModelAdmin):
    list_display = ('user', 'staff_id', 'department', 'designation', 'assigned_division', 'assigned_batch', 'mobile_number', 'created_at')
    list_filter = ('department', 'designation', 'assigned_division', 'assigned_batch')
    search_fields = ('user__username', 'user__first_name', 'user__last_name', 'staff_id', 'mobile_number')
    raw_id_fields = ('user',)


@admin.register(MentoringRecord)
class MentoringRecordAdmin(admin.ModelAdmin):
    list_display = ('student', 'allotment_date', 'overall_progress', 'behaviour_discipline', 'referred_to', 'updated_at')
    list_filter = ('overall_progress', 'behaviour_discipline', 'referred_to')
    search_fields = ('student__roll_number', 'student__user__first_name', 'student__user__last_name')
    raw_id_fields = ('student', 'updated_by')


@admin.register(AcademicPerformanceRecord)
class AcademicPerformanceRecordAdmin(admin.ModelAdmin):
    list_display = ('student', 'semester', 'sgpa', 'cgpa', 'backlogs_atkt', 'attendance_percentage', 'updated_by')
    list_filter = ('semester',)
    search_fields = ('student__roll_number', 'student__user__first_name', 'student__user__last_name', 'semester')
    raw_id_fields = ('student', 'updated_by')


@admin.register(MentoringMeetingLog)
class MentoringMeetingLogAdmin(admin.ModelAdmin):
    list_display = ('student', 'meeting_date', 'meeting_mode', 'mentor', 'created_at')
    list_filter = ('meeting_mode', 'meeting_date')
    search_fields = ('student__roll_number', 'topics_discussed', 'action_plan')
    raw_id_fields = ('student', 'mentor')
