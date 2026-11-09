"""
reports/views.py
================
Views for the reports application.
Modular stub - business logic will be implemented in subsequent phases.
"""

from django.shortcuts import redirect, render


def index(request):
    """Entrypoint for the leave reports & analytics module."""
    if request.user.is_authenticated and getattr(request.user, 'role', None) == 'HOD':
        return redirect('staff:hod_reports')
    return render(request, 'reports/index.html')
