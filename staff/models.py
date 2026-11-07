"""
staff/models.py
===============
Staff profile model for LeaveEase.

Each StaffProfile belongs to one User (role in MENTOR, CLASS_TEACHER, HOD)
and associates faculty members with their department and designation.
"""

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models


class StaffProfile(models.Model):
    """
    Profile for institutional staff and faculty authorities.

    Relationships:
    - user: OneToOneField to User (Role in MENTOR, CLASS_TEACHER, HOD).
    - department: ForeignKey to Department.
    """

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='staff_profile',
    )
    department = models.ForeignKey(
        'accounts.Department',
        on_delete=models.PROTECT,
        related_name='staff_members',
        help_text='Associated academic department.',
    )
    designation = models.CharField(
        max_length=100,
        blank=True,
        help_text='Official designation (e.g. Assistant Professor, Professor & HOD).',
    )
    staff_id = models.CharField(
        max_length=30,
        unique=True,
        null=True,
        blank=True,
        help_text='Unique institutional faculty/employee identification number.',
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['user__first_name', 'user__last_name']

    def __str__(self):
        full_name = self.user.get_full_name() or self.user.username
        return f"{full_name} ({self.user.get_role_display()} - {self.department.code})"

    def clean(self):
        super().clean()
        if self.user and self.user.role not in ['MENTOR', 'CLASS_TEACHER', 'HOD']:
            raise ValidationError({'user': 'Staff profile can only be linked to MENTOR, CLASS_TEACHER, or HOD accounts.'})
