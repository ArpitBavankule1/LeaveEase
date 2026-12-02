"""
students/models.py
==================
Student profile model for LeaveEase.

Each StudentProfile belongs to one User (role=STUDENT) and maintains
academic enrollment data alongside the assigned Mentor and Class Teacher.
"""

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator, RegexValidator
from django.db import models


phone_validator = RegexValidator(
    regex=r'^\+?\d{10,15}$',
    message='Enter a valid phone number (10 to 15 digits, optional leading +).',
)


class StudentProfile(models.Model):
    """
    Academic profile for enrolled students.

    Relationships:
    - user: OneToOneField to User (Role: STUDENT).
    - department: ForeignKey to Department.
    - mentor: ForeignKey to User (Role: MENTOR) - Stage 1 approval authority.
    - class_teacher: ForeignKey to User (Role: CLASS_TEACHER) - Stage 2 approval authority.
    """

    class Gender(models.TextChoices):
        MALE = 'MALE', 'Male'
        FEMALE = 'FEMALE', 'Female'
        OTHER = 'OTHER', 'Other'
        PREFER_NOT_TO_SAY = 'PREFER_NOT_TO_SAY', 'Prefer not to say'

    class ResidenceType(models.TextChoices):
        HOSTEL = 'HOSTEL', 'Hostel'
        HOME = 'HOME', 'Home'
        PG = 'PG', 'PG / Rented'

    class MCAYear(models.TextChoices):
        BATCH_2026_2028 = '2026-2028', '2026-2028'
        BATCH_2025_2027 = '2025-2027', '2025-2027'
        FIRST = 'I', 'I (1st Year)'
        SECOND = 'II', 'II (2nd Year)'

    class CareerAspiration(models.TextChoices):
        PLACEMENT = 'PLACEMENT', 'Placement'
        HIGHER_STUDIES = 'HIGHER_STUDIES', 'Higher Studies'
        ENTREPRENEURSHIP = 'ENTREPRENEURSHIP', 'Entrepreneurship'
        GOVT_JOB = 'GOVT_JOB', 'Government Job'
        UNDECIDED = 'UNDECIDED', 'Undecided'

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='student_profile',
        limit_choices_to={'role': 'STUDENT'},
    )
    department = models.ForeignKey(
        'accounts.Department',
        on_delete=models.PROTECT,
        related_name='students',
        help_text='Enrolled academic department.',
    )
    batch = models.CharField(
        max_length=20,
        help_text='Academic batch (e.g., 2023-2027).',
    )
    academic_year = models.CharField(
        max_length=20,
        default='1st Year',
        blank=True,
        help_text='Current academic year of study (e.g., 1st Year, 2nd Year).',
    )
    section = models.CharField(
        max_length=10,
        help_text='Class section (e.g., A, B, C).',
    )
    roll_number = models.CharField(
        max_length=30,
        unique=True,
        db_index=True,
        help_text='Unique institutional roll number.',
    )
    whatsapp_number = models.CharField(
        max_length=15,
        validators=[phone_validator],
        help_text='Contact WhatsApp number for alerts and notifications.',
    )
    mentor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='mentored_students',
        limit_choices_to={'role__in': ['MENTOR', 'CLASS_TEACHER']},
        help_text='Assigned Mentor for Stage 1 leave approval.',
    )
    class_teacher = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='class_students',
        limit_choices_to={'role': 'CLASS_TEACHER'},
        help_text='Assigned Class Teacher for Stage 2 leave approval.',
    )

    # ---- Extended Student My Profile Fields (MCA Mentor-Mentee Form) ----
    # Section A: Personal Details
    date_of_birth = models.DateField(null=True, blank=True)
    gender = models.CharField(max_length=20, choices=Gender.choices, blank=True)

    # Section B: Contact Details
    alternate_mobile_number = models.CharField(max_length=15, validators=[phone_validator], blank=True)

    # Section C: Personal Background
    blood_group = models.CharField(max_length=10, blank=True)
    category = models.CharField(max_length=30, blank=True)
    permanent_address = models.TextField(blank=True)

    # Section D: Family Details
    parent_guardian_name = models.CharField(max_length=150, blank=True)
    parent_contact_number = models.CharField(max_length=15, validators=[phone_validator], blank=True)
    parent_occupation = models.CharField(max_length=100, blank=True)
    local_guardian = models.CharField(max_length=200, blank=True)

    # Section E: Residence Details
    residence_type = models.CharField(max_length=20, choices=ResidenceType.choices, blank=True)

    # Section F: Previous Education
    tenth_percentage = models.DecimalField(
        max_digits=5, decimal_places=2, null=True, blank=True,
        validators=[MinValueValidator(0), MaxValueValidator(100)],
    )
    tenth_passing_year = models.PositiveSmallIntegerField(null=True, blank=True)
    twelfth_percentage = models.DecimalField(
        max_digits=5, decimal_places=2, null=True, blank=True,
        validators=[MinValueValidator(0), MaxValueValidator(100)],
    )
    twelfth_passing_year = models.PositiveSmallIntegerField(null=True, blank=True)
    previous_degree = models.CharField(max_length=100, blank=True)
    previous_university = models.CharField(max_length=150, blank=True)
    previous_percentage_cgpa = models.CharField(max_length=20, blank=True)
    previous_passing_year = models.PositiveSmallIntegerField(null=True, blank=True)

    # Section G: MCA Academic Information
    semester = models.CharField(max_length=20, blank=True)
    mca_year = models.CharField(max_length=20, choices=MCAYear.choices, blank=True)

    # Section H: Profile Photograph
    profile_photo = models.ImageField(upload_to='profile_photos/students/%Y/%m/', null=True, blank=True)

    # Section I: Skills and Interests
    programming_languages = models.JSONField(default=list, blank=True)
    programming_languages_other = models.CharField(max_length=150, blank=True)
    areas_of_interest = models.JSONField(default=list, blank=True)

    # Section J: Career Goals
    career_aspiration = models.CharField(max_length=30, choices=CareerAspiration.choices, blank=True)
    certifications_courses = models.TextField(blank=True)
    projects_internships = models.TextField(blank=True)
    achievements_awards = models.TextField(blank=True)
    hobbies_cocurricular = models.TextField(blank=True)
    short_term_goals = models.TextField(blank=True)
    long_term_goals = models.TextField(blank=True)

    # Section K: Student Self-Assessment (1 to 5)
    rating_technical_skills = models.PositiveSmallIntegerField(
        null=True, blank=True, validators=[MinValueValidator(1), MaxValueValidator(5)]
    )
    rating_communication_skills = models.PositiveSmallIntegerField(
        null=True, blank=True, validators=[MinValueValidator(1), MaxValueValidator(5)]
    )
    rating_problem_solving = models.PositiveSmallIntegerField(
        null=True, blank=True, validators=[MinValueValidator(1), MaxValueValidator(5)]
    )
    rating_time_management = models.PositiveSmallIntegerField(
        null=True, blank=True, validators=[MinValueValidator(1), MaxValueValidator(5)]
    )
    rating_teamwork_leadership = models.PositiveSmallIntegerField(
        null=True, blank=True, validators=[MinValueValidator(1), MaxValueValidator(5)]
    )
    rating_confidence_motivation = models.PositiveSmallIntegerField(
        null=True, blank=True, validators=[MinValueValidator(1), MaxValueValidator(5)]
    )

    # Section L: Challenges and Support
    areas_of_concern = models.JSONField(default=list, blank=True)
    support_needed = models.JSONField(default=list, blank=True)
    challenges_description = models.TextField(blank=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['roll_number']

    def __str__(self):
        from django.core.exceptions import ObjectDoesNotExist
        try:
            full_name = self.user.get_full_name() or self.user.username
        except ObjectDoesNotExist:
            full_name = self.roll_number
        return f"{self.roll_number} - {full_name}"

    def clean(self):
        super().clean()
        if self.mentor and getattr(self.mentor, 'role', None) not in ['MENTOR', 'CLASS_TEACHER']:
            raise ValidationError({'mentor': 'Assigned mentor must have the MENTOR or CLASS_TEACHER role.'})
        if self.class_teacher and getattr(self.class_teacher, 'role', None) != 'CLASS_TEACHER':
            raise ValidationError({'class_teacher': 'Assigned class teacher must have the CLASS_TEACHER role.'})
