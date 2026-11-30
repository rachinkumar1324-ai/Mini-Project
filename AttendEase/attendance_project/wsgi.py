"""
wsgi.py - Web Server Gateway Interface (WSGI) Configuration.

Project: AttendEase – Student Attendance System
Student: Rachin Manoj Singh (MCA - Sem I)

What is WSGI?
  WSGI is the standard Python specification that enables web servers
  (such as Apache or Nginx) to communicate with Python web applications.
"""

import os
from django.core.wsgi import get_wsgi_application

# Point to project settings
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "attendance_project.settings")

# Expose the WSGI callable application object
application = get_wsgi_application()
