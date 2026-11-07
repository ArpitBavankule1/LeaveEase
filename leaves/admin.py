"""
leaves/admin.py
===============
Django admin configuration for leaves, documents, and approval steps.
"""

from django.contrib import admin
from .models import LeaveApplication, LeaveDocument, ApprovalStep


class LeaveDocumentInline(admin.TabularInline):
    model = LeaveDocument
    extra = 0
    readonly_fields = ('file_name', 'file_size', 'uploaded_at')


class ApprovalStepInline(admin.TabularInline):
    model = ApprovalStep
    extra = 0
    readonly_fields = ('stage', 'reviewer', 'action', 'remarks', 'created_at')


@admin.register(LeaveApplication)
class LeaveApplicationAdmin(admin.ModelAdmin):
    list_display = ('id', 'student', 'leave_type', 'from_date', 'to_date', 'status', 'created_at')
    list_filter = ('status', 'leave_type', 'created_at')
    search_fields = ('student__username', 'student__first_name', 'student__last_name', 'reason')
    inlines = [LeaveDocumentInline, ApprovalStepInline]
    readonly_fields = ('created_at', 'updated_at')


@admin.register(LeaveDocument)
class LeaveDocumentAdmin(admin.ModelAdmin):
    list_display = ('id', 'application', 'file_name', 'file_size', 'uploaded_at')
    search_fields = ('file_name', 'application__student__username')


@admin.register(ApprovalStep)
class ApprovalStepAdmin(admin.ModelAdmin):
    list_display = ('id', 'application', 'stage', 'reviewer', 'action', 'created_at')
    list_filter = ('stage', 'action')
    search_fields = ('application__student__username', 'reviewer__username', 'remarks')
