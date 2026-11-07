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

from django.http import HttpResponseForbidden


def role_required(*allowed_roles):
    """
    Decorator that restricts a view to users whose ``role`` is in
    *allowed_roles*.  Returns **403 Forbidden** for unauthorised roles.

    Must be applied **after** ``@login_required`` so that
    ``request.user`` is guaranteed to be authenticated.
    """

    def decorator(view_func):
        @wraps(view_func)
        def _wrapped(request, *args, **kwargs):
            if request.user.role not in allowed_roles:
                return HttpResponseForbidden(
                    '<h1>403 Forbidden</h1>'
                    '<p>You do not have permission to access this page.</p>'
                )
            return view_func(request, *args, **kwargs)

        return _wrapped

    return decorator

