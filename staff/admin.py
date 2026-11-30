"""
staff/admin.py
==============
Admin configuration for StaffProfile model.
"""

from django.contrib import admin
from .models import StaffProfile


@admin.register(StaffProfile)
class StaffProfileAdmin(admin.ModelAdmin):
    list_display = ('user', 'staff_id', 'department', 'designation', 'assigned_division', 'assigned_batch', 'mobile_number', 'created_at')
    list_filter = ('department', 'designation', 'assigned_division', 'assigned_batch')
    search_fields = ('user__username', 'user__first_name', 'user__last_name', 'staff_id', 'mobile_number')
    raw_id_fields = ('user',)
