"""
attendance/views.py
===================
Views for the attendance application.
Modular stub - business logic will be implemented in subsequent phases.
"""

from django.shortcuts import render


def index(request):
    """Entrypoint for the student attendance module."""
    return render(request, 'attendance/index.html')
