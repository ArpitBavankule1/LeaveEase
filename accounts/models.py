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
    is_password_set = models.BooleanField(
        default=True,
        help_text='Designates whether user has set their permanent password after OTP verification.',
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


class EmailOTP(models.Model):
    """
    Stores cryptographically hashed One-Time Passwords (OTPs) for email verification.

    Security guarantees:
    - Never stores plaintext OTPs (only PBKDF2/SHA-256 salted hashes).
    - Hard expiry limit (default 5 minutes).
    - Maximum failed attempt threshold (default 5).
    - Single-use only (marked as used immediately upon successful verification).
    - Scoped by purpose: REGISTRATION, FIRST_LOGIN, PASSWORD_RESET.
    """

    class Purpose(models.TextChoices):
        REGISTRATION = 'REGISTRATION', 'Account Registration'
        FIRST_LOGIN = 'FIRST_LOGIN', 'First Login'
        PASSWORD_RESET = 'PASSWORD_RESET', 'Password Reset'

    email = models.EmailField(
        db_index=True,
        help_text='Normalized lowercase recipient email address.',
    )
    user = models.ForeignKey(
        'accounts.User',
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name='otp_records',
        help_text='Associated user account (if user already exists or is provisioned).',
    )
    otp_hash = models.CharField(
        max_length=128,
        help_text='Cryptographic salted hash of the 6-digit OTP.',
    )
    purpose = models.CharField(
        max_length=30,
        choices=Purpose.choices,
        default=Purpose.REGISTRATION,
        db_index=True,
        help_text='The intended operation for this OTP.',
    )
    attempts = models.PositiveSmallIntegerField(
        default=0,
        help_text='Number of failed verification attempts recorded.',
    )
    max_attempts = models.PositiveSmallIntegerField(
        default=5,
        help_text='Maximum allowed failed attempts before OTP invalidation.',
    )
    is_used = models.BooleanField(
        default=False,
        db_index=True,
        help_text='Flag indicating whether this OTP has already been consumed.',
    )
    created_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField(
        db_index=True,
        help_text='Timestamp after which this OTP is considered invalid.',
    )
    used_at = models.DateTimeField(
        null=True,
        blank=True,
        help_text='Timestamp when this OTP was successfully verified.',
    )
    ip_address = models.GenericIPAddressField(
        null=True,
        blank=True,
        help_text='Client IP address that requested this OTP.',
    )

    class Meta:
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['email', 'purpose', 'is_used', 'expires_at']),
        ]

    def __str__(self):
        status = 'Used' if self.is_used else ('Expired' if self.is_expired() else 'Active')
        return f"OTP for {self.email} [{self.purpose}] ({status})"

    def is_expired(self):
        """Returns True if the current time exceeds expires_at."""
        from django.utils import timezone
        return timezone.now() > self.expires_at

    def has_exceeded_attempts(self):
        """Returns True if failed verification attempts have reached or exceeded max_attempts."""
        return self.attempts >= self.max_attempts


# Backward compatibility aliases for existing modules
from students.models import StudentProfile  # noqa: E402, F401
from staff.models import StaffProfile  # noqa: E402, F401
