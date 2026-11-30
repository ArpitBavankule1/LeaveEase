"""
accounts/middleware.py
======================
Enforces mandatory password updates after first OTP verification.

Security rules:
- Any authenticated user with ``is_password_set=False`` or ``request.session['requires_password_update']``
  is strictly confined to the Update Password workflow.
- Access to any dashboard, student module, staff module, leave management,
  attendance, or API endpoint is blocked until permanent password setup is complete.
"""

from django.contrib import messages
from django.shortcuts import redirect
from django.urls import reverse


class MandatoryPasswordUpdateMiddleware:
    """
    Middleware that intercepts requests from authenticated users who have not yet
    configured their permanent password, redirecting them to the Update Password page.
    """

    ALLOWED_PATH_PREFIXES = (
        '/accounts/update-password/',
        '/accounts/logout/',
        '/static/',
        '/media/',
    )

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if request.user.is_authenticated:
            requires_pw_change = (
                request.session.get('requires_password_update', False)
                or not getattr(request.user, 'is_password_set', True)
            )

            if requires_pw_change:
                current_path = request.path
                # Allow access only to update-password, logout, and static assets
                if not any(current_path.startswith(prefix) for prefix in self.ALLOWED_PATH_PREFIXES):
                    messages.warning(
                        request,
                        "You must set a permanent password before accessing your account dashboard.",
                    )
                    return redirect('accounts:update_password')

        return self.get_response(request)
