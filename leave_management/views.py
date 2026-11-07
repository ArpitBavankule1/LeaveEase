"""
leave_management/views.py
=========================
Views for the leave_management application.
Modular stub - business logic will be implemented in subsequent phases.
"""

from django.shortcuts import render


def index(request):
    """Entrypoint for the leave management module."""
    return render(request, 'leave_management/index.html')
