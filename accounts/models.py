"""
accounts/models.py
==================
Custom user model and profile models for LeaveEase.

Models
------
- **User** : Extends ``AbstractUser`` with a ``role`` field
  (STUDENT, MENTOR, CLASS_TEACHER, HOD).
- **Department** : Academic department (CSE, ECE, …).
- **StudentProfile** : One-to-one with User. Stores batch, section,
  roll number, WhatsApp number, and FK links to mentor, class teacher,
  and department.
- **StaffProfile** : One-to-one with User for Mentor / Class Teacher / HOD.
  FK to department.
"""

from django.conf import settings
from django.contrib.auth.models import AbstractUser
from django.core.validators import RegexValidator
from django.db import models


# ---------------------------------------------------------------------------
# Custom User
# ---------------------------------------------------------------------------

class User(AbstractUser):
    """
    Custom user model for LeaveEase.

    Extends Django's ``AbstractUser`` to add a mandatory ``role`` field that
    determines the user's permissions and dashboard throughout the system.
    """

    class Role(models.TextChoices):
        STUDENT = 'STUDENT', 'Student'
        MENTOR = 'MENTOR', 'Mentor'
        CLASS_TEACHER = 'CLASS_TEACHER', 'Class Teacher'
        HOD = 'HOD', 'HOD'

    role = models.CharField(
        max_length=20,
        choices=Role.choices,
        default=Role.STUDENT,
        help_text='Determines dashboard and permissions for this user.',
    )

    class Meta:
        ordering = ['username']

    def __str__(self):
        return f'{self.get_full_name() or self.username} ({self.get_role_display()})'

    # ---- Convenience role-check properties ----

    @property
    def is_student(self):
        return self.role == self.Role.STUDENT

    @property
    def is_mentor(self):
        return self.role == self.Role.MENTOR

    @property
    def is_class_teacher(self):
        return self.role == self.Role.CLASS_TEACHER

    @property
    def is_hod(self):
        return self.role == self.Role.HOD


# ---------------------------------------------------------------------------
# Department
# ---------------------------------------------------------------------------

class Department(models.Model):
    """
    Academic department (e.g. Computer Science, Electronics).

    Used to group students and staff, and to scope HOD authority.
    """

    name = models.CharField(max_length=100, unique=True)
    code = models.CharField(
        max_length=10,
        unique=True,
        help_text='Short code, e.g. CSE, ECE.',
    )

    class Meta:
        ordering = ['name']

    def __str__(self):
        return f'{self.name} ({self.code})'


# ---------------------------------------------------------------------------
# Student Profile
# ---------------------------------------------------------------------------

phone_validator = RegexValidator(
    regex=r'^\+?\d{10,15}$',
    message='Enter a valid phone number (10–15 digits, optional leading +).',
)


class StudentProfile(models.Model):
    """
    Extended profile for users with role STUDENT.

    Stores academic information and links the student to their
    mentor, class teacher, and department for the approval workflow.
    """

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='student_profile',
        limit_choices_to={'role': User.Role.STUDENT},
    )
    department = models.ForeignKey(
        Department,
        on_delete=models.PROTECT,
        related_name='students',
    )
    batch = models.CharField(
        max_length=20,
        help_text='e.g. 2023-2027',
    )
    section = models.CharField(
        max_length=10,
        help_text='e.g. A, B, C',
    )
    roll_number = models.CharField(
        max_length=30,
        unique=True,
    )
    whatsapp_number = models.CharField(
        max_length=15,
        validators=[phone_validator],
    )
    mentor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='mentored_students',
        limit_choices_to={'role': User.Role.MENTOR},
        help_text='Assigned mentor (first approval stage).',
    )
    class_teacher = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='class_students',
        limit_choices_to={'role': User.Role.CLASS_TEACHER},
        help_text='Assigned class teacher (second approval stage).',
    )

    class Meta:
        ordering = ['roll_number']

    def __str__(self):
        return f'{self.user.get_full_name()} – {self.roll_number}'


# ---------------------------------------------------------------------------
# Staff Profile
# ---------------------------------------------------------------------------

class StaffProfile(models.Model):
    """
    Extended profile for users with role MENTOR, CLASS_TEACHER, or HOD.

    Links the staff member to a department.
    """

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='staff_profile',
    )
    department = models.ForeignKey(
        Department,
        on_delete=models.PROTECT,
        related_name='staff_members',
    )
    designation = models.CharField(
        max_length=100,
        blank=True,
        help_text='e.g. Assistant Professor, Associate Professor',
    )

    class Meta:
        ordering = ['user__username']

    def __str__(self):
        return f'{self.user.get_full_name()} – {self.department.code}'
