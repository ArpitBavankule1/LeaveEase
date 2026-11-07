"""
accounts/admin.py
=================
Admin configuration for custom User, Department, and Profile models.
"""

from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin

from .models import Department, StaffProfile, StudentProfile, User


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    """Extends the default UserAdmin to include the role field."""

    list_display = ('username', 'email', 'first_name', 'last_name', 'role', 'is_active')
    list_filter = ('role', 'is_active', 'is_staff')
    search_fields = ('username', 'email', 'first_name', 'last_name')
    fieldsets = BaseUserAdmin.fieldsets + (
        ('LeaveEase Role', {'fields': ('role',)}),
    )
    add_fieldsets = BaseUserAdmin.add_fieldsets + (
        ('LeaveEase Role', {'fields': ('role',)}),
    )


@admin.register(Department)
class DepartmentAdmin(admin.ModelAdmin):
    list_display = ('name', 'code')
    search_fields = ('name', 'code')


@admin.register(StudentProfile)
class StudentProfileAdmin(admin.ModelAdmin):
    list_display = ('user', 'roll_number', 'department', 'batch', 'section', 'mentor', 'class_teacher')
    list_filter = ('department', 'batch', 'section')
    search_fields = ('user__username', 'user__first_name', 'user__last_name', 'roll_number')
    raw_id_fields = ('user', 'mentor', 'class_teacher')


@admin.register(StaffProfile)
class StaffProfileAdmin(admin.ModelAdmin):
    list_display = ('user', 'department', 'designation')
    list_filter = ('department',)
    search_fields = ('user__username', 'user__first_name', 'user__last_name')
    raw_id_fields = ('user',)
