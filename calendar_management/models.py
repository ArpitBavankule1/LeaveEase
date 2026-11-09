"""
calendar_management/models.py
=============================
Academic calendar model for LeaveEase.

Maintained by the Head of Department (HOD) to publish semester dates,
holidays, examinations, teaching days, and institutional milestones.
"""

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models


class AcademicCalendar(models.Model):
    """
    Academic Calendar entry representing milestone dates, daily calendar tracking,
    teaching days, and holiday declarations.

    Maintained by the HOD to guide leave eligibility, teaching day tracking,
    and institutional planning.
    """

    class DayType(models.TextChoices):
        TEACHING_DAY = 'TEACHING_DAY', 'Teaching Day'
        HOLIDAY = 'HOLIDAY', 'Holiday'
        EXAM = 'EXAM', 'Examination'
        COLLEGE_EVENT = 'COLLEGE_EVENT', 'College / Department Event'
        SEMESTER_START = 'SEMESTER_START', 'Semester Commencement'
        SEMESTER_END = 'SEMESTER_END', 'Semester Conclusion'
        VACATION = 'VACATION', 'Vacation / Recess'
        NON_TEACHING = 'NON_TEACHING', 'Non-Teaching Day'
        OTHER = 'OTHER', 'Other'

    # Alias EventType for backward compatibility with existing tests
    EventType = DayType

    title = models.CharField(max_length=200, blank=True, help_text='Event or schedule title.')
    calendar_date = models.DateField(
        null=True,
        blank=True,
        db_index=True,
        help_text='Calendar date for specific day tracking.',
    )
    day_type = models.CharField(
        max_length=30,
        choices=DayType.choices,
        default=DayType.TEACHING_DAY,
        db_index=True,
        help_text='Classification of the day (Teaching Day, Holiday, Exam, etc.).',
    )
    event_type = models.CharField(
        max_length=30,
        choices=DayType.choices,
        default=DayType.COLLEGE_EVENT,
        help_text='Classification of the academic milestone (legacy alias).',
    )
    department = models.ForeignKey(
        'accounts.Department',
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name='calendar_events',
        help_text='Associated department, or leave blank for college-wide events.',
    )
    start_date = models.DateField(null=True, blank=True, help_text='Event or milestone starting date.')
    end_date = models.DateField(null=True, blank=True, help_text='Event or milestone ending date.')
    description = models.TextField(blank=True, help_text='Details, description, syllabus scope or notes.')

    # Dedicated holiday and teaching day tracking
    is_holiday = models.BooleanField(
        default=False,
        db_index=True,
        help_text='Flag indicating whether the date is an official holiday.',
    )
    holiday_info = models.CharField(
        max_length=200,
        blank=True,
        help_text='Holiday name or holiday details.',
    )
    is_teaching_day = models.BooleanField(
        default=True,
        db_index=True,
        help_text='Flag indicating whether the date counts as an active teaching day.',
    )
    teaching_day_info = models.CharField(
        max_length=200,
        blank=True,
        help_text='Teaching day schedule or instructions.',
    )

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
        ordering = ['start_date', 'calendar_date']

    def __str__(self):
        display_date = self.calendar_date or self.start_date
        return f"{self.title or self.get_day_type_display()} ({self.get_day_type_display()}) : {display_date}"

    def clean(self):
        super().clean()
        # Synchronize calendar_date, start_date, and end_date
        if self.calendar_date:
            if not self.start_date:
                self.start_date = self.calendar_date
            if not self.end_date:
                self.end_date = self.calendar_date
        elif self.start_date:
            self.calendar_date = self.start_date
            if not self.end_date:
                self.end_date = self.start_date

        if self.start_date and self.end_date and self.end_date < self.start_date:
            raise ValidationError({'end_date': 'End Date cannot be earlier than Start Date.'})

        # Synchronize day_type and event_type
        if self.day_type and self.day_type != self.DayType.TEACHING_DAY:
            self.event_type = self.day_type
        elif self.event_type and self.event_type != self.DayType.COLLEGE_EVENT:
            self.day_type = self.event_type

        # Configure holiday / teaching day flags based on day_type
        if self.day_type == self.DayType.HOLIDAY:
            self.is_holiday = True
            self.is_teaching_day = False
            if not self.holiday_info:
                self.holiday_info = self.title or self.description or 'Official Holiday'
        elif self.day_type == self.DayType.TEACHING_DAY:
            self.is_teaching_day = True
            self.is_holiday = False
            if not self.teaching_day_info:
                self.teaching_day_info = self.description or 'Scheduled Instructional Day'
        elif self.day_type in [self.DayType.EXAM, self.DayType.VACATION, self.DayType.NON_TEACHING]:
            self.is_teaching_day = False

        if not self.title:
            self.title = self.holiday_info or self.teaching_day_info or self.description or self.get_day_type_display()

        from django.core.exceptions import ObjectDoesNotExist
        try:
            maintained_by = self.maintained_by
        except (ObjectDoesNotExist, AttributeError):
            maintained_by = None
        if maintained_by and getattr(maintained_by, 'role', None) != 'HOD':
            raise ValidationError({'maintained_by': 'Academic calendar schedules must be maintained by an HOD authority.'})

    def save(self, *args, **kwargs):
        self.clean()
        super().save(*args, **kwargs)
