"""
views_student.py - Student Self-Attendance View (Module 4.4 and 4.5 of Synopsis).

Project: AttendEase – Student Attendance System
Student: Rachin Manoj Singh (MCA - Sem I)

This module handles:
  1. Student Self-View of Attendance Records:
     - Allows students to view only their own attendance history.
     - Provides filtering by Subject and/or Date Range.
     - Displays overall totals (Present, Absent, Total Classes),
       overall Attendance Percentage, and a subject-by-subject summary.
"""

from django.contrib import messages
from django.shortcuts import redirect, render
from .decorators import student_required, current_account
from .forms import StudentFilterForm
from .helpers import calculate_percentage, get_student_profile, summarize
from .models import Attendance


@student_required
def my_attendance(request):
    """
    Student View: Displays the student's personal attendance history.

    Security & Access Control:
      - Protected by @student_required decorator.
      - Scoped exclusively to the logged-in student's account.
      - A student can never view or modify another student's attendance.

    Features:
      - Subject filter: filter lectures for a specific subject.
      - Date range filter: filter by start date and/or end date.
      - Shows present/absent counts, total percentage, and subject breakdown table.
    """
    account = current_account(request)
    student = get_student_profile(account)

    # Safety check: ensure account is linked to a valid Student profile
    if student is None:
        messages.error(
            request,
            "Your login is not linked to a student profile. Please contact the university office."
        )
        return redirect("profile")

    # Fetch attendance records belonging exclusively to this student
    records = Attendance.objects.filter(student=student).select_related("subject")

    # Initialize and evaluate the filter form
    form = StudentFilterForm(request.GET or None)
    if form.is_valid():
        filter_data = form.cleaned_data
        if filter_data.get("subject"):
            records = records.filter(subject=filter_data["subject"])
        if filter_data.get("date_from"):
            records = records.filter(date__gte=filter_data["date_from"])
        if filter_data.get("date_to"):
            records = records.filter(date__lte=filter_data["date_to"])
    elif form.is_bound:
        # If invalid filters were submitted, show empty results
        records = records.none()

    # Calculate statistics
    total_classes = records.count()
    present_classes = records.filter(status=Attendance.PRESENT).count()
    absent_classes = total_classes - present_classes
    attendance_pct = calculate_percentage(present_classes, total_classes)

    context = {
        "student": student,
        "form": form,
        "records": records,
        "total": total_classes,
        "present": present_classes,
        "absent": absent_classes,
        "percentage": attendance_pct,
        "subject_rows": summarize(records, group_by="subject"),
    }
    return render(request, "attendance/my_attendance.html", context)
