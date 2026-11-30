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
# Authentication: Registration, Unified Login, Resend OTP, Password Setup
# ---------------------------------------------------------------------------

def register_view(request):
    """
    Step 1: Public Registration Page.
    Prompts for College Email Address, checks institutional authorization,
    generates secure 6-digit OTP, dispatches via Brevo, and redirects to Login.
    """
    if request.user.is_authenticated:
        return redirect('accounts:dashboard')

    # If full legacy student registration payload is posted directly
    if request.method == 'POST' and 'roll_number' in request.POST:
        return register_student(request)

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
            messages.success(
                request,
                f"A 6-digit verification code has been dispatched to {email}. "
                "Please enter your email and OTP below to log in.",
            )
            request.session['pending_otp_email'] = email
            login_url = f"{reverse('accounts:login')}?email={email}"
            return redirect(login_url)
        else:
            messages.error(request, message)
            form.add_error('email', message)

    return render(request, 'accounts/register.html', {'form': form})


def login_view(request):
    """
    Step 3 & Step 6: Unified Login View.
    Supports:
    - Normal login: Username or College Email + Permanent Password.
    - First-time OTP login: College Email + 6-digit OTP.
    """
    if request.user.is_authenticated:
        return redirect('accounts:dashboard')

    prefill_email = request.GET.get('email') or request.session.get('pending_otp_email', '')
    initial_data = {'username': prefill_email} if prefill_email else {}

    form = LoginForm(request.POST or None, initial=initial_data)
    if request.method == 'POST' and form.is_valid():
        user = form.cleaned_data['user']
        auth_type = form.cleaned_data.get('auth_type', 'PASSWORD')
        requires_pw_update = form.cleaned_data.get('requires_password_update', False)

        # Authenticate session
        login(request, user)

        # If user logged in using temporary OTP or has not set a permanent password:
        if auth_type == 'OTP' or requires_pw_update or not getattr(user, 'is_password_set', True):
            request.session['requires_password_update'] = True
            messages.info(
                request,
                "Email verification successful! Please set your permanent password to continue.",
            )
            return redirect('accounts:update_password')

        # Normal login with permanent password
        request.session.pop('requires_password_update', None)
        messages.success(request, f"Welcome back, {user.get_full_name() or user.username}!")

        next_url = request.GET.get('next')
        if next_url and url_has_allowed_host_and_scheme(next_url, allowed_hosts={request.get_host()}):
            return redirect(next_url)
        return redirect('accounts:dashboard')

    return render(request, 'accounts/login.html', {
        'form': form,
        'prefill_email': prefill_email,
    })


def resend_otp_view(request):
    """
    Allows resending an OTP code with 60-second cooldown enforcement.
    """
    email = (request.POST.get('email') or request.GET.get('email') or request.session.get('pending_otp_email', '')).strip().lower()

    if not email:
        messages.error(request, "Please enter your college email address to resend OTP.")
        return redirect('accounts:login')

    ip_addr = get_client_ip(request)
    purpose = request.POST.get('purpose') or request.GET.get('purpose') or EmailOTP.Purpose.REGISTRATION

    success, message, _ = create_and_send_otp(
        email=email,
        purpose=purpose,
        ip_address=ip_addr,
    )

    if success:
        messages.success(request, f"A fresh verification code has been sent to {email}.")
    else:
        messages.error(request, message)

    return redirect(f"{reverse('accounts:login')}?email={email}")


@login_required
def update_password_view(request):
    """
    Step 4: Mandatory Password Setup Page.
    Enforces password complexity (min 8 chars, uppercase, lowercase, numbers, special chars)
    and marks user setup complete.
    """
    form = UpdatePasswordForm(request.POST or None, user=request.user)
    if request.method == 'POST' and form.is_valid():
        user = form.save()
        # Keep user authenticated after password change
        update_session_auth_hash(request, user)
        # Clear mandatory setup flags
        request.session.pop('requires_password_update', None)
        messages.success(
            request,
            "Your permanent password has been set successfully! Welcome to your dashboard.",
        )
        return redirect('accounts:dashboard')

    return render(request, 'accounts/update_password.html', {'form': form})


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


def logout_view(request):
    """Log out securely and clear all session data."""
    logout(request)
    messages.info(request, 'You have been logged out successfully.')
    return redirect('accounts:login')


# ---------------------------------------------------------------------------
# Registration
# ---------------------------------------------------------------------------

def register_student(request):
    """
    Public self-registration form for students.
    Strictly enforced to only create STUDENT accounts.
    """
    if request.user.is_authenticated:
        return redirect('accounts:dashboard')

    form = StudentRegistrationForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        user = form.save()
        login(request, user)
        messages.success(request, 'Registration successful! Welcome to LeaveEase.')
        return redirect('accounts:student_dashboard')

    return render(request, 'accounts/register_student.html', {'form': form})


def register_staff(request):
    """
    Staff / Faculty registration view.
    Open for faculty self-service registration via the special link beside student registration,
    as well as for HOD administrative account provisioning.
    """
    if request.user.is_authenticated and not request.user.is_hod:
        return redirect('accounts:dashboard')

    form = StaffRegistrationForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        user = form.save()
        if not request.user.is_authenticated:
            login(request, user)
            messages.success(request, f'Registration successful! Welcome to LeaveEase, {user.get_full_name() or user.username}.')
            return redirect('accounts:dashboard')
        else:
            messages.success(request, f'Faculty account for {user.get_full_name() or user.username} created successfully.')
            return redirect('accounts:hod_dashboard')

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

    return render(request, 'accounts/register_staff.html', {
        'form': form,
        'roster_data': roster_data,
    })


# ---------------------------------------------------------------------------
# Dashboards (Role-based dispatch & dedicated views)
# ---------------------------------------------------------------------------

@login_required
def dashboard(request):
    """
    Central router that redirects each authenticated user to their role-specific dashboard.
    Enforces mandatory password setup: users must complete setup before dashboard access.
    """
    if request.session.get('requires_password_update') or not getattr(request.user, 'is_password_set', True):
        return redirect('accounts:update_password')

    user = request.user
    if user.is_student:
        return redirect('accounts:student_dashboard')
    elif user.is_mentor:
        return redirect('accounts:mentor_dashboard')
    elif user.is_class_teacher:
        return redirect('accounts:class_teacher_dashboard')
    elif user.is_hod:
        return redirect('accounts:hod_dashboard')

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

