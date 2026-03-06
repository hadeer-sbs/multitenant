#!/usr/bin/env python
"""
Django's command-line utility for administrative tasks.

This file is the entry point for all Django management commands:
  python manage.py runserver      → start development server
  python manage.py migrate        → apply database migrations
  python manage.py makemigrations → create new migration files
  python manage.py createsuperuser → create admin user
  python manage.py shell          → open Django interactive shell
"""
import os
import sys


def main():
    """Run administrative tasks."""
    # Tell Django which settings file to use
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

    try:
        from django.core.management import execute_from_command_line
    except ImportError as exc:
        raise ImportError(
            "Couldn't import Django. Are you sure it's installed and "
            "available on your PYTHONPATH environment variable? Did you "
            "forget to activate a virtual environment?"
        ) from exc

    execute_from_command_line(sys.argv)


if __name__ == "__main__":
    main()