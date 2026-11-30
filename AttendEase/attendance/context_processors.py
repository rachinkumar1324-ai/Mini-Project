"""
context_processors.py - Context Processors for Django Templates.

Project: AttendEase – Student Attendance System
Student: Rachin Manoj Singh (MCA - Sem I)

What is a Context Processor?
  A context processor is a Python function that takes the current HTTP request
  and returns a dictionary of variables.
  Django automatically injects these variables into EVERY template rendered across
  the entire project, so we don't have to manually pass them in each view!
"""

from django.conf import settings
from .decorators import current_account


def account_context(request):
    """
    Supplies the logged-in user account and project feature flags to all templates.

    Variables injected:
      - 'account': The current UserAccount object (or None if not logged in).
      - 'teacher_can_import': Boolean flag indicating if teachers can import CSV files.
      - 'student_can_export': Boolean flag indicating if students can export summaries.

    Returns:
      dict: Context dictionary available in all HTML templates.
    """
    return {
        "account": current_account(request),
        "teacher_can_import": getattr(settings, "TEACHER_CAN_IMPORT", True),
        "student_can_export": getattr(settings, "STUDENT_CAN_EXPORT", True),
    }
