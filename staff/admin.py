"""
staff/admin.py
==============
Admin configuration for StaffProfile model.
"""

from django.contrib import admin
from .models import StaffProfile


@admin.register(StaffProfile)
class StaffProfileAdmin(admin.ModelAdmin):
    list_display = ('user', 'staff_id', 'department', 'designation', 'created_at')
    list_filter = ('department', 'designation')
    search_fields = ('user__username', 'user__first_name', 'user__last_name', 'staff_id')
    raw_id_fields = ('user',)
