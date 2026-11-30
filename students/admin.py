"""
students/admin.py
=================
Admin configuration for StudentProfile model.
"""

from django.contrib import admin
from .models import StudentProfile


@admin.register(StudentProfile)
class StudentProfileAdmin(admin.ModelAdmin):
    list_display = ('roll_number', 'user', 'department', 'academic_year', 'batch', 'section', 'mentor', 'class_teacher')
    list_filter = ('department', 'academic_year', 'batch', 'section')
    search_fields = ('roll_number', 'user__username', 'user__first_name', 'user__last_name', 'whatsapp_number')
    raw_id_fields = ('user', 'mentor', 'class_teacher')
