"""
accounts/decorators.py
======================
Role-based access control decorators for LeaveEase views.

Usage::

    @login_required
    @role_required(User.Role.STUDENT)
    def my_student_view(request):
        ...

    @login_required
    @role_required(User.Role.MENTOR, User.Role.CLASS_TEACHER)
    def my_staff_view(request):
        ...
"""

from functools import wraps
from django.contrib.auth import REDIRECT_FIELD_NAME
from django.http import HttpResponseForbidden
from django.shortcuts import redirect

from .models import is_unapproved_staff_user


def role_required(*allowed_roles):
    """
    Decorator that restricts a view to users whose ``role`` is in *allowed_roles*.
    
    Security rules:
    - Unauthenticated users are redirected to login.
    - Inactive accounts are blocked with 403 Forbidden.
    - Users without the required role are blocked with 403 Forbidden.
    """

    def decorator(view_func):
        @wraps(view_func)
        def _wrapped(request, *args, **kwargs):
            if not request.user.is_authenticated:
                return redirect(f"/accounts/login/?{REDIRECT_FIELD_NAME}={request.path}")

            # Intercept users who need to complete their first-time permanent password setup
            session = getattr(request, 'session', {})
            if session.get('requires_password_update') or not getattr(request.user, 'is_password_set', True):
                return redirect('/accounts/set-password/')

            if getattr(request.user, 'is_deleted', False) or not request.user.is_active:
                return HttpResponseForbidden(
                    '<h1>403 Forbidden</h1>'
                    '<p>Your account is inactive or removed. Please contact your administrator.</p>'
                )

            # Defense-in-depth: block pending or rejected staff registration requests
            if is_unapproved_staff_user(request.user):
                return HttpResponseForbidden(
                    '<h1>403 Forbidden</h1>'
                    '<p>Your staff registration has not been approved by an administrator.</p>'
                )

            is_admin_override = request.user.is_superuser and 'HOD' in allowed_roles
            if request.user.role not in allowed_roles and not is_admin_override:
                return HttpResponseForbidden(
                    '<h1>403 Forbidden</h1>'
                    f'<p>Access denied. This page is restricted to: {", ".join(allowed_roles)}.</p>'
                )

            return view_func(request, *args, **kwargs)

        return _wrapped

    return decorator

