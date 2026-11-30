"""
accounts/views.py
=================
Authentication and dashboard views for LeaveEase.

Views
-----
- **login_view** / **logout_view** : Session-based authentication with cryptographic password checks.
- **register_student** : Public self-registration (strictly creates role=STUDENT accounts).
- **register_staff** : Staff registration (strictly restricted to HOD).
- **dashboard** : Role-based dispatcher redirecting to dedicated dashboard views.
- **student_dashboard** : Dedicated student dashboard (role=STUDENT).
- **mentor_dashboard** : Dedicated mentor dashboard (role=MENTOR, CLASS_TEACHER).
- **class_teacher_dashboard** : Dedicated class teacher dashboard (role=CLASS_TEACHER).
- **hod_dashboard** : Dedicated HOD dashboard (role=HOD).
- **profile_view** : View / edit own profile.
"""

from django.contrib import messages
from django.contrib.auth import login, logout, update_session_auth_hash
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils.http import url_has_allowed_host_and_scheme

from .decorators import role_required
from .forms import (
    LoginForm,
    RegistrationRequestForm,
    UpdatePasswordForm,
    ForgotPasswordForm,
    ResetPasswordForm,
    StudentProfileForm,
    StudentRegistrationForm,
    StaffRegistrationForm,
    OFFICIAL_FACULTY_ROSTER,
)
from .models import EmailOTP, User
from .services.otp_service import create_and_send_otp
from .services.roster_service import normalize_email


def get_client_ip(request):
    """Extracts client IP address safely considering proxy headers."""
    x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
    if x_forwarded_for:
        return x_forwarded_for.split(',')[0].strip()
    return request.META.get('REMOTE_ADDR')


# ---------------------------------------------------------------------------
# Authentication: Login (Unified Standard Password & First-Time Brevo OTP)
# ---------------------------------------------------------------------------

def login_view(request):
    """
    Unified Login View:
    - First login: user enters institutional email and the 6-digit OTP received via Brevo.
      Validates OTP, creates restricted session, and redirects to Set Permanent Password.
    - Subsequent logins: user enters institutional email and permanent password.
      Authenticates directly and redirects to role dashboard without asking for OTP.
    """
    if request.user.is_authenticated:
        if request.session.get('requires_password_update') or not getattr(request.user, 'is_password_set', True):
            return redirect('accounts:set_password')
        return redirect('accounts:dashboard')

    email_param = request.GET.get('email', '').strip()
    registered = request.GET.get('registered')
    initial_data = {'username': email_param} if email_param else None

    form = LoginForm(request.POST or None, initial=initial_data)
    if request.method == 'POST' and form.is_valid():
        user = form.cleaned_data['user']
        requires_password_setup = form.cleaned_data.get('requires_password_setup', False)

        login(request, user)

        if requires_password_setup or not user.is_password_set:
            request.session['requires_password_update'] = True
            messages.info(
                request,
                "First-time authentication verified! Please establish your permanent account password."
            )
            return redirect('accounts:set_password')

        messages.success(request, f"Welcome back, {user.get_full_name() or user.username}!")
        next_url = request.GET.get('next')
        if next_url and url_has_allowed_host_and_scheme(next_url, allowed_hosts={request.get_host()}):
            return redirect(next_url)
        return redirect('accounts:dashboard')

    return render(request, 'accounts/login.html', {
        'form': form,
        'email_hint': email_param,
        'registered': registered,
    })


def logout_view(request):
    """Log out and redirect to login page with notice."""
    logout(request)
    messages.info(request, 'You have been logged out successfully.')
    return redirect('accounts:login')


# ---------------------------------------------------------------------------
# Check Email & Instructions Page
# ---------------------------------------------------------------------------

def check_email_view(request):
    """
    Check Email instructions page following Student or Staff registration.
    Displays institutional instructions on checking email, locating the 6-digit OTP,
    and using it as temporary password for first login.
    """
    email = request.GET.get('email', '').strip()
    return render(request, 'accounts/check_email.html', {
        'email': email,
    })


# ---------------------------------------------------------------------------
# Registration Workflow with Brevo Email OTP
# ---------------------------------------------------------------------------

def register_view(request):
    """
    Registration Entrypoint:
    Routes to student registration by default or processes email verification.
    """
    if request.user.is_authenticated:
        return redirect('accounts:dashboard')

    if request.method == 'POST' and 'roll_number' in request.POST:
        return register_student(request)

    requested_role = request.GET.get('role', 'student').lower()
    form = RegistrationRequestForm(request.POST or None)

    if request.method == 'POST' and form.is_valid():
        email = form.cleaned_data['email']
        ip_addr = get_client_ip(request)

        # Dispatch 6-digit verification code via Brevo API
        success, message, _ = create_and_send_otp(
            email=email,
            purpose=EmailOTP.Purpose.REGISTRATION,
            ip_address=ip_addr,
        )

        if success:
            request.session['reg_email'] = email
            request.session['reg_role'] = form.cleaned_data.get('resolved_role', User.Role.STUDENT)
            messages.success(
                request,
                f"A 6-digit verification code has been dispatched to {email}. "
                "Please enter the code below to verify your email.",
            )
            return redirect('accounts:verify_otp')
        else:
            messages.error(request, message)
            form.add_error('email', message)

    return render(request, 'accounts/register.html', {
        'form': form,
        'requested_role': requested_role,
    })


def verify_otp_view(request):
    """
    Step 2: Verify the 6-digit OTP sent to the user's email via Brevo.
    Enforces 5-minute expiry, max 5 attempts, and single-use consumption.
    """
    if request.user.is_authenticated:
        return redirect('accounts:dashboard')

    email = request.session.get('reg_email')
    if not email:
        messages.warning(request, "Please enter your college email to begin registration.")
        return redirect('accounts:register')

    from .forms import VerifyOTPForm
    form = VerifyOTPForm(request.POST or None, email=email)
    if request.method == 'POST' and form.is_valid():
        request.session['reg_otp_verified'] = True
        messages.success(request, "Email verified successfully! Please complete your account details.")
        return redirect('accounts:complete_registration')

    return render(request, 'accounts/verify_otp.html', {
        'form': form,
        'email': email,
    })


def resend_otp_view(request):
    """
    Allows resending an OTP code with 60-second cooldown enforcement during registration.
    """
    email = (
        request.POST.get('email')
        or request.session.get('reg_email')
        or request.GET.get('email', '')
    ).strip().lower()

    if not email:
        messages.error(request, "No registration in progress. Please enter your college email.")
        return redirect('accounts:register')

    ip_addr = get_client_ip(request)
    success, message, _ = create_and_send_otp(
        email=email,
        purpose=EmailOTP.Purpose.REGISTRATION,
        ip_address=ip_addr,
    )

    if success:
        messages.success(request, f"A fresh 6-digit verification code has been sent to {email}.")
    else:
        messages.error(request, message)

    return redirect('accounts:verify_otp')


def complete_registration_view(request):
    """
    Step 3: Account details & password setup after successful email OTP verification.
    """
    if request.user.is_authenticated:
        return redirect('accounts:dashboard')

    email = request.session.get('reg_email')
    is_verified = request.session.get('reg_otp_verified')
    role = request.session.get('reg_role', User.Role.STUDENT)

    if not email or not is_verified:
        messages.warning(request, "Please verify your email address first.")
        return redirect('accounts:register')

    if role == User.Role.STUDENT:
        initial_data = {'email': email}
        if request.method == 'POST':
            post_data = request.POST.copy()
            post_data['email'] = email
            form = StudentRegistrationForm(post_data)
        else:
            form = StudentRegistrationForm(initial=initial_data)

        if request.method == 'POST' and form.is_valid():
            user = form.save()
            user.is_password_set = True
            user.save()

            request.session.pop('reg_email', None)
            request.session.pop('reg_role', None)
            request.session.pop('reg_otp_verified', None)

            login(request, user)
            messages.success(
                request,
                f"Registration successful! Welcome to LeaveEase, {user.get_full_name() or user.username}."
            )
            return redirect('accounts:student_dashboard')

        return render(request, 'accounts/complete_registration.html', {
            'form': form,
            'email': email,
            'role_label': 'Student',
        })
    else:
        initial_data = {'email': email}
        if request.method == 'POST':
            post_data = request.POST.copy()
            post_data['email'] = email
            form = StaffRegistrationForm(post_data)
        else:
            form = StaffRegistrationForm(initial=initial_data)

        if request.method == 'POST' and form.is_valid():
            user = form.save()
            user.is_password_set = True
            user.save()

            request.session.pop('reg_email', None)
            request.session.pop('reg_role', None)
            request.session.pop('reg_otp_verified', None)

            login(request, user)
            messages.success(
                request,
                f"Registration successful! Welcome to LeaveEase, {user.get_full_name() or user.username}."
            )
            return redirect('accounts:dashboard')

        roster_data = {
            item['key']: {
                'email': item.get('email', ''),
                'contact': item.get('contact', ''),
                'username': item.get('default_username', ''),
                'first_name': item.get('first_name', ''),
                'last_name': item.get('last_name', ''),
                'designation': item.get('designation', ''),
                'role': item.get('role', ''),
            }
            for item in OFFICIAL_FACULTY_ROSTER
        }

        return render(request, 'accounts/complete_registration.html', {
            'form': form,
            'email': email,
            'role_label': 'Staff / Faculty',
            'roster_data': roster_data,
        })


def register_student(request):
    """
    Final Student Registration Page (ASM Institution).
    Sections:
    - Section A: Personal Information (Full Name, Institutional Email)
    - Section B: Academic Information (PRN, Course, Academic Year, Class/Division, Batch)
    - Section C: Contact Information (WhatsApp 10-digit mobile number)
    - Section D: Institution Details (Institution: ASM Institution [fixed], Terms & Conditions [checkbox])

    Workflow:
    1. Validates all inputs.
    2. Atomically creates User (is_password_set=False, unusable password) and StudentProfile (mentor=None, class_teacher=None).
    3. Generates 6-digit OTP via secrets.
    4. Dispatches OTP via Brevo API.
    5. Redirects to /accounts/check-email/?email={email}.
    """
    if request.user.is_authenticated:
        return redirect('accounts:dashboard')

    form = StudentRegistrationForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        user = form.save()
        ip_addr = get_client_ip(request)

        # Dispatch 6-digit OTP via Brevo
        success, message, _ = create_and_send_otp(
            email=user.email,
            purpose=EmailOTP.Purpose.REGISTRATION,
            user=user,
            ip_address=ip_addr,
        )

        if success:
            messages.success(
                request,
                f"Registration details submitted successfully! A 6-digit verification code has been dispatched to {user.email}."
            )
        else:
            messages.warning(
                request,
                f"Account created, but email delivery encountered an issue: {message}. Please use the resend button if needed."
            )

        return redirect(f"{reverse('accounts:check_email')}?email={user.email}")

    return render(request, 'accounts/register_student.html', {'form': form})


def register_staff(request):
    """
    Staff / Faculty registration endpoint.
    Public self-registration is strictly blocked.
    Only authenticated Administrators (HOD or Superuser) can provision staff accounts.
    If unauthenticated, displays administrative provisioning notice with return navigation.
    """
    if not request.user.is_authenticated:
        if request.method == 'POST':
            messages.warning(
                request,
                "Staff accounts cannot be registered through public registration. "
                "Faculty accounts are provisioned exclusively by the Department HOD or Administrator."
            )
            return redirect('accounts:login')
        return render(request, 'accounts/register_staff.html')

    if not (request.user.role == User.Role.HOD or request.user.is_superuser):
        messages.error(request, "Access denied. Only the Department HOD or Administrator can create faculty accounts.")
        return redirect('accounts:dashboard')

    from .forms import AdminStaffCreationForm
    form = AdminStaffCreationForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        user = form.save()
        ip_addr = get_client_ip(request)
        success, message, _ = create_and_send_otp(
            email=user.email,
            purpose=EmailOTP.Purpose.REGISTRATION,
            user=user,
            ip_address=ip_addr,
        )
        if success:
            messages.success(
                request,
                f"Staff account for {user.get_full_name() or user.username} created successfully! "
                f"An activation OTP has been dispatched to {user.email}."
            )
        else:
            messages.warning(request, f"Staff account created, but email notification failed: {message}")
        return redirect('staff:hod_staff')

    return render(request, 'staff/hod/create_staff.html', {'form': form})


@login_required
def set_password_view(request):
    """
    Step 2: Mandatory Permanent Password Setup.
    Enforces password complexity (min 12 chars, uppercase, lowercase, numbers, special chars)
    and marks user setup complete (is_password_set=True).
    """
    if request.user.is_password_set and not request.session.get('requires_password_update'):
        return redirect('accounts:dashboard')

    from .forms import SetPasswordForm
    form = SetPasswordForm(request.POST or None, user=request.user)
    if request.method == 'POST' and form.is_valid():
        user = form.save()
        update_session_auth_hash(request, user)
        request.session.pop('requires_password_update', None)
        messages.success(
            request,
            "Your permanent password has been set successfully! Welcome to LeaveEase.",
        )
        if user.is_student:
            return redirect('accounts:student_dashboard')
        elif user.is_mentor:
            return redirect('accounts:mentor_dashboard')
        elif user.is_class_teacher:
            return redirect('accounts:class_teacher_dashboard')
        elif user.is_hod:
            return redirect('accounts:hod_dashboard')
        return redirect('accounts:dashboard')

    return render(request, 'accounts/update_password.html', {'form': form})

update_password_view = set_password_view


def forgot_password_view(request):
    """
    Forgot Password Step 1: User submits email to receive a password reset OTP.
    """
    if request.user.is_authenticated:
        return redirect('accounts:dashboard')

    form = ForgotPasswordForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        email = form.cleaned_data['email']
        user = User.objects.filter(email__iexact=email).first()
        ip_addr = get_client_ip(request)

        success, message, _ = create_and_send_otp(
            email=email,
            purpose=EmailOTP.Purpose.PASSWORD_RESET,
            user=user,
            ip_address=ip_addr,
        )

        if success:
            messages.success(
                request,
                f"A 6-digit password reset code has been sent to {email}. "
                "Please enter it below to set your new password.",
            )
            return redirect(f"{reverse('accounts:reset_password')}?email={email}")
        else:
            messages.error(request, message)
            form.add_error('email', message)

    return render(request, 'accounts/forgot_password.html', {'form': form})


def reset_password_view(request):
    """
    Forgot Password Step 2: User verifies reset OTP and updates their password.
    """
    if request.user.is_authenticated:
        return redirect('accounts:dashboard')

    email = (request.GET.get('email') or request.POST.get('email') or '').strip().lower()
    initial_data = {'email': email} if email else {}

    form = ResetPasswordForm(request.POST or None, initial=initial_data)
    if request.method == 'POST' and form.is_valid():
        form.save()
        messages.success(
            request,
            "Your password has been reset successfully! Please log in with your new password.",
        )
        return redirect(f"{reverse('accounts:login')}?email={email}")

    return render(request, 'accounts/reset_password.html', {
        'form': form,
        'email': email,
    })


# ---------------------------------------------------------------------------
# Dashboards (Role-based dispatch & dedicated views)
# ---------------------------------------------------------------------------

@login_required
def dashboard(request):
    """
    Central router that redirects each authenticated user to their role-specific dashboard.
    Intercepts users requiring permanent password creation and routes to set_password.
    """
    if request.session.get('requires_password_update') or not getattr(request.user, 'is_password_set', True):
        return redirect('accounts:set_password')

    user = request.user
    if user.is_student:
        return redirect('accounts:student_dashboard')
    elif user.is_mentor:
        return redirect('accounts:mentor_dashboard')
    elif user.is_class_teacher:
        return redirect('accounts:class_teacher_dashboard')
    elif user.is_hod:
        return redirect('accounts:hod_dashboard')
    elif user.is_superuser:
        return redirect('admin:index')

    return redirect('accounts:profile')


@login_required
@role_required(User.Role.STUDENT)
def student_dashboard(request):
    """Dashboard entrypoint for students: routes to complete student dashboard."""
    return redirect('students:overview')


@login_required
@role_required(User.Role.MENTOR, User.Role.CLASS_TEACHER)
def mentor_dashboard(request):
    """Dashboard entrypoint for Mentors: routes to complete Mentor dashboard."""
    return redirect('staff:mentor_overview')


@login_required
@role_required(User.Role.CLASS_TEACHER)
def class_teacher_dashboard(request):
    """Dashboard entrypoint for Class Teachers: routes to complete Class Teacher dashboard."""
    return redirect('staff:teacher_overview')


@login_required
@role_required(User.Role.HOD)
def hod_dashboard(request):
    """Dashboard view restricted to HOD (routes to complete HOD Dashboard)."""
    return redirect('staff:hod_overview')


# ---------------------------------------------------------------------------
# Profile
# ---------------------------------------------------------------------------

@login_required
def profile_view(request):
    """View and edit own profile."""
    user = request.user
    context = {'user': user}

    if user.is_student:
        try:
            profile = user.student_profile
        except User.student_profile.RelatedObjectDoesNotExist:
            return render(request, 'accounts/profile.html', context)

        form = StudentProfileForm(
            request.POST or None,
            instance=profile,
        )
        if request.method == 'POST' and form.is_valid():
            form.save()
            messages.success(request, 'Profile updated successfully.')
            return redirect('accounts:profile')

        context['profile'] = profile
        context['form'] = form

    elif hasattr(user, 'staff_profile'):
        context['profile'] = user.staff_profile

    return render(request, 'accounts/profile.html', context)

