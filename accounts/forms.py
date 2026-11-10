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
# Staff Registration (Public Faculty Self-Service & HOD)
# ---------------------------------------------------------------------------

OFFICIAL_FACULTY_ROSTER = [
    {
        'key': 'shivani_dhabadge',
        'display_name': 'Prof. Shivani Dhabadge — Class Teacher (Section A)',
        'first_name': 'Prof. Shivani',
        'last_name': 'Dhabadge',
        'role': User.Role.CLASS_TEACHER,
        'designation': 'Assistant Professor & Class Teacher (Section A)',
        'staff_id': 'MCA-FAC-01',
        'default_username': 'shivani.dhabadge',
        'email': 'shivanidhabadge@asmedu.org',
        'contact': '84218 73082',
    },
    {
        'key': 'sanjana_pawle',
        'display_name': 'Prof. Sanjana Pawle — Class Teacher (Section B)',
        'first_name': 'Prof. Sanjana',
        'last_name': 'Pawle',
        'role': User.Role.CLASS_TEACHER,
        'designation': 'Assistant Professor & Class Teacher (Section B)',
        'staff_id': 'MCA-FAC-02',
        'default_username': 'sanjana.pawle',
        'email': 'sanjanapawale@asmedu.org',
        'contact': '7722031638',
    },
    {
        'key': 'sakshi_kulkarni',
        'display_name': 'Prof. Sakshi Kulkarni — Class Teacher (Section C)',
        'first_name': 'Prof. Sakshi',
        'last_name': 'Kulkarni',
        'role': User.Role.CLASS_TEACHER,
        'designation': 'Assistant Professor & Class Teacher (Section C)',
        'staff_id': 'MCA-FAC-03',
        'default_username': 'sakshi.kulkarni',
        'email': 'sakshilalekulkarni@asmedu.org',
        'contact': '90754 00918',
    },
    {
        'key': 'mrunali_koli',
        'display_name': 'Prof. Mrunali Koli — Mentor',
        'first_name': 'Prof. Mrunali',
        'last_name': 'Koli',
        'role': User.Role.MENTOR,
        'designation': 'Assistant Professor & Mentor',
        'staff_id': 'MCA-FAC-04',
        'default_username': 'mrunali.koli',
        'email': 'mrunalikoli@asmedu.org',
        'contact': '97670 37183',
    },
    {
        'key': 'vijaya_jadhav',
        'display_name': 'Prof. Vijaya Jadhav — Mentor',
        'first_name': 'Prof. Vijaya',
        'last_name': 'Jadhav',
        'role': User.Role.MENTOR,
        'designation': 'Assistant Professor & Mentor',
        'staff_id': 'MCA-FAC-05',
        'default_username': 'vijaya.jadhav',
        'email': 'vijayajadhav@asmedu.org',
        'contact': '70287 32721',
    },
    {
        'key': 'prasad_mahamuni',
        'display_name': 'Prof. Prasad Mahamuni — Mentor',
        'first_name': 'Prof. Prasad',
        'last_name': 'Mahamuni',
        'role': User.Role.MENTOR,
        'designation': 'Assistant Professor & Mentor',
        'staff_id': 'MCA-FAC-06',
        'default_username': 'prasad.mahamuni',
        'email': 'prasad.mahamuni@asmedu.org',
        'contact': '87669 36140',
    },
    {
        'key': 'sudhir_sitamagre',
        'display_name': 'Prof. Sudhir Sitanagre — Mentor',
        'first_name': 'Prof. Sudhir',
        'last_name': 'Sitanagre',
        'role': User.Role.MENTOR,
        'designation': 'Assistant Professor & Mentor',
        'staff_id': 'MCA-FAC-07',
        'default_username': 'sudhir.sitamagre',
        'email': 'sudhirsitanagre@asmedu.org',
        'contact': '73870 11177',
    },
    {
        'key': 'milind_deshkar',
        'display_name': 'Prof. Milind Deshkar — Mentor',
        'first_name': 'Prof. Milind',
        'last_name': 'Deshkar',
        'role': User.Role.MENTOR,
        'designation': 'Assistant Professor & Mentor',
        'staff_id': 'MCA-FAC-08',
        'default_username': 'milind.deshkar',
        'email': 'milinddeshkar@asmedu.org',
        'contact': '95030 54057',
    },
    {
        'key': 'prashant_kori',
        'display_name': 'Prof. Prashant Kori — Mentor',
        'first_name': 'Prof. Prashant',
        'last_name': 'Kori',
        'role': User.Role.MENTOR,
        'designation': 'Assistant Professor & Mentor',
        'staff_id': 'MCA-FAC-09',
        'default_username': 'prashant.kori',
        'email': 'prashantkori@asmedu.org',
        'contact': '99724 01048',
    },
    {
        'key': 'leena_patil',
        'display_name': 'Prof. Leena Patil — Mentor',
        'first_name': 'Prof. Leena',
        'last_name': 'Patil',
        'role': User.Role.MENTOR,
        'designation': 'Assistant Professor & Mentor',
        'staff_id': 'MCA-FAC-10',
        'default_username': 'leena.patil',
        'email': 'leenapatil@asmedu.org',
        'contact': '83088 29227',
    },
    {
        'key': 'ranjeeta_mondol',
        'display_name': 'Prof. Ranjeeta Mondol — Mentor',
        'first_name': 'Prof. Ranjeeta',
        'last_name': 'Mondol',
        'role': User.Role.MENTOR,
        'designation': 'Assistant Professor & Mentor',
        'staff_id': 'MCA-FAC-11',
        'default_username': 'ranjeeta.mondol',
        'email': 'ranjeetamondol@asmedu.org',
        'contact': '82691 11525',
    },
    {
        'key': 'nandini_umap',
        'display_name': 'Prof. Nandini Umap — Mentor',
        'first_name': 'Prof. Nandini',
        'last_name': 'Umap',
        'role': User.Role.MENTOR,
        'designation': 'Assistant Professor & Mentor',
        'staff_id': 'MCA-FAC-12',
        'default_username': 'nandini.umap',
        'email': 'nandiniumap@asmedu.org',
        'contact': '97636 51224',
    },
    {
        'key': 'anjali_yeldi',
        'display_name': 'Prof. Anjali Yeldi — Mentor',
        'first_name': 'Prof. Anjali',
        'last_name': 'Yeldi',
        'role': User.Role.MENTOR,
        'designation': 'Assistant Professor & Mentor',
        'staff_id': 'MCA-FAC-13',
        'default_username': 'anjali.yeldi',
        'email': 'anjaliyeldi@asmedu.org',
        'contact': '83799 88111',
    },
    {
        'key': 'swati_sagar',
        'display_name': 'Prof. Swati Sagar — Mentor',
        'first_name': 'Prof. Swati',
        'last_name': 'Sagar',
        'role': User.Role.MENTOR,
        'designation': 'Assistant Professor & Mentor',
        'staff_id': 'MCA-FAC-14',
        'default_username': 'swati.sagar',
        'email': 'swatisagar@asmedu.org',
        'contact': '98600 64323',
    },
]

ROSTER_MAP = {item['key']: item for item in OFFICIAL_FACULTY_ROSTER}

FACULTY_CHOICES = [
    ('', '- Select Your Name from Official College Roster -'),
] + [
    (item['key'], item['display_name']) for item in OFFICIAL_FACULTY_ROSTER
] + [
    ('other', 'Other Faculty / HOD (Manual Entry)'),
]


class StaffRegistrationForm(forms.Form):
    """
    Faculty / Staff registration form.
    Allows faculty members to select their name directly from the verified college roster,
    or enter their details manually if registering as HOD or outside the roster.
    """

    faculty_member = forms.ChoiceField(
        choices=FACULTY_CHOICES,
        required=True,
        label='Select Your Name from Official College Roster',
        help_text='Select your name from the verified faculty roster, or choose "Other Faculty / HOD".',
    )
    username = forms.CharField(
        max_length=150,
        required=False,
        help_text='Choose your login username (auto-filled on selecting your name).',
        widget=forms.TextInput(attrs={'placeholder': 'Username (e.g. mrunali.koli)'}),
    )
    email = forms.EmailField(
        required=False,
        help_text='Official institutional email address (auto-filled on selecting your name).',
        widget=forms.EmailInput(attrs={'placeholder': 'name@asmedu.org'}),
    )
    password = forms.CharField(
        widget=forms.PasswordInput(attrs={'placeholder': 'Password'}),
        validators=[validate_password],
    )
    confirm_password = forms.CharField(
        widget=forms.PasswordInput(attrs={'placeholder': 'Confirm Password'}),
    )
    first_name = forms.CharField(
        max_length=150,
        required=False,
        widget=forms.TextInput(attrs={'placeholder': 'First Name (optional if in roster)'}),
    )
    last_name = forms.CharField(
        max_length=150,
        required=False,
        widget=forms.TextInput(attrs={'placeholder': 'Last Name (optional if in roster)'}),
    )
    role = forms.ChoiceField(
        choices=[
            (User.Role.MENTOR, 'Mentor'),
            (User.Role.CLASS_TEACHER, 'Class Teacher'),
            (User.Role.HOD, 'HOD'),
        ],
        required=False,
        help_text='Role is automatically derived when selecting from the roster.',
    )
    department = forms.ModelChoiceField(
        queryset=Department.objects.all(),
        required=False,
        empty_label='- Select Department -',
    )
    designation = forms.CharField(
        max_length=150,
        required=False,
        widget=forms.TextInput(attrs={'placeholder': 'e.g. Assistant Professor'}),
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['department'].queryset = Department.objects.all().order_by('name')
        self.fields['department'].label_from_instance = lambda d: f"{d.name} ({d.code})"
        mca_dept = Department.objects.filter(code='MCA').first() or Department.objects.first()
        if mca_dept and not self.initial.get('department'):
            self.fields['department'].initial = mca_dept

    def clean(self):
        cleaned = super().clean()
        pw = cleaned.get('password')
        cpw = cleaned.get('confirm_password')
        if pw and cpw and pw != cpw:
            self.add_error('confirm_password', 'Passwords do not match.')

        faculty_key = cleaned.get('faculty_member')
        if faculty_key and faculty_key in ROSTER_MAP:
            info = ROSTER_MAP[faculty_key]
            if not cleaned.get('email'):
                cleaned['email'] = info['email']
            if not cleaned.get('username'):
                cleaned['username'] = info['default_username']
            cleaned['resolved_first_name'] = cleaned.get('first_name') or info['first_name']
            cleaned['resolved_last_name'] = cleaned.get('last_name') or info['last_name']
            cleaned['resolved_role'] = info['role']
            cleaned['resolved_designation'] = cleaned.get('designation') or info['designation']
            cleaned['resolved_staff_id'] = info['staff_id']
            cleaned['resolved_department'] = cleaned.get('department') or Department.objects.filter(code='MCA').first() or Department.objects.first()
            cleaned['default_username'] = info['default_username']
        elif faculty_key == 'other':
            if not cleaned.get('username'):
                self.add_error('username', 'Username is required when entering staff details manually.')
            if not cleaned.get('email'):
                self.add_error('email', 'Email is required when entering staff details manually.')
            if not cleaned.get('first_name'):
                self.add_error('first_name', 'First name is required when entering staff details manually.')
            if not cleaned.get('last_name'):
                self.add_error('last_name', 'Last name is required when entering staff details manually.')
            if not cleaned.get('role'):
                self.add_error('role', 'Role is required when entering staff details manually.')
            if not cleaned.get('department'):
                self.add_error('department', 'Department is required.')
            cleaned['resolved_first_name'] = cleaned.get('first_name', '')
            cleaned['resolved_last_name'] = cleaned.get('last_name', '')
            cleaned['resolved_role'] = cleaned.get('role', User.Role.MENTOR)
            cleaned['resolved_designation'] = cleaned.get('designation') or 'Faculty Member'
            cleaned['resolved_staff_id'] = None
            cleaned['resolved_department'] = cleaned.get('department')
            cleaned['default_username'] = None

        return cleaned

    def clean_username(self):
        username = self.cleaned_data.get('username')
        faculty_key = self.data.get('faculty_member')
        if not username and faculty_key in ROSTER_MAP:
            username = ROSTER_MAP[faculty_key]['default_username']
            self.cleaned_data['username'] = username

        if not username and faculty_key == 'other':
            raise forms.ValidationError('Username is required.')

        default_user = ROSTER_MAP.get(faculty_key, {}).get('default_username') if faculty_key in ROSTER_MAP else None

        if username:
            existing = User.objects.filter(username__iexact=username).first()
            if existing:
                # Allow updating/claiming if this existing user is the seeded roster placeholder
                if default_user and (existing.username.lower() == default_user.lower() or (existing.first_name == ROSTER_MAP[faculty_key]['first_name'] and existing.last_name == ROSTER_MAP[faculty_key]['last_name'])):
                    return username
                raise forms.ValidationError('This username is already taken.')
        return username

    def clean_email(self):
        email = self.cleaned_data.get('email')
        faculty_key = self.data.get('faculty_member')
        if not email and faculty_key in ROSTER_MAP:
            email = ROSTER_MAP[faculty_key]['email']
            self.cleaned_data['email'] = email

        if not email and faculty_key == 'other':
            raise forms.ValidationError('Official email is required.')

        default_user = ROSTER_MAP.get(faculty_key, {}).get('default_username') if faculty_key in ROSTER_MAP else None
        roster_email = ROSTER_MAP.get(faculty_key, {}).get('email') if faculty_key in ROSTER_MAP else None

        if email:
            existing = User.objects.filter(email__iexact=email).first()
            if existing:
                if default_user and (existing.username.lower() == default_user.lower() or (roster_email and existing.email.lower() == roster_email.lower())):
                    return email
                raise forms.ValidationError('An account with this email already exists.')
        return email

    def save(self):
        """Create or claim User and StaffProfile atomically."""
        from django.db import transaction

        cd = self.cleaned_data
        username = cd['username']
        email = cd['email']
        password = cd['password']
        first_name = cd['resolved_first_name']
        last_name = cd['resolved_last_name']
        role = cd['resolved_role']
        designation = cd['resolved_designation']
        staff_id = cd['resolved_staff_id']
        department = cd['resolved_department']
        default_username = cd.get('default_username')

        with transaction.atomic():
            user = None
            if default_username:
                user = User.objects.filter(username=default_username).first()
            if not user:
                user = User.objects.filter(username=username).first()

            if user:
                user.username = username
                user.first_name = first_name
                user.last_name = last_name
                user.email = email
                user.role = role
                user.is_staff = True
                user.is_active = True
                user.set_password(password)
                user.save()
            else:
                user = User(
                    username=username,
                    first_name=first_name,
                    last_name=last_name,
                    email=email,
                    role=role,
                    is_staff=True,
                    is_superuser=(role == User.Role.HOD),
                    is_active=True,
                )
                user.set_password(password)
                user.save()

            if not department:
                department = Department.objects.filter(code='MCA').first() or Department.objects.first()

            profile, _ = StaffProfile.objects.get_or_create(
                user=user,
                defaults={
                    'department': department,
                    'designation': designation,
                    'staff_id': staff_id,
                }
            )
            profile.department = department
            profile.designation = designation
            if staff_id:
                profile.staff_id = staff_id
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

