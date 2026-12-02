"""
students/forms.py
=================
Forms for the Student My Profile module covering Sections A-L of the
MCA Mentor-Mentee Form with strict server-side validation.
"""

from datetime import date

from django import forms
from django.db import transaction
from django.utils import timezone

from accounts.forms import (
    CONFIGURED_ACADEMIC_YEARS,
    split_full_name,
    validate_indian_mobile,
    validate_person_name,
)
from students.models import StudentProfile
from students.services import validate_and_sanitize_profile_photo


BLOOD_GROUP_CHOICES = [
    ('', '---------'),
    ('A+', 'A+'),
    ('A-', 'A-'),
    ('B+', 'B+'),
    ('B-', 'B-'),
    ('AB+', 'AB+'),
    ('AB-', 'AB-'),
    ('O+', 'O+'),
    ('O-', 'O-'),
]

CATEGORY_CHOICES = [
    ('', '---------'),
    ('Open', 'Open / General'),
    ('OBC', 'OBC'),
    ('SC', 'SC'),
    ('ST', 'ST'),
    ('NT', 'NT / VJNT'),
    ('SBC', 'SBC'),
    ('EWS', 'EWS'),
    ('Other', 'Other'),
]

SEMESTER_CHOICES = [
    ('', '---------'),
    ('Semester I', 'Semester I'),
    ('Semester II', 'Semester II'),
    ('Semester III', 'Semester III'),
    ('Semester IV', 'Semester IV'),
]

MCA_COHORT_YEAR_CHOICES = [
    ('', '---------'),
    ('2026-2028', '2026-2028 Student'),
    ('2025-2027', '2025-2027 Student'),
]

PROGRAMMING_LANGUAGE_CHOICES = [
    ('Java', 'Java'),
    ('Python', 'Python'),
    ('C / C++', 'C / C++'),
    ('JavaScript', 'JavaScript'),
    ('Other', 'Other'),
]

AREA_OF_INTEREST_CHOICES = [
    ('Web Development', 'Web Development'),
    ('AI / ML', 'AI / ML'),
    ('Data Science', 'Data Science'),
    ('Cloud', 'Cloud'),
    ('Cyber Security', 'Cyber Security'),
    ('Mobile Applications', 'Mobile Applications'),
]

AREA_OF_CONCERN_CHOICES = [
    ('Academics', 'Academics'),
    ('Attendance', 'Attendance'),
    ('Finance', 'Finance'),
    ('Health', 'Health'),
    ('Personal', 'Personal'),
    ('Placement', 'Placement'),
]

SUPPORT_NEEDED_CHOICES = [
    ('Remedial', 'Remedial'),
    ('Counselling', 'Counselling'),
    ('Scholarship', 'Scholarship'),
    ('Career Guidance', 'Career Guidance'),
    ('None', 'None'),
]

RATING_CHOICES = [
    ('', 'Select rating (1-5)'),
    ('1', '1 - Needs Significant Improvement'),
    ('2', '2 - Developing'),
    ('3', '3 - Competent'),
    ('4', '4 - Proficient'),
    ('5', '5 - Excellent'),
]


class StudentMyProfileForm(forms.ModelForm):
    """
    Student My Profile edit form covering Sections A-L.
    Note: roll_number, email, department, and staff-owned mentoring fields are excluded
    and cannot be altered by students.
    """

    full_name = forms.CharField(
        label='Full Name',
        max_length=150,
        required=False,
        widget=forms.TextInput(attrs={'placeholder': 'Full Name'}),
    )

    academic_year = forms.ChoiceField(
        label='Academic Year',
        required=False,
        choices=[('', '---------')] + list(CONFIGURED_ACADEMIC_YEARS),
    )
    semester = forms.ChoiceField(
        label='Semester',
        required=False,
        choices=SEMESTER_CHOICES,
    )
    mca_year = forms.ChoiceField(
        label='Year (2026-2028 / 2025-2027)',
        required=False,
        choices=MCA_COHORT_YEAR_CHOICES,
    )
    blood_group = forms.ChoiceField(
        label='Blood Group',
        required=False,
        choices=BLOOD_GROUP_CHOICES,
    )
    category = forms.ChoiceField(
        label='Category',
        required=False,
        choices=CATEGORY_CHOICES,
    )

    programming_languages = forms.MultipleChoiceField(
        label='Programming Languages',
        required=False,
        choices=PROGRAMMING_LANGUAGE_CHOICES,
        widget=forms.CheckboxSelectMultiple,
    )
    areas_of_interest = forms.MultipleChoiceField(
        label='Areas of Interest',
        required=False,
        choices=AREA_OF_INTEREST_CHOICES,
        widget=forms.CheckboxSelectMultiple,
    )
    areas_of_concern = forms.MultipleChoiceField(
        label='Areas of Concern',
        required=False,
        choices=AREA_OF_CONCERN_CHOICES,
        widget=forms.CheckboxSelectMultiple,
    )
    support_needed = forms.MultipleChoiceField(
        label='Support Needed',
        required=False,
        choices=SUPPORT_NEEDED_CHOICES,
        widget=forms.CheckboxSelectMultiple,
    )

    rating_technical_skills = forms.TypedChoiceField(
        label='Technical / Programming Skills',
        required=False,
        choices=RATING_CHOICES,
        coerce=int,
        empty_value=None,
    )
    rating_communication_skills = forms.TypedChoiceField(
        label='Communication Skills',
        required=False,
        choices=RATING_CHOICES,
        coerce=int,
        empty_value=None,
    )
    rating_problem_solving = forms.TypedChoiceField(
        label='Problem Solving and Aptitude',
        required=False,
        choices=RATING_CHOICES,
        coerce=int,
        empty_value=None,
    )
    rating_time_management = forms.TypedChoiceField(
        label='Time Management',
        required=False,
        choices=RATING_CHOICES,
        coerce=int,
        empty_value=None,
    )
    rating_teamwork_leadership = forms.TypedChoiceField(
        label='Teamwork and Leadership',
        required=False,
        choices=RATING_CHOICES,
        coerce=int,
        empty_value=None,
    )
    rating_confidence_motivation = forms.TypedChoiceField(
        label='Confidence and Motivation',
        required=False,
        choices=RATING_CHOICES,
        coerce=int,
        empty_value=None,
    )

    profile_photo = forms.FileField(
        label='Recent Passport-Size Photograph',
        required=False,
        widget=forms.FileInput(attrs={'accept': '.jpg,.jpeg,.png,.webp'}),
    )

    OPTIONAL_PRESERVABLE_FIELDS = (
        'date_of_birth',
        'gender',
        'alternate_mobile_number',
        'blood_group',
        'category',
        'permanent_address',
        'parent_guardian_name',
        'parent_contact_number',
        'parent_occupation',
        'local_guardian',
        'residence_type',
        'tenth_percentage',
        'tenth_passing_year',
        'twelfth_percentage',
        'twelfth_passing_year',
        'previous_degree',
        'previous_university',
        'previous_percentage_cgpa',
        'previous_passing_year',
        'academic_year',
        'semester',
        'mca_year',
        'profile_photo',
        'programming_languages',
        'programming_languages_other',
        'areas_of_interest',
        'career_aspiration',
        'certifications_courses',
        'projects_internships',
        'achievements_awards',
        'hobbies_cocurricular',
        'short_term_goals',
        'long_term_goals',
        'rating_technical_skills',
        'rating_communication_skills',
        'rating_problem_solving',
        'rating_time_management',
        'rating_teamwork_leadership',
        'rating_confidence_motivation',
        'areas_of_concern',
        'support_needed',
        'challenges_description',
    )

    class Meta:
        model = StudentProfile
        fields = [
            'date_of_birth',
            'gender',
            'whatsapp_number',
            'alternate_mobile_number',
            'blood_group',
            'category',
            'permanent_address',
            'parent_guardian_name',
            'parent_contact_number',
            'parent_occupation',
            'local_guardian',
            'residence_type',
            'tenth_percentage',
            'tenth_passing_year',
            'twelfth_percentage',
            'twelfth_passing_year',
            'previous_degree',
            'previous_university',
            'previous_percentage_cgpa',
            'previous_passing_year',
            'academic_year',
            'semester',
            'mca_year',
            'profile_photo',
            'programming_languages',
            'programming_languages_other',
            'areas_of_interest',
            'career_aspiration',
            'certifications_courses',
            'projects_internships',
            'achievements_awards',
            'hobbies_cocurricular',
            'short_term_goals',
            'long_term_goals',
            'rating_technical_skills',
            'rating_communication_skills',
            'rating_problem_solving',
            'rating_time_management',
            'rating_teamwork_leadership',
            'rating_confidence_motivation',
            'areas_of_concern',
            'support_needed',
            'challenges_description',
        ]
        widgets = {
            'date_of_birth': forms.DateInput(attrs={'type': 'date'}),
            'whatsapp_number': forms.TextInput(attrs={
                'placeholder': '10-digit mobile number',
                'maxlength': '10',
                'inputmode': 'numeric',
            }),
            'alternate_mobile_number': forms.TextInput(attrs={
                'placeholder': '10-digit alternate mobile',
                'maxlength': '10',
                'inputmode': 'numeric',
            }),
            'parent_contact_number': forms.TextInput(attrs={
                'placeholder': '10-digit parent mobile',
                'maxlength': '10',
                'inputmode': 'numeric',
            }),
            'permanent_address': forms.Textarea(attrs={'rows': 2, 'placeholder': 'Enter permanent home address'}),
            'certifications_courses': forms.Textarea(attrs={'rows': 2, 'placeholder': 'Certifications, MOOCs, workshops completed'}),
            'projects_internships': forms.Textarea(attrs={'rows': 2, 'placeholder': 'Academic projects, internships'}),
            'achievements_awards': forms.Textarea(attrs={'rows': 2, 'placeholder': 'Awards, hackathons, scholarships'}),
            'hobbies_cocurricular': forms.Textarea(attrs={'rows': 2, 'placeholder': 'Hobbies, clubs, sports, co-curricular activities'}),
            'short_term_goals': forms.Textarea(attrs={'rows': 2, 'placeholder': 'Goals for the next 6-12 months'}),
            'long_term_goals': forms.Textarea(attrs={'rows': 2, 'placeholder': 'Career vision for 3-5 years'}),
            'challenges_description': forms.Textarea(attrs={'rows': 3, 'placeholder': 'Describe any challenges, concerns, or support needed'}),
            'tenth_percentage': forms.NumberInput(attrs={'step': '0.01', 'min': '0', 'max': '100', 'placeholder': 'e.g. 84.50'}),
            'twelfth_percentage': forms.NumberInput(attrs={'step': '0.01', 'min': '0', 'max': '100', 'placeholder': 'e.g. 79.20'}),
            'tenth_passing_year': forms.NumberInput(attrs={'min': '1990', 'max': '2035', 'placeholder': 'e.g. 2020'}),
            'twelfth_passing_year': forms.NumberInput(attrs={'min': '1990', 'max': '2035', 'placeholder': 'e.g. 2022'}),
            'previous_passing_year': forms.NumberInput(attrs={'min': '1990', 'max': '2035', 'placeholder': 'e.g. 2025'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._existing_snapshot = {}
        if self.instance and self.instance.pk:
            user = self.instance.user
            self.fields['full_name'].initial = (user.get_full_name() or user.username).strip()
            for fname in self.OPTIONAL_PRESERVABLE_FIELDS:
                self._existing_snapshot[fname] = getattr(self.instance, fname)
            if (not self.instance.mca_year or self.instance.mca_year in ('I', 'II')) and self.instance.batch in ('2026-2028', '2025-2027'):
                self.fields['mca_year'].initial = self.instance.batch

        self.fields['whatsapp_number'].label = 'Mobile Number'
        self.fields['whatsapp_number'].required = True

    def clean_full_name(self):
        if self.is_bound and 'full_name' not in self.data and self.instance and self.instance.pk:
            return (self.instance.user.get_full_name() or self.instance.user.username).strip()
        val = (self.cleaned_data.get('full_name') or '').strip()
        if not val:
            raise forms.ValidationError('Full Name is required.')
        return validate_person_name(val)

    def clean_whatsapp_number(self):
        raw = (self.cleaned_data.get('whatsapp_number') or '').strip()
        normalized = validate_indian_mobile(raw)
        compact = raw.replace(' ', '').replace('-', '')
        if compact.startswith('+91') and len(compact) == 13:
            return compact
        return normalized

    def clean_alternate_mobile_number(self):
        val = (self.cleaned_data.get('alternate_mobile_number') or '').strip()
        if not val:
            return ''
        return validate_indian_mobile(val)

    def clean_parent_guardian_name(self):
        val = (self.cleaned_data.get('parent_guardian_name') or '').strip()
        if not val:
            return ''
        return validate_person_name(val)

    def clean_parent_contact_number(self):
        val = (self.cleaned_data.get('parent_contact_number') or '').strip()
        if not val:
            return ''
        return validate_indian_mobile(val)

    def clean_date_of_birth(self):
        dob = self.cleaned_data.get('date_of_birth')
        if not dob:
            return None
        today = timezone.now().date()
        if dob >= today:
            raise forms.ValidationError('Date of birth must be in the past.')
        if dob < date(1960, 1, 1):
            raise forms.ValidationError('Please enter a valid date of birth.')
        return dob

    def _validate_passing_year(self, field_name):
        yr = self.cleaned_data.get(field_name)
        if yr is None:
            return None
        max_yr = timezone.now().year + 1
        if yr < 1990 or yr > max_yr:
            raise forms.ValidationError(f'Passing year must be between 1990 and {max_yr}.')
        return yr

    def clean_tenth_passing_year(self):
        return self._validate_passing_year('tenth_passing_year')

    def clean_twelfth_passing_year(self):
        return self._validate_passing_year('twelfth_passing_year')

    def clean_previous_passing_year(self):
        return self._validate_passing_year('previous_passing_year')

    def clean_profile_photo(self):
        photo = self.cleaned_data.get('profile_photo')
        # When no new upload is provided in POST, preserve existing image field
        if not photo or photo == self._existing_snapshot.get('profile_photo'):
            return self._existing_snapshot.get('profile_photo')
        return validate_and_sanitize_profile_photo(photo, prefix='student')

    def clean(self):
        cleaned = super().clean()
        # Preserve previously stored optional values whenever an optional field is left empty
        if self.instance and self.instance.pk:
            for fname in self.OPTIONAL_PRESERVABLE_FIELDS:
                if fname == 'profile_photo':
                    continue
                if fname in self.errors:
                    continue
                val = cleaned.get(fname)
                prev = self._existing_snapshot.get(fname)
                is_empty_new = val is None or (isinstance(val, (str, list)) and len(val) == 0)
                has_prev = prev is not None and not (isinstance(prev, (str, list)) and len(prev) == 0)
                if is_empty_new and has_prev:
                    cleaned[fname] = prev
        return cleaned

    @transaction.atomic
    def save(self, commit=True):
        profile = super().save(commit=False)
        full_name = self.cleaned_data.get('full_name')
        if full_name and profile.user_id:
            first_name, last_name = split_full_name(full_name)
            profile.user.first_name = first_name
            profile.user.last_name = last_name
            if commit:
                profile.user.save(update_fields=['first_name', 'last_name'])

        # Double-check preservation on the saved model instance
        for fname in self.OPTIONAL_PRESERVABLE_FIELDS:
            val = getattr(profile, fname)
            prev = self._existing_snapshot.get(fname)
            if fname == 'profile_photo':
                if not val and prev:
                    setattr(profile, fname, prev)
            else:
                is_empty_new = val is None or (isinstance(val, (str, list)) and len(val) == 0)
                has_prev = prev is not None and not (isinstance(prev, (str, list)) and len(prev) == 0)
                if is_empty_new and has_prev:
                    setattr(profile, fname, prev)

        if profile.mca_year in ('2026-2028', '2025-2027'):
            profile.batch = profile.mca_year

        if commit:
            profile.save()
        return profile
