"""
accounts/admin.py
=================
Admin configuration for custom User and Department models.
"""

from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin

from .models import AccountLifecycleAudit, Department, EmailOTP, StaffRegistrationRequest, User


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
    list_display = ('name', 'code', 'created_at')
    search_fields = ('name', 'code')


@admin.register(StaffRegistrationRequest)
class StaffRegistrationRequestAdmin(admin.ModelAdmin):
    list_display = (
        'full_name', 'official_email', 'employee_id',
        'requested_role', 'department', 'status',
        'email_verified', 'reviewed_by', 'created_at',
    )
    list_filter = ('status', 'requested_role', 'department', 'email_verified')
    search_fields = ('full_name', 'official_email', 'employee_id')
    readonly_fields = ('created_at', 'updated_at', 'reviewed_at')


@admin.register(EmailOTP)
class EmailOTPAdmin(admin.ModelAdmin):
    list_display = ('email', 'purpose', 'attempts', 'is_used', 'expires_at', 'created_at')
    list_filter = ('purpose', 'is_used')
    search_fields = ('email',)
    readonly_fields = ('otp_hash', 'created_at', 'used_at')


@admin.register(AccountLifecycleAudit)
class AccountLifecycleAuditAdmin(admin.ModelAdmin):
    list_display = ('action', 'target_username_snapshot', 'target_email_snapshot', 'target_role', 'performed_by', 'created_at')
    list_filter = ('action', 'target_role', 'created_at')
    search_fields = ('target_username_snapshot', 'target_email_snapshot', 'reason')
    readonly_fields = ('created_at', 'dependent_records_snapshot')
