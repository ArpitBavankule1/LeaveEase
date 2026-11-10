"""
core/models.py
==============
Models for LeaveEase public website and institutional communications.

Models:
- ContactMessage: Stores user inquiries and feedback submitted via the public Contact Us portal.
"""

from django.db import models


class ContactMessage(models.Model):
    """
    Stores contact messages submitted through the public Contact Us page.
    """

    class SubjectChoices(models.TextChoices):
        GENERAL = 'GENERAL', 'General Inquiry'
        LEAVE_POLICY = 'LEAVE_POLICY', 'Leave Policy & Rules'
        TECHNICAL = 'TECHNICAL', 'Technical Support / Login Issue'
        STUDENT_PORTAL = 'STUDENT_PORTAL', 'Student Portal Assistance'
        FACULTY_PORTAL = 'FACULTY_PORTAL', 'Faculty / Staff Portal Assistance'
        ATTENDANCE = 'ATTENDANCE', 'Attendance Query'
        OTHER = 'OTHER', 'Other Feedback / Suggestions'

    full_name = models.CharField(
        max_length=150,
        help_text='Full name of the sender.',
    )
    email = models.EmailField(
        help_text='Email address for response correspondence.',
    )
    subject = models.CharField(
        max_length=50,
        choices=SubjectChoices.choices,
        default=SubjectChoices.GENERAL,
        help_text='Categorized inquiry topic.',
    )
    message = models.TextField(
        help_text='Detailed message or inquiry.',
    )
    created_at = models.DateTimeField(
        auto_now_add=True,
        db_index=True,
        help_text='Timestamp when the inquiry was received.',
    )
    is_resolved = models.BooleanField(
        default=False,
        help_text='Administrative flag marking whether this inquiry has been addressed.',
    )
    admin_notes = models.TextField(
        blank=True,
        help_text='Internal notes by administrative staff.',
    )

    class Meta:
        ordering = ['-created_at']
        verbose_name = 'Contact Message'
        verbose_name_plural = 'Contact Messages'

    def __str__(self):
        return f"{self.full_name} ({self.get_subject_display()}) – {self.created_at.strftime('%d %b %Y')}"

