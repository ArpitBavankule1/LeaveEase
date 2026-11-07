"""
reports/views.py
================
Views for the reports application.
Modular stub - business logic will be implemented in subsequent phases.
"""

from django.shortcuts import render


def index(request):
    """Entrypoint for the leave reports & analytics module."""
    return render(request, 'reports/index.html')
