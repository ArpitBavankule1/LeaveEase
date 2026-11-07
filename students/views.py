"""
students/views.py
=================
Views for the students application.
Modular stub - business logic will be implemented in subsequent phases.
"""

from django.http import HttpResponse
from django.shortcuts import render


def index(request):
    """Entrypoint / dashboard view for students."""
    return render(request, 'students/index.html')
