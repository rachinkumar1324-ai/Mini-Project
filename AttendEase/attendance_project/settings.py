"""
settings.py - Configuration Settings for AttendEase Project.

Project: AttendEase – Student Attendance System
Student: Rachin Manoj Singh (MCA - Sem I, Sinhgad Institute of Management)
Guide: Prof. Balchandra Doddi

This file contains all the global configuration options for the Django web framework:
  - Database settings (SQLite)
  - Installed applications and middleware
  - Template directories and context processors
  - Timezone and security flags
  - Custom AttendEase feature switches
"""

from pathlib import Path

# BASE_DIR points to the root directory where manage.py is located
BASE_DIR = Path(__file__).resolve().parent.parent

# Security key used by Django for cryptographic signing (sessions, CSRF protection).
SECRET_KEY = "replace-this-development-key-before-deployment"

# DEBUG mode shows helpful error pages during development.
# Set to False when hosting on a live production server.
DEBUG = True

# Allowed host names / domains that can serve this site
ALLOWED_HOSTS = ["127.0.0.1", "localhost"]

# Applications enabled in this project.
# Note: django.contrib.auth is omitted because AttendEase uses its own custom
# role-based authentication system as specified in the project synopsis.
INSTALLED_APPS = [
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "attendance",  # Our main application
]

# Middleware components that process requests and responses globally
MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

# Root URL configuration file
ROOT_URLCONF = "attendance_project.urls"

# Template engine configuration
TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.messages.context_processors.messages",
                # Custom context processor injecting account and feature flags into all templates
                "attendance.context_processors.account_context",
            ],
        },
    },
]

# WSGI application callable for deployment
WSGI_APPLICATION = "attendance_project.wsgi.application"

# Database Configuration:
# Uses SQLite3 as specified in Section 5.1 of the Project Synopsis.
# The database file 'db.sqlite3' is stored directly in the project directory.
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": BASE_DIR / "db.sqlite3",
    }
}

# Internationalization and Timezone:
LANGUAGE_CODE = "en-us"
TIME_ZONE = "Asia/Kolkata"  # Standard Indian Time (IST)
USE_I18N = True
USE_TZ = True

# Static files (CSS, JavaScript, Images) configuration
STATIC_URL = "static/"
STATICFILES_DIRS = [BASE_DIR / "static"]

# Default primary key field type for models
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# ============================================================================
# AttendEase Custom Feature Switches (from Project Synopsis, Section 4.6)
# ============================================================================

# True: Teachers can import attendance CSV files for their assigned classes
TEACHER_CAN_IMPORT = True

# True: Students can download a CSV file of their own personal attendance summary
STUDENT_CAN_EXPORT = True

# Minimum required attendance percentage. Students below this limit are marked in red
LOW_ATTENDANCE_LIMIT = 75

# Minimum required length for user passwords
MIN_PASSWORD_LENGTH = 8
