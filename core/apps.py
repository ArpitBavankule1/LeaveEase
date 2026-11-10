"""
core/apps.py
============
Django application configuration for LeaveEase Public & Core Website.
"""

from django.apps import AppConfig


class CoreConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'core'
    verbose_name = 'LeaveEase Public & Core'

