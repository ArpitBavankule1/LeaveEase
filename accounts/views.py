"""
accounts/views.py
=================
Authentication and dashboard views for LeaveEase.

Views
-----
- **login_view** / **logout_view** : Session-based auth.
- **register_student** : Self-registration for students.
- **register_staff** : Staff registration (HOD only).
- **dashboard** : Role-based redirect to the correct dashboard.
- **profile_view** : View / edit own profile.
"""

from django.contrib.auth import login, logout
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render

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
        # Redirect to ?next= if present, else dashboard
        next_url = request.GET.get('next', 'accounts:dashboard')
        return redirect(next_url)

    return render(request, 'accounts/login.html', {'form': form})


def logout_view(request):
    """Log out and redirect to login page."""
    logout(request)
    return redirect('accounts:login')


# ---------------------------------------------------------------------------
# Registration
# ---------------------------------------------------------------------------

def register_student(request):
    """Self-registration form for students."""
    if request.user.is_authenticated:
        return redirect('accounts:dashboard')

    form = StudentRegistrationForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        user = form.save()
        login(request, user)
        return redirect('accounts:dashboard')

    return render(request, 'accounts/register_student.html', {'form': form})


@login_required
@role_required(User.Role.HOD)
def register_staff(request):
    """Staff registration — restricted to HOD."""
    form = StaffRegistrationForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        form.save()
        return redirect('accounts:dashboard')

    return render(request, 'accounts/register_staff.html', {'form': form})


# ---------------------------------------------------------------------------
# Dashboard (role-based redirect)
# ---------------------------------------------------------------------------

@login_required
def dashboard(request):
    """
    Redirect users to their profile / dashboard entrypoint.
    """
    user = request.user
    context = {'user': user}

    if user.is_student:
        return render(request, 'accounts/dashboard_student.html', context)
    elif user.is_mentor:
        return render(request, 'accounts/dashboard_mentor.html', context)
    elif user.is_class_teacher:
        return render(request, 'accounts/dashboard_class_teacher.html', context)
    elif user.is_hod:
        return render(request, 'accounts/dashboard_hod.html', context)

    return render(request, 'accounts/profile.html', context)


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
            return redirect('accounts:profile')

        context['profile'] = profile
        context['form'] = form

    elif hasattr(user, 'staff_profile'):
        context['profile'] = user.staff_profile

    return render(request, 'accounts/profile.html', context)
