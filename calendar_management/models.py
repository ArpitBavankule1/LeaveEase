"""
calendar_management/models.py
=============================
Academic calendar model for LeaveEase.

Maintained by the Head of Department (HOD) to publish semester dates,
holidays, examinations, and institutional milestones.
"""

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models


class AcademicCalendar(models.Model):
    """
    Academic Calendar event / schedule entry.

    Maintained by the HOD to guide leave eligibility and department planning.
    """

    class EventType(models.TextChoices):
        HOLIDAY = 'HOLIDAY', 'Holiday'
        EXAM = 'EXAM', 'Examination'
        SEMESTER_START = 'SEMESTER_START', 'Semester Commencement'
        SEMESTER_END = 'SEMESTER_END', 'Semester Conclusion'
        COLLEGE_EVENT = 'COLLEGE_EVENT', 'College / Department Event'
        OTHER = 'OTHER', 'Other'

    title = models.CharField(max_length=200, help_text='Event or schedule title.')
    event_type = models.CharField(
        max_length=30,
        choices=EventType.choices,
        default=EventType.COLLEGE_EVENT,
        help_text='Classification of the academic milestone.',
    )
    department = models.ForeignKey(
        'accounts.Department',
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name='calendar_events',
        help_text='Associated department, or leave blank for college-wide events.',
    )
    start_date = models.DateField(help_text='Event starting date.')
    end_date = models.DateField(help_text='Event ending date.')
    description = models.TextField(blank=True, help_text='Optional additional details or syllabus scope.')
    maintained_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name='maintained_calendars',
        limit_choices_to={'role': 'HOD'},
        help_text='HOD authority responsible for maintaining this schedule.',
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['start_date']

    def __str__(self):
        return f"{self.title} ({self.get_event_type_display()}) : {self.start_date} to {self.end_date}"

    def clean(self):
        super().clean()
        if self.start_date and self.end_date and self.end_date < self.start_date:
            raise ValidationError({'end_date': 'End Date cannot be earlier than Start Date.'})
        from django.core.exceptions import ObjectDoesNotExist
        try:
            maintained_by = self.maintained_by
        except (ObjectDoesNotExist, AttributeError):
            maintained_by = None
        if maintained_by and getattr(maintained_by, 'role', None) != 'HOD':
            raise ValidationError({'maintained_by': 'Academic calendar schedules must be maintained by an HOD authority.'})
