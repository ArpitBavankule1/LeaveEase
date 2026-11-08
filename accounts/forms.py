"""
accounts/forms.py
=================
Forms for user registration, login, and profile management.

Forms
-----
- **LoginForm** : Username + password authentication.
- **StudentRegistrationForm** : Creates a User (role=STUDENT) and a
  linked StudentProfile in one step.
- **StaffRegistrationForm** : Creates a User (role=MENTOR/CT/HOD) and a
  linked StaffProfile. Intended for HOD / admin use.
- **StudentProfileForm** : Lets students update their own profile.
"""

from django import forms
from django.contrib.auth import authenticate
from django.contrib.auth.password_validation import validate_password

from accounts.models import Department, User
from students.models import StudentProfile
from staff.models import StaffProfile


# ---------------------------------------------------------------------------
# Login
# ---------------------------------------------------------------------------

class LoginForm(forms.Form):
    """Simple username + password login form."""

    username = forms.CharField(
        max_length=150,
        widget=forms.TextInput(attrs={
            'placeholder': 'Username',
            'autofocus': True,
        }),
    )
    password = forms.CharField(
        widget=forms.PasswordInput(attrs={
            'placeholder': 'Password',
        }),
    )

    def clean(self):
        cleaned = super().clean()
        username = cleaned.get('username')
        password = cleaned.get('password')
        if username and password:
            user = authenticate(username=username, password=password)
            if user is None:
                # Check if user exists and password is correct, but account is deactivated
                existing_user = User.objects.filter(username=username).first()
                if existing_user and existing_user.check_password(password) and not existing_user.is_active:
                    raise forms.ValidationError('This account is inactive.')
                raise forms.ValidationError('Invalid username or password.')
            if not user.is_active:
                raise forms.ValidationError('This account is inactive.')
            cleaned['user'] = user
        return cleaned


# ---------------------------------------------------------------------------
# Student Registration
# ---------------------------------------------------------------------------

class StudentRegistrationForm(forms.ModelForm):
    """
    Registration form for students.

    Creates *both* a User (role=STUDENT) and a StudentProfile.
    """

    # --- User fields ---
    username = forms.CharField(max_length=150, help_text='Choose a unique username.')
    first_name = forms.CharField(max_length=150)
    last_name = forms.CharField(max_length=150)
    email = forms.EmailField()
    password = forms.CharField(widget=forms.PasswordInput, validators=[validate_password])
    confirm_password = forms.CharField(widget=forms.PasswordInput)

    batch = forms.CharField(
        max_length=20,
        initial='2026-2028',
        widget=forms.TextInput(attrs={'placeholder': '2026-2028'}),
        help_text='Academic batch (e.g. 2026-2028)',
    )
    section = forms.ChoiceField(
        choices=[
            ('', '- Select Section -'),
            ('A', 'A'),
            ('B', 'B'),
            ('C', 'C'),
        ],
        required=True,
    )

    class Meta:
        model = StudentProfile
        fields = [
            'department', 'batch', 'section', 'roll_number',
            'whatsapp_number', 'mentor', 'class_teacher',
        ]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Department dropdown formatting
        self.fields['department'].queryset = Department.objects.all().order_by('name')
        self.fields['department'].label_from_instance = lambda d: f"{d.name} ({d.code})"
        self.fields['department'].empty_label = '- Select Department -'

        # Auto-preselect MCA Department by default
        mca_dept = Department.objects.filter(code='MCA').first() or Department.objects.first()
        if mca_dept and not self.initial.get('department'):
            self.fields['department'].initial = mca_dept

        # Restrict mentor/class_teacher dropdowns with clean faculty names
        self.fields['mentor'].queryset = User.objects.filter(
            role__in=[User.Role.MENTOR, User.Role.CLASS_TEACHER], is_active=True
        ).order_by('first_name', 'last_name')
        self.fields['mentor'].label_from_instance = lambda u: u.get_full_name() or u.username
        self.fields['mentor'].empty_label = '- Select Assigned Mentor -'

        self.fields['class_teacher'].queryset = User.objects.filter(
            role=User.Role.CLASS_TEACHER, is_active=True
        ).order_by('first_name', 'last_name')
        self.fields['class_teacher'].label_from_instance = lambda u: u.get_full_name() or u.username
        self.fields['class_teacher'].empty_label = '- Select Assigned Class Teacher -'

    def clean(self):
        cleaned = super().clean()
        pw = cleaned.get('password')
        cpw = cleaned.get('confirm_password')
        if pw and cpw and pw != cpw:
            self.add_error('confirm_password', 'Passwords do not match.')
        return cleaned

    def clean_username(self):
        username = self.cleaned_data['username']
        if User.objects.filter(username=username).exists():
            raise forms.ValidationError('This username is already taken.')
        return username

    def clean_email(self):
        email = self.cleaned_data['email']
        if User.objects.filter(email=email).exists():
            raise forms.ValidationError('An account with this email already exists.')
        return email

    def clean_roll_number(self):
        roll = self.cleaned_data['roll_number']
        if StudentProfile.objects.filter(roll_number=roll).exists():
            raise forms.ValidationError('This roll number is already registered.')
        return roll

    def save(self, commit=True):
        """Create User (role=STUDENT), StudentProfile, and initial AttendanceRecord atomically."""
        from django.db import transaction
        from attendance.models import AttendanceRecord

        cd = self.cleaned_data
        user = User(
            username=cd['username'],
            first_name=cd['first_name'],
            last_name=cd['last_name'],
            email=cd['email'],
            role=User.Role.STUDENT,
            is_staff=False,
            is_superuser=False,
            is_active=True,
        )
        user.set_password(cd['password'])

        if commit:
            with transaction.atomic():
                user.save()
                profile = super().save(commit=False)
                profile.user = user
                profile.save()
                AttendanceRecord.objects.get_or_create(
                    student=profile,
                    defaults={'total_classes': 100, 'attended_classes': 85}
                )
        return user


# ---------------------------------------------------------------------------
# Staff Registration (HOD / admin only)
# ---------------------------------------------------------------------------

class StaffRegistrationForm(forms.ModelForm):
    """
    Registration form for staff (Mentor / Class Teacher / HOD).

    Intended to be used by the HOD or via Django admin.
    """

    username = forms.CharField(max_length=150)
    first_name = forms.CharField(max_length=150)
    last_name = forms.CharField(max_length=150)
    email = forms.EmailField()
    password = forms.CharField(widget=forms.PasswordInput, validators=[validate_password])
    confirm_password = forms.CharField(widget=forms.PasswordInput)
    role = forms.ChoiceField(
        choices=[
            (User.Role.MENTOR, 'Mentor'),
            (User.Role.CLASS_TEACHER, 'Class Teacher'),
            (User.Role.HOD, 'HOD'),
        ],
    )

    class Meta:
        model = StaffProfile
        fields = ['department', 'designation']

    def clean(self):
        cleaned = super().clean()
        pw = cleaned.get('password')
        cpw = cleaned.get('confirm_password')
        if pw and cpw and pw != cpw:
            self.add_error('confirm_password', 'Passwords do not match.')
        return cleaned

    def clean_username(self):
        username = self.cleaned_data['username']
        if User.objects.filter(username=username).exists():
            raise forms.ValidationError('This username is already taken.')
        return username

    def clean_email(self):
        email = self.cleaned_data['email']
        if User.objects.filter(email=email).exists():
            raise forms.ValidationError('An account with this email already exists.')
        return email

    def save(self, commit=True):
        """Create User (role in MENTOR, CLASS_TEACHER, HOD) and StaffProfile atomically."""
        from django.db import transaction

        cd = self.cleaned_data
        user = User(
            username=cd['username'],
            first_name=cd['first_name'],
            last_name=cd['last_name'],
            email=cd['email'],
            role=cd['role'],
            is_staff=True,
            is_superuser=False,
            is_active=True,
        )
        user.set_password(cd['password'])

        if commit:
            with transaction.atomic():
                user.save()
                profile = super().save(commit=False)
                profile.user = user
                profile.save()
        return user


# ---------------------------------------------------------------------------
# Student Profile Edit
# ---------------------------------------------------------------------------

class StudentProfileForm(forms.ModelForm):
    """Allows students to update their own profile details."""

    class Meta:
        model = StudentProfile
        fields = ['whatsapp_number']

