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
    mobile_number = models.CharField(
        max_length=15,
        blank=True,
        help_text='Official contact mobile number.',
    )
    assigned_division = models.CharField(
        max_length=20,
        blank=True,
        help_text='Assigned class/division for Class Teacher.',
    )
    assigned_batch = models.CharField(
        max_length=20,
        blank=True,
        help_text='Assigned batch for Mentor.',
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['user__first_name', 'user__last_name']

    def __str__(self):
        from django.core.exceptions import ObjectDoesNotExist
        try:
            full_name = self.user.get_full_name() or self.user.username
            role_display = self.user.get_role_display()
        except ObjectDoesNotExist:
            full_name = self.staff_id or 'Staff Member'
            role_display = 'Staff'
        dept_code = self.department.code if getattr(self, 'department_id', None) else 'N/A'
        return f"{full_name} ({role_display} - {dept_code})"

    def clean(self):
        super().clean()
        from django.core.exceptions import ObjectDoesNotExist
        try:
            user = self.user
        except ObjectDoesNotExist:
            user = None

        if user and user.role not in ['MENTOR', 'CLASS_TEACHER', 'HOD']:
            raise ValidationError({'user': 'Staff profile can only be linked to MENTOR, CLASS_TEACHER, or HOD accounts.'})
