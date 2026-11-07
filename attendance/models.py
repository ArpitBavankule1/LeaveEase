"""
attendance/models.py
====================
Student attendance tracking model for LeaveEase.

Each AttendanceRecord belongs to a student (StudentProfile) and maintains
cumulative attendance metrics with low-attendance warnings (< 75%).
"""

from django.core.exceptions import ValidationError
from django.db import models


class AttendanceRecord(models.Model):
    """
    Cumulative attendance record for an enrolled student.

    Relationships:
    - student: OneToOneField to StudentProfile.
    """

    student = models.OneToOneField(
        'students.StudentProfile',
        on_delete=models.CASCADE,
        related_name='attendance_record',
        help_text='Student whose attendance is tracked.',
    )
    total_classes = models.PositiveIntegerField(
        default=100,
        help_text='Total number of scheduled classes.',
    )
    attended_classes = models.PositiveIntegerField(
        default=85,
        help_text='Number of classes actually attended by the student.',
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['student__roll_number']

    def __str__(self):
        return f"{self.student.roll_number} - {self.percentage:.1f}% ({self.attended_classes}/{self.total_classes})"

    def clean(self):
        super().clean()
        if self.attended_classes > self.total_classes:
            raise ValidationError({'attended_classes': 'Attended classes cannot exceed total scheduled classes.'})

    @property
    def percentage(self):
        """Calculates attendance percentage rounded to one decimal place."""
        if not self.total_classes or self.total_classes <= 0:
            return 100.0
        return round((self.attended_classes / self.total_classes) * 100.0, 1)

    @property
    def is_low_attendance(self):
        """Returns True if student attendance is below the mandatory 75% college threshold."""
        return self.percentage < 75.0
