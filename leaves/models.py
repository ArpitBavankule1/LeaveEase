"""
leaves/models.py
================
Data models for Leave Applications, Proof Documents, and Approval Steps.

Models
------
- **LeaveApplication** : Core application with student link, dates, reason,
  and sequential workflow status.
- **LeaveDocument** : Multiple supporting proof documents per application.
- **ApprovalStep** : Audit trail of decisions made at each stage
  (Mentor -> Class Teacher -> HOD).
"""

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.utils import timezone


class LeaveApplication(models.Model):
    """
    Leave Application submitted by a student.

    Status advances strictly sequentially:
    PENDING_MENTOR -> PENDING_CLASS_TEACHER -> PENDING_HOD -> APPROVED
    (or REJECTED at any stage).
    """

    class LeaveType(models.TextChoices):
        FULL_DAY = 'FULL_DAY', 'Full Day'
        HALF_DAY = 'HALF_DAY', 'Half Day'

    class HalfDaySession(models.TextChoices):
        FORENOON = 'FORENOON', 'Forenoon (FN)'
        AFTERNOON = 'AFTERNOON', 'Afternoon (AN)'
        NOT_APPLICABLE = 'NOT_APPLICABLE', 'Not Applicable'

    class Status(models.TextChoices):
        PENDING_MENTOR = 'PENDING_MENTOR', 'Pending Mentor Approval'
        PENDING_CLASS_TEACHER = 'PENDING_CLASS_TEACHER', 'Pending Class Teacher Approval'
        PENDING_HOD = 'PENDING_HOD', 'Pending HOD Approval'
        APPROVED = 'APPROVED', 'Approved'
        REJECTED = 'REJECTED', 'Rejected'

    class Stage(models.TextChoices):
        MENTOR = 'MENTOR', 'Mentor'
        CLASS_TEACHER = 'CLASS_TEACHER', 'Class Teacher'
        HOD = 'HOD', 'HOD'

    student = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='leave_applications',
        limit_choices_to={'role': 'STUDENT'},
    )
    leave_type = models.CharField(
        max_length=20,
        choices=LeaveType.choices,
        default=LeaveType.FULL_DAY,
    )
    half_day_session = models.CharField(
        max_length=20,
        choices=HalfDaySession.choices,
        default=HalfDaySession.NOT_APPLICABLE,
        blank=True,
    )
    from_date = models.DateField()
    to_date = models.DateField()
    reason = models.TextField(help_text='Detailed reason for leave application.')
    status = models.CharField(
        max_length=30,
        choices=Status.choices,
        default=Status.PENDING_MENTOR,
        db_index=True,
    )
    rejection_stage = models.CharField(
        max_length=20,
        choices=Stage.choices,
        blank=True,
        null=True,
        help_text='Stage at which the application was rejected, if applicable.',
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"Leave #{self.id} - {self.student.get_full_name()} ({self.get_status_display()})"

    def clean(self):
        super().clean()
        if self.from_date and self.to_date:
            if self.to_date < self.from_date:
                raise ValidationError({'to_date': 'To Date cannot be earlier than From Date.'})
            if self.leave_type == self.LeaveType.HALF_DAY and self.from_date != self.to_date:
                raise ValidationError({'to_date': 'For a Half Day leave, From Date and To Date must be the same.'})

    @property
    def total_days(self):
        """Calculate number of leave days."""
        if not self.from_date or not self.to_date:
            return 0
        if self.leave_type == self.LeaveType.HALF_DAY:
            return 0.5
        return (self.to_date - self.from_date).days + 1

    @property
    def is_pending(self):
        return self.status in [
            self.Status.PENDING_MENTOR,
            self.Status.PENDING_CLASS_TEACHER,
            self.Status.PENDING_HOD,
        ]

    @property
    def current_assigned_reviewer(self):
        """
        Return the User assigned to review at the current pending stage,
        or None if not pending or unassigned.
        """
        profile = getattr(self.student, 'student_profile', None)
        if not profile:
            return None
        if self.status == self.Status.PENDING_MENTOR:
            return profile.mentor
        elif self.status == self.Status.PENDING_CLASS_TEACHER:
            return profile.class_teacher
        return None


class LeaveDocument(models.Model):
    """
    Supporting proof document attached to a leave application.
    Multiple files allowed per application.
    """

    application = models.ForeignKey(
        LeaveApplication,
        on_delete=models.CASCADE,
        related_name='documents',
    )
    file = models.FileField(upload_to='leave_documents/%Y/%m/')
    file_name = models.CharField(max_length=255, blank=True)
    file_size = models.PositiveIntegerField(default=0, help_text='Size in bytes')
    uploaded_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.file_name or f"Document #{self.id}"


class ApprovalStep(models.Model):
    """
    Audit log record for an approval or rejection action in the workflow.
    Ensures sequential accountability with timestamp and reviewer remarks.
    """

    class Action(models.TextChoices):
        APPROVED = 'APPROVED', 'Approved'
        REJECTED = 'REJECTED', 'Rejected'

    application = models.ForeignKey(
        LeaveApplication,
        on_delete=models.CASCADE,
        related_name='approval_steps',
    )
    stage = models.CharField(
        max_length=20,
        choices=LeaveApplication.Stage.choices,
    )
    reviewer = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name='reviewed_approval_steps',
    )
    action = models.CharField(
        max_length=20,
        choices=Action.choices,
    )
    remarks = models.TextField(help_text='Reviewer feedback or remarks.')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['created_at']

    def __str__(self):
        return f"{self.stage} {self.get_action_display()} by {self.reviewer.get_full_name()} for Application #{self.application.id}"
