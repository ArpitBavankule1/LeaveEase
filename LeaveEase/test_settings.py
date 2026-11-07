"""
LeaveEase/test_settings.py
==========================
Settings override for running tests without a MySQL server.

Uses SQLite in-memory database for fast, isolated testing.

Usage:
    python manage.py test --settings=LeaveEase.test_settings
"""

from .settings import *  # noqa: F401, F403

# Override database to use SQLite in-memory for testing
DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.sqlite3',
        'NAME': ':memory:',
    }
}

