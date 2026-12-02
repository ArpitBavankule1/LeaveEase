"""
WSGI config for LeaveEase project.

It exposes the WSGI callable as a module-level variable named ``application``.

For more information on this file, see
https://docs.djangoproject.com/en/6.1/howto/deployment/wsgi/
"""

import os
from pathlib import Path
from django.core.wsgi import get_wsgi_application

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'LeaveEase.settings')

application = get_wsgi_application()
app = application

# Resilient auto-migration for Vercel serverless deployment:
# If remote MySQL is unconfigured and fallback /tmp/db.sqlite3 is used,
# ensure all migrations are applied on cold-start so requests never encounter missing tables.
if os.environ.get('VERCEL') == '1' and (os.environ.get('DB_HOST', 'localhost') in ('localhost', '127.0.0.1') and not os.environ.get('DATABASE_URL')):
    try:
        tmp_db = Path('/tmp/db.sqlite3')
        if not tmp_db.exists() or tmp_db.stat().st_size == 0:
            from django.core.management import call_command
            call_command('migrate', interactive=False)
            from accounts.models import Department
            if not Department.objects.exists():
                Department.objects.create(name='Master of Computer Applications', code='MCA')
    except Exception as _init_err:
        import sys
        sys.stderr.write(f"Vercel auto-migration note: {_init_err}\n")


