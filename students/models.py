"""
students/models.py
==================
Student profile model for LeaveEase.

Each StudentProfile belongs to one User (role=STUDENT) and maintains
academic enrollment data alongside the assigned Mentor and Class Teacher.
"""

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import RegexValidator
from django.db import models


phone_validator = RegexValidator(
    regex=r'^\+?\d{10,15}$',
    message='Enter a valid phone number (10 to 15 digits, optional leading +).',
)


class StudentProfile(models.Model):
    """
    Academic profile for enrolled students.

    Relationships:
    - user: OneToOneField to User (Role: STUDENT).
    - department: ForeignKey to Department.
    - mentor: ForeignKey to User (Role: MENTOR) - Stage 1 approval authority.
    - class_teacher: ForeignKey to User (Role: CLASS_TEACHER) - Stage 2 approval authority.
    """

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='student_profile',
        limit_choices_to={'role': 'STUDENT'},
    )
    department = models.ForeignKey(
        'accounts.Department',
        on_delete=models.PROTECT,
        related_name='students',
        help_text='Enrolled academic department.',
    )
    batch = models.CharField(
        max_length=20,
        help_text='Academic batch (e.g., 2023-2027).',
    )
    academic_year = models.CharField(
        max_length=20,
        default='1st Year',
        blank=True,
        help_text='Current academic year of study (e.g., 1st Year, 2nd Year, 3rd Year).',
    )
    section = models.CharField(
        max_length=10,
        help_text='Class section (e.g., A, B, C).',
    )
    roll_number = models.CharField(
        max_length=30,
        unique=True,
        db_index=True,
        help_text='Unique institutional roll number.',
    )
    whatsapp_number = models.CharField(
        max_length=15,
        validators=[phone_validator],
        help_text='Contact WhatsApp number for alerts and notifications.',
    )
    mentor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='mentored_students',
        limit_choices_to={'role__in': ['MENTOR', 'CLASS_TEACHER']},
        help_text='Assigned Mentor for Stage 1 leave approval.',
    )
    class_teacher = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='class_students',
        limit_choices_to={'role': 'CLASS_TEACHER'},
        help_text='Assigned Class Teacher for Stage 2 leave approval.',
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['roll_number']

    def __str__(self):
        from django.core.exceptions import ObjectDoesNotExist
        try:
            full_name = self.user.get_full_name() or self.user.username
        except ObjectDoesNotExist:
            full_name = self.roll_number
        return f"{self.roll_number} - {full_name}"

    def clean(self):
        super().clean()
        if self.mentor and getattr(self.mentor, 'role', None) not in ['MENTOR', 'CLASS_TEACHER']:
            raise ValidationError({'mentor': 'Assigned mentor must have the MENTOR or CLASS_TEACHER role.'})
        if self.class_teacher and getattr(self.class_teacher, 'role', None) != 'CLASS_TEACHER':
            raise ValidationError({'class_teacher': 'Assigned class teacher must have the CLASS_TEACHER role.'})
