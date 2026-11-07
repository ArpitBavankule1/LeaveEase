"""
staff/views.py
==============
Views for the staff application.
Modular stub - business logic will be implemented in subsequent phases.
"""

from django.shortcuts import render


def index(request):
    """Entrypoint / dashboard view for staff members."""
    return render(request, 'staff/index.html')
