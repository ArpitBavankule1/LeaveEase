"""
calendar_management/views.py
============================
Views for the calendar_management application.
Modular stub - business logic will be implemented in subsequent phases.
"""

from django.shortcuts import render


def index(request):
    """Entrypoint for the academic calendar module."""
    return render(request, 'calendar_management/index.html')
