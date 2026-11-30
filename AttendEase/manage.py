#!/usr/bin/env python
"""
manage.py - Django Command-Line Utility for AttendEase.

Project: AttendEase – Student Attendance System
Student: Rachin Manoj Singh (MCA - Sem I, Sinhgad Institute of Management)
Guide: Prof. Balchandra Doddi

What is manage.py?
  This is the primary command-line tool for managing your Django project.
  Common commands used in this project:
    - python manage.py runserver         (Starts the local development web server)
    - python manage.py makemigrations    (Prepares new database schema changes)
    - python manage.py migrate           (Applies database schema to db.sqlite3)
    - python manage.py create_admin      (Creates the first university admin account)
    - python manage.py load_demo_data    (Populates sample classes, teachers, students)
    - python manage.py test attendance   (Runs automated system tests)
"""

import os
import sys


def main():
    """
    Sets the default Django settings module and delegates commands
    to Django's command-line execution utility.
    """
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "attendance_project.settings")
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
