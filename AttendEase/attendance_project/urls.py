"""
urls.py (Project Level) - Root URL Configuration for AttendEase.

Project: AttendEase – Student Attendance System
Student: Rachin Manoj Singh (MCA - Sem I)

What this file does:
  This is the main entry point for URL routing in the Django project.
  It maps authentication endpoints (/login/ and /logout/) and delegates
  all other application URLs to the 'attendance' app.
"""

from django.urls import path, include
from attendance import views_auth

urlpatterns = [
    # Login and Logout authentication endpoints
    path("login/", views_auth.login_view, name="login"),
    path("logout/", views_auth.logout_view, name="logout"),

    # Include all functional URLs from the attendance app
    path("", include("attendance.urls")),
]
