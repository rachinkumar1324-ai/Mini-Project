"""
views_attendance.py - Attendance Marking and Modification Views.

Project: AttendEase – Student Attendance System
Student: Rachin Manoj Singh (MCA - Sem I)

This module handles:
  1. Selecting class, subject, and date for marking attendance.
  2. Enforcing teacher assignment permissions (teachers can only mark assigned classes).
  3. Marking students as Present ('P') or Absent ('A').
  4. Preventing duplicate records and allowing seamless corrections.
  5. Logging attendance marking activity in the AuditLog.
"""

from django.contrib import messages
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils import timezone
from .decorators import admin_or_staff_required, current_account
from .helpers import (
    can_mark,
    find_by_id,
    get_assignments,
    log_action,
    parse_strict_date,
)
from .models import Attendance, ClassSection, Student, Subject, UserAccount


def choices_for(account):
    """
    Returns the ClassSections and Subjects available in the drop-down menus.

    Permission Rules:
      - Admin: Receives all classes and all subjects in the system.
      - Teacher: Receives ONLY the classes and subjects assigned to them by Admin.

    Parameters:
      account (UserAccount): The logged-in user.

    Returns:
      tuple: (classes_queryset, subjects_queryset)
    """
    if account.role == UserAccount.ADMIN:
        return ClassSection.objects.all(), Subject.objects.all()

    # Staff / Teacher: filter by their teaching assignments
    assignments = get_assignments(account)
    assigned_class_ids = [a.class_section_id for a in assignments]
    assigned_subject_ids = [a.subject_id for a in assignments]

    classes = ClassSection.objects.filter(pk__in=assigned_class_ids)
    subjects = Subject.objects.filter(pk__in=assigned_subject_ids)
    return classes, subjects


def save_attendance(request, account, selected_class, selected_subject, selected_date, students):
    """
    Saves the attendance status (Present or Absent) for each student.

    Duplicate Prevention and Correction Logic:
      - If no record exists for (student, subject, date): a new Attendance record is created.
      - If a record already exists: its status is updated (corrected) without creating a duplicate.
      - Students without a selected status are skipped.

    Parameters:
      request: The HTTP POST request containing form radio button inputs.
      account (UserAccount): The user who is marking attendance.
      selected_class (ClassSection): Selected class section.
      selected_subject (Subject): Selected subject.
      selected_date (datetime.date): Date of the session.
      students (QuerySet): Students enrolled in the class.
    """
    new_records_count = 0
    corrected_records_count = 0

    # Iterate through all students in the class
    for student in students:
        # Read the radio button value: 'P' or 'A'
        status_value = request.POST.get(f"status_{student.id}")
        if status_value not in (Attendance.PRESENT, Attendance.ABSENT):
            continue

        # Check if an attendance record already exists for this student, subject, and date
        existing_record = Attendance.objects.filter(
            student=student,
            subject=selected_subject,
            date=selected_date
        ).first()

        if existing_record is None:
            # Case 1: First-time marking -> create a new record
            Attendance.objects.create(
                student=student,
                subject=selected_subject,
                date=selected_date,
                class_section=selected_class,
                status=status_value,
                marked_by=account
            )
            new_records_count += 1
        elif existing_record.status != status_value:
            # Case 2: Correction -> update status and marked_by timestamp
            existing_record.status = status_value
            existing_record.marked_by = account
            existing_record.save()
            corrected_records_count += 1

    # Record this action in the audit log
    log_action(
        account=account,
        action="ATTENDANCE",
        details=f"{selected_class.name} / {selected_subject.code} / {selected_date}: "
                f"{new_records_count} new, {corrected_records_count} corrected"
    )

    # Display success message to the user
    messages.success(
        request,
        f"Attendance saved: {new_records_count} new record(s), {corrected_records_count} correction(s)."
    )


@admin_or_staff_required
def mark_attendance(request):
    """
    View for displaying the student attendance register and recording attendance.

    Workflow:
      1. User selects Class, Subject, and Date.
      2. When user clicks 'Load Students', server verifies if the teacher is assigned
         to this class and subject using can_mark().
      3. Active students enrolled in the class are displayed with radio buttons (Present/Absent).
      4. Any previously marked attendance for the selected date is pre-selected.
      5. On form submission (POST), validates that the date is not in the future,
         saves attendance records, and prevents duplicate entries.
    """
    account = current_account(request)
    classes, subjects = choices_for(account)
    today_date = timezone.localdate()

    # Form parameters can come from POST (when saving) or GET (when loading class)
    input_data = request.POST if request.method == "POST" else request.GET

    selected_class = find_by_id(ClassSection, input_data.get("class_section"))
    selected_subject = find_by_id(Subject, input_data.get("subject"))
    selected_date = parse_strict_date(input_data.get("date", "")) or today_date

    students = []
    existing_status_map = {}  # student_id -> status ('P' or 'A')
    register_ready = False

    # Validate that both class and subject have been chosen
    if selected_class and selected_subject:
        # Check teacher permission
        if can_mark(account, selected_class, selected_subject):
            register_ready = True
            # Fetch active students belonging to this class
            students = Student.objects.filter(class_section=selected_class, is_active=True)

            # Look up previously recorded attendance for this subject and date
            prior_records = Attendance.objects.filter(
                subject=selected_subject,
                date=selected_date,
                student__in=students
            )
            for record in prior_records:
                existing_status_map[record.student_id] = record.status
        else:
            messages.error(request, "You are not assigned to this class and subject.")
    elif request.method == "POST":
        messages.error(request, "Please choose a class and a subject.")

    # Process attendance submission
    if request.method == "POST" and register_ready:
        if parse_strict_date(input_data.get("date", "")) is None:
            messages.error(request, "Please enter a valid date.")
        elif selected_date > today_date:
            # Synopsis Rule: Attendance cannot be marked for future dates
            messages.error(request, "Attendance cannot be marked for a future date.")
        else:
            save_attendance(
                request=request,
                account=account,
                selected_class=selected_class,
                selected_subject=selected_subject,
                selected_date=selected_date,
                students=students
            )
            redirect_query = (
                f"?class_section={selected_class.pk}&subject={selected_subject.pk}&date={selected_date}"
            )
            return redirect(reverse("mark_attendance") + redirect_query)

    context = {
        "classes": classes,
        "subjects": subjects,
        "selected_class": selected_class,
        "selected_subject": selected_subject,
        "selected_date": selected_date,
        "today": today_date,
        "students": students,
        "existing": existing_status_map,
        "ready": register_ready,
    }
    return render(request, "attendance/mark_attendance.html", context)
