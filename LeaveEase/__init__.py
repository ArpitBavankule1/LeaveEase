"""
LeaveEase project package initialization.

Ensures compatibility with MySQL 8.0+ series under Django 6.1+.
"""

try:
    from django.db.backends.mysql.features import DatabaseFeatures

    # Permit MySQL 8.0+ versions (Django 6.1 default expects 8.4+ LTS)
    DatabaseFeatures.minimum_database_version = property(
        lambda self: (10, 11) if self.connection.mysql_is_mariadb else (8, 0)
    )
except ImportError:
    pass

