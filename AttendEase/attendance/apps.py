"""
apps.py - Application Configuration for the 'attendance' App.

Project: AttendEase – Student Attendance System
Student: Rachin Manoj Singh (MCA - Sem I)

What is apps.py?
  This file configures application metadata and registers the 'attendance' app
  within the Django framework.
"""

from django.apps import AppConfig


class AttendanceConfig(AppConfig):
    """
    Standard application configuration class for the AttendEase attendance module.
    """
    # Specifies 64-bit integer as default auto-incrementing primary key type
    default_auto_field = "django.db.models.BigAutoField"
    name = "attendance"
