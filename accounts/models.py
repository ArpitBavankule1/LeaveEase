"""
accounts/models.py
==================
Custom User model and Department model for LeaveEase.

Models:
- Department: Academic departments (e.g. CSE, ECE, MECH).
- User: Custom user model extending AbstractUser with 4 specific roles:
        STUDENT, MENTOR, CLASS_TEACHER, HOD.
"""

from django.contrib.auth.models import AbstractUser
from django.db import models


class Department(models.Model):
    """
    Academic department (e.g., Computer Science, Mechanical).
    Serves as the organizational unit for students, faculty, and HODs.
    """

    name = models.CharField(max_length=100, unique=True)
    code = models.CharField(
        max_length=10,
        unique=True,
        help_text='Department short code (e.g. CSE, ECE, MECH).',
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['name']

    def __str__(self):
        return f"{self.name} ({self.code})"


class User(AbstractUser):
    """
    Custom user model for LeaveEase.

    Extends Django's AbstractUser to add role-based authorization.
    Passwords are encrypted with Django's cryptographic hashing algorithms
    (never stored in plain text).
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
        db_index=True,
        help_text='Defines the role and authorization tier for this user.',
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['username']

    def __str__(self):
        full_name = self.get_full_name()
        display = full_name if full_name else self.username
        return f"{display} ({self.get_role_display()})"

    # ---- Convenience role helper properties ----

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


# Backward compatibility aliases for existing modules
from students.models import StudentProfile  # noqa: E402, F401
from staff.models import StaffProfile  # noqa: E402, F401
