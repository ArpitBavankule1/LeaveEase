"""
staff/models.py
===============
Staff profile model for LeaveEase.

Each StaffProfile belongs to one User (role in MENTOR, CLASS_TEACHER, HOD)
and associates faculty members with their department and designation.
"""

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models


class StaffProfile(models.Model):
    """
    Profile for institutional staff and faculty authorities.

    Relationships:
    - user: OneToOneField to User (Role in MENTOR, CLASS_TEACHER, HOD).
    - department: ForeignKey to Department.
    """

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='staff_profile',
    )
    department = models.ForeignKey(
        'accounts.Department',
        on_delete=models.PROTECT,
        related_name='staff_members',
        help_text='Associated academic department.',
    )
    designation = models.CharField(
        max_length=100,
        blank=True,
        help_text='Official designation (e.g. Assistant Professor, Professor & HOD).',
    )
    staff_id = models.CharField(
        max_length=30,
        unique=True,
        null=True,
        blank=True,
        help_text='Unique institutional faculty/employee identification number.',
    )
    mobile_number = models.CharField(
        max_length=15,
        blank=True,
        help_text='Official contact mobile number.',
    )
    assigned_division = models.CharField(
        max_length=20,
        blank=True,
        help_text='Assigned class/division for Class Teacher.',
    )
    assigned_batch = models.CharField(
        max_length=20,
        blank=True,
        help_text='Assigned batch for Mentor.',
    )
    profile_photo = models.ImageField(
        upload_to='profile_photos/staff/%Y/%m/',
        null=True,
        blank=True,
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['user__first_name', 'user__last_name']

    def __str__(self):
        from django.core.exceptions import ObjectDoesNotExist
        try:
            full_name = self.user.get_full_name() or self.user.username
            role_display = self.user.get_role_display()
        except ObjectDoesNotExist:
            full_name = self.staff_id or 'Staff Member'
            role_display = 'Staff'
        dept_code = self.department.code if getattr(self, 'department_id', None) else 'N/A'
        return f"{full_name} ({role_display} - {dept_code})"

    def clean(self):
        super().clean()
        from django.core.exceptions import ObjectDoesNotExist
        try:
            user = self.user
        except ObjectDoesNotExist:
            user = None

        if user and user.role not in ['MENTOR', 'CLASS_TEACHER', 'HOD']:
            raise ValidationError({'user': 'Staff profile can only be linked to MENTOR, CLASS_TEACHER, or HOD accounts.'})


class MentoringRecord(models.Model):
    """
    Staff-owned official mentoring summary, observations, and declaration signatures
    for a student (Sections B, H, and I of the MCA Mentor-Mentee Form).
    Students may only view permitted fields in read-only mode; confidential_notes is staff-only.
    """

    class ProgressChoice(models.TextChoices):
        EXCELLENT = 'EXCELLENT', 'Excellent'
        GOOD = 'GOOD', 'Good'
        SATISFACTORY = 'SATISFACTORY', 'Satisfactory'
        NEEDS_IMPROVEMENT = 'NEEDS_IMPROVEMENT', 'Needs Improvement'

    class BehaviourChoice(models.TextChoices):
        EXCELLENT = 'EXCELLENT', 'Excellent'
        GOOD = 'GOOD', 'Good'
        SATISFACTORY = 'SATISFACTORY', 'Satisfactory'
        NEEDS_ATTENTION = 'NEEDS_ATTENTION', 'Needs Attention'

    class ReferredToChoice(models.TextChoices):
        COUNSELLOR = 'COUNSELLOR', 'Counsellor'
        HOD = 'HOD', 'Head of Dept.'
        PLACEMENT_CELL = 'PLACEMENT_CELL', 'Placement Cell'
        NOT_REQUIRED = 'NOT_REQUIRED', 'Not required'

    student = models.OneToOneField(
        'students.StudentProfile',
        on_delete=models.CASCADE,
        related_name='mentoring_record',
    )
    allotment_date = models.DateField(null=True, blank=True)
    overall_progress = models.CharField(max_length=30, choices=ProgressChoice.choices, blank=True)
    behaviour_discipline = models.CharField(max_length=30, choices=BehaviourChoice.choices, blank=True)
    referred_to = models.CharField(max_length=30, choices=ReferredToChoice.choices, blank=True)
    mentor_remarks = models.TextField(blank=True)
    confidential_notes = models.TextField(
        blank=True,
        help_text='Confidential mentor/HOD observations; strictly hidden from students.',
    )
    student_declaration = models.BooleanField(default=False)
    student_signature_name = models.CharField(max_length=150, blank=True)
    student_signed_at = models.DateField(null=True, blank=True)
    mentor_signature_name = models.CharField(max_length=150, blank=True)
    mentor_signed_at = models.DateField(null=True, blank=True)
    hod_signature_name = models.CharField(max_length=150, blank=True)
    hod_signed_at = models.DateField(null=True, blank=True)
    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='updated_mentoring_records',
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Mentoring Record - {self.student.roll_number}"


class AcademicPerformanceRecord(models.Model):
    """
    Staff-owned semester-wise MCA Academic Performance Record (Section C).
    Only authorized staff (Mentor, Class Teacher, HOD, Admin) can create or update.
    """

    student = models.ForeignKey(
        'students.StudentProfile',
        on_delete=models.CASCADE,
        related_name='academic_performances',
    )
    semester = models.CharField(max_length=20)
    sgpa = models.DecimalField(max_digits=4, decimal_places=2, null=True, blank=True)
    cgpa = models.DecimalField(max_digits=4, decimal_places=2, null=True, blank=True)
    backlogs_atkt = models.PositiveSmallIntegerField(default=0)
    attendance_percentage = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    remarks = models.TextField(blank=True)
    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='updated_academic_records',
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['semester']
        constraints = [
            models.UniqueConstraint(
                fields=['student', 'semester'],
                name='unique_student_semester_performance',
            ),
        ]

    def __str__(self):
        return f"{self.student.roll_number} - Sem {self.semester}"


class MentoringMeetingLog(models.Model):
    """
    Staff-owned Mentoring Meeting Log (Section G).
    """

    class Mode(models.TextChoices):
        IN_PERSON = 'IN_PERSON', 'In person (P)'
        ONLINE = 'ONLINE', 'Online (O)'
        TELEPHONE = 'TELEPHONE', 'Telephone (T)'

    student = models.ForeignKey(
        'students.StudentProfile',
        on_delete=models.CASCADE,
        related_name='meeting_logs',
    )
    mentor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name='conducted_mentoring_meetings',
    )
    meeting_date = models.DateField()
    meeting_mode = models.CharField(max_length=20, choices=Mode.choices, default=Mode.IN_PERSON)
    topics_discussed = models.TextField()
    action_plan = models.TextField(blank=True)
    mentee_signature = models.CharField(max_length=150, blank=True)
    mentor_signature = models.CharField(max_length=150, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-meeting_date', '-created_at']

    def __str__(self):
        return f"Meeting {self.meeting_date} - {self.student.roll_number}"
