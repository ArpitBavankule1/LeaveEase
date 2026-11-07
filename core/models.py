"""
core/models.py
==============
Models for Academic Calendar and Student Attendance Management.

Models
------
- **AcademicEvent** : College / Department calendar events (holidays, exams, etc.)
- **AttendanceRecord** : Tracking student attendance percentage and low-attendance alerts.
"""

from django.conf import settings
from django.db import models
from django.utils import timezone


class AcademicEvent(models.Model):
    """
    Events on the academic calendar (holidays, exams, semester dates).
    Managed by HOD and visible to all faculty and students.
    """

    class EventType(models.TextChoices):
        HOLIDAY = 'HOLIDAY', 'Holiday'
        EXAM = 'EXAM', 'Examination'
        SEMESTER_START = 'SEMESTER_START', 'Semester Commencement'
        SEMESTER_END = 'SEMESTER_END', 'Semester Conclusion'
        COLLEGE_EVENT = 'COLLEGE_EVENT', 'College / Department Event'
        OTHER = 'OTHER', 'Other'

    department = models.ForeignKey(
        'accounts.Department',
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name='academic_events',
        help_text='Select a department, or leave blank for college-wide events.',
    )
    title = models.CharField(max_length=200)
    event_type = models.CharField(
        max_length=30,
        choices=EventType.choices,
        default=EventType.COLLEGE_EVENT,
    )
    start_date = models.DateField()
    end_date = models.DateField()
    description = models.TextField(blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='created_events',
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['start_date']

    def __str__(self):
        return f"{self.title} ({self.get_event_type_display()}) - {self.start_date}"


class AttendanceRecord(models.Model):
    """
    Cumulative attendance record for a student in their current semester.
    Monitored by HOD, Mentors, and Class Teachers when deciding on leave applications.
    """

    student = models.OneToOneField(
        'accounts.StudentProfile',
        on_delete=models.CASCADE,
        related_name='attendance_record',
    )
    total_classes = models.PositiveIntegerField(default=100)
    attended_classes = models.PositiveIntegerField(default=85)
    last_updated = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['student__roll_number']

    def __str__(self):
        return f"{self.student.roll_number} Attendance: {self.percentage:.1f}%"

    @property
    def percentage(self):
        if not self.total_classes or self.total_classes <= 0:
            return 100.0
        return round((self.attended_classes / self.total_classes) * 100.0, 1)

    @property
    def is_low_attendance(self):
        return self.percentage < 75.0
