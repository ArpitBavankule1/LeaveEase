"""
attendance/models.py
====================
Student attendance tracking models for LeaveEase.

Features:
- AttendanceRecord: Cumulative student metrics storing present days, teaching days,
  and calculating attendance percentage using:
  Attendance Percentage = (Present Days / Teaching Days) * 100
  with low attendance (< 75%) and Red List identification.
- TeachingDay: Official teaching days managed and declared by the HOD.
- DailyAttendance: Day-by-day attendance log per student preventing duplicate entries
  for the same student and date.
"""

import math
from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models


class AttendanceRecord(models.Model):
    """
    Cumulative attendance record for an enrolled student.

    Stores present days and teaching days accurately and computes
    attendance percentage according to the institutional formula:
    Attendance Percentage = (Present Days / Teaching Days) * 100

    Identifies students with attendance below 75% for the Red List.
    """

    student = models.OneToOneField(
        'students.StudentProfile',
        on_delete=models.CASCADE,
        related_name='attendance_record',
        help_text='Student whose attendance is tracked.',
    )
    teaching_days = models.PositiveIntegerField(
        default=100,
        help_text='Total number of scheduled teaching days.',
    )
    present_days = models.PositiveIntegerField(
        default=85,
        help_text='Number of teaching days the student was physically present.',
    )
    # Legacy aliases for compatibility with existing tests
    total_classes = models.PositiveIntegerField(
        default=100,
        help_text='Legacy alias for total teaching days.',
    )
    attended_classes = models.PositiveIntegerField(
        default=85,
        help_text='Legacy alias for present days.',
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['student__roll_number']

    def __str__(self):
        return f"{self.student.roll_number} - {self.percentage:.1f}% ({self.present_days}/{self.teaching_days} days)"

    def __init__(self, *args, **kwargs):
        self._initialized = False
        if 'present_days' in kwargs and 'attended_classes' not in kwargs:
            kwargs['attended_classes'] = kwargs['present_days']
        elif 'attended_classes' in kwargs and 'present_days' not in kwargs:
            kwargs['present_days'] = kwargs['attended_classes']

        if 'teaching_days' in kwargs and 'total_classes' not in kwargs:
            kwargs['total_classes'] = kwargs['teaching_days']
        elif 'total_classes' in kwargs and 'teaching_days' not in kwargs:
            kwargs['teaching_days'] = kwargs['total_classes']

        super().__init__(*args, **kwargs)
        self._initialized = True

    def __setattr__(self, name, value):
        super().__setattr__(name, value)
        if getattr(self, '_initialized', False):
            if name == 'present_days' and value is not None:
                super().__setattr__('attended_classes', value)
            elif name == 'attended_classes' and value is not None:
                super().__setattr__('present_days', value)
            elif name == 'teaching_days' and value is not None:
                super().__setattr__('total_classes', value)
            elif name == 'total_classes' and value is not None:
                super().__setattr__('teaching_days', value)

    def clean(self):
        super().clean()
        present = self.present_days if self.present_days is not None else self.attended_classes
        teaching = self.teaching_days if self.teaching_days is not None else self.total_classes

        if present is not None and teaching is not None and present > teaching:
            raise ValidationError({
                'present_days': 'Present days cannot exceed total teaching days.',
                'attended_classes': 'Attended classes cannot exceed total scheduled classes.',
            })

    @property
    def percentage(self):
        """
        Calculates attendance percentage rounded to one decimal place.
        Formula: Attendance Percentage = (Present Days / Teaching Days) * 100
        """
        teaching = self.teaching_days or self.total_classes
        if not teaching or teaching <= 0:
            return 100.0
        present = self.present_days if self.present_days is not None else self.attended_classes
        return round((present / teaching) * 100.0, 1)

    @property
    def is_low_attendance(self):
        """Returns True if student attendance is below the mandatory 75% college threshold."""
        return self.percentage < 75.0

    @property
    def is_red_list(self):
        """Alias for Red List eligibility (< 75%)."""
        return self.is_low_attendance

    @property
    def deficit_days(self):
        """
        Calculates how many additional present days the student needed
        to reach the 75% threshold based on current teaching days.
        Formula: Required Present = ceil(0.75 * Teaching Days)
        Deficit = max(0, Required Present - Present Days)
        """
        teaching = self.teaching_days or self.total_classes or 0
        present = self.present_days if self.present_days is not None else (self.attended_classes or 0)
        required = math.ceil(0.75 * teaching)
        return max(0, required - present)


class TeachingDay(models.Model):
    """
    Official teaching day declared and managed by the HOD.
    Defines dates that count towards institutional teaching days.
    """

    date = models.DateField(db_index=True, help_text='Teaching date.')
    department = models.ForeignKey(
        'accounts.Department',
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name='teaching_days',
        help_text='Department for which teaching day was conducted, or blank for college-wide.',
    )
    batch = models.CharField(
        max_length=20,
        blank=True,
        default='2026-2028',
        help_text='Applicable academic batch.',
    )
    section = models.CharField(
        max_length=10,
        blank=True,
        help_text='Applicable section (e.g. A, B), or blank for all sections.',
    )
    description = models.CharField(
        max_length=255,
        blank=True,
        help_text='Curriculum topic, notes or lecture schedule.',
    )
    declared_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name='declared_teaching_days',
        limit_choices_to={'role': 'HOD'},
        help_text='HOD who declared/managed this teaching day.',
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-date']
        constraints = [
            models.UniqueConstraint(
                fields=['date', 'department', 'batch', 'section'],
                name='unique_department_batch_section_teaching_day',
            )
        ]

    def __str__(self):
        sec_display = f" - Sec {self.section}" if self.section else ""
        return f"Teaching Day: {self.date} ({self.batch}{sec_display})"


class DailyAttendance(models.Model):
    """
    Daily attendance log for an enrolled student on a specific date.

    Enforces unique constraint to prevent duplicate attendance entries
    for the same student and date.
    """

    class Status(models.TextChoices):
        PRESENT = 'PRESENT', 'Present'
        ABSENT = 'ABSENT', 'Absent'
        ON_LEAVE = 'ON_LEAVE', 'On Approved Leave'
        HALF_DAY = 'HALF_DAY', 'Half Day Present'

    student = models.ForeignKey(
        'students.StudentProfile',
        on_delete=models.CASCADE,
        related_name='daily_attendances',
        help_text='Student whose daily attendance is recorded.',
    )
    date = models.DateField(db_index=True, help_text='Date of attendance.')
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.PRESENT,
        db_index=True,
        help_text='Attendance status for the day.',
    )
    recorded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name='recorded_attendances',
        help_text='Staff/HOD authority who recorded this attendance.',
    )
    remarks = models.CharField(
        max_length=255,
        blank=True,
        help_text='Optional remarks or observation for this attendance entry.',
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-date', 'student__roll_number']
        constraints = [
            models.UniqueConstraint(
                fields=['student', 'date'],
                name='unique_student_date_attendance',
            )
        ]

    def __str__(self):
        return f"{self.student.roll_number} - {self.date} ({self.get_status_display()})"
