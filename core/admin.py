"""
core/admin.py
=============
Admin interface configuration for LeaveEase public and core management.
"""

from django.contrib import admin
from .models import ContactMessage


@admin.register(ContactMessage)
class ContactMessageAdmin(admin.ModelAdmin):
    """
    Administrative management interface for received contact messages.
    """

    list_display = ('full_name', 'email', 'subject', 'created_at', 'is_resolved')
    list_filter = ('is_resolved', 'subject', 'created_at')
    search_fields = ('full_name', 'email', 'message', 'admin_notes')
    readonly_fields = ('created_at',)
    list_editable = ('is_resolved',)
    ordering = ('-created_at',)
    date_hierarchy = 'created_at'

    actions = ['mark_as_resolved', 'mark_as_unresolved']

    @admin.action(description='Mark selected inquiries as Resolved')
    def mark_as_resolved(self, request, queryset):
        queryset.update(is_resolved=True)

    @admin.action(description='Mark selected inquiries as Unresolved')
    def mark_as_unresolved(self, request, queryset):
        queryset.update(is_resolved=False)

