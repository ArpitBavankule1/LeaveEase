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
from django.contrib.auth import login, logout
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render
from django.utils.http import url_has_allowed_host_and_scheme

from .decorators import role_required
from .forms import (
    LoginForm,
    StudentProfileForm,
    StudentRegistrationForm,
    StaffRegistrationForm,
)
from .models import User


# ---------------------------------------------------------------------------
# Authentication
# ---------------------------------------------------------------------------

def login_view(request):
    """Log the user in with username + password."""
    if request.user.is_authenticated:
        return redirect('accounts:dashboard')

    form = LoginForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        user = form.cleaned_data['user']
        login(request, user)

        next_url = request.GET.get('next')
        if next_url and url_has_allowed_host_and_scheme(next_url, allowed_hosts={request.get_host()}):
            return redirect(next_url)
        return redirect('accounts:dashboard')

    return render(request, 'accounts/login.html', {'form': form})


def logout_view(request):
    """Log out and redirect to login page with notice."""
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


@login_required
@role_required(User.Role.HOD)
def register_staff(request):
    """Staff registration — strictly restricted to HOD / Admin."""
    form = StaffRegistrationForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        user = form.save()
        messages.success(request, f'Faculty account for {user.get_full_name() or user.username} created successfully.')
        return redirect('accounts:hod_dashboard')

    return render(request, 'accounts/register_staff.html', {'form': form})


# ---------------------------------------------------------------------------
# Dashboards (Role-based dispatch & dedicated views)
# ---------------------------------------------------------------------------

@login_required
def dashboard(request):
    """
    Central router that redirects each authenticated user to their role-specific dashboard.
    """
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
    """Dashboard view restricted to students."""
    user = request.user
    profile = getattr(user, 'student_profile', None)
    attendance = getattr(profile, 'attendance_record', None) if profile else None
    context = {
        'user': user,
        'profile': profile,
        'attendance': attendance,
    }
    return render(request, 'accounts/dashboard_student.html', context)


@login_required
@role_required(User.Role.MENTOR, User.Role.CLASS_TEACHER)
def mentor_dashboard(request):
    """Dashboard view restricted to Mentors and Class Teachers acting as mentors."""
    user = request.user
    profile = getattr(user, 'staff_profile', None)
    context = {
        'user': user,
        'profile': profile,
    }
    return render(request, 'accounts/dashboard_mentor.html', context)


@login_required
@role_required(User.Role.CLASS_TEACHER)
def class_teacher_dashboard(request):
    """Dashboard view restricted to Class Teachers."""
    user = request.user
    profile = getattr(user, 'staff_profile', None)
    context = {
        'user': user,
        'profile': profile,
    }
    return render(request, 'accounts/dashboard_class_teacher.html', context)


@login_required
@role_required(User.Role.HOD)
def hod_dashboard(request):
    """Dashboard view restricted to HOD (Head of Department / Admin)."""
    user = request.user
    profile = getattr(user, 'staff_profile', None)
    context = {
        'user': user,
        'profile': profile,
    }
    return render(request, 'accounts/dashboard_hod.html', context)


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

