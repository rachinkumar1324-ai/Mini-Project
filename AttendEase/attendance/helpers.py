"""
helpers.py - Reusable Helper Functions for AttendEase.

Project: AttendEase – Student Attendance System
Student: Rachin Manoj Singh (MCA - Sem I)

This module provides common utility functions used across multiple views:
  1. Audit Logging and Account Management
  2. Role and Permission Checking
  3. Attendance Percentage and Summary Calculations
  4. Query Filtering and Safe Database Lookups
"""

from datetime import datetime
from django.conf import settings
from django.db.models import Q
from .models import (
    UserAccount,
    Staff,
    Student,
    TeachingAssignment,
    Attendance,
    AuditLog,
)
from .security import make_password


# ============================================================================
# 1. Audit Logging and User Account Helpers
# ============================================================================

def log_action(account, action, details="", username=""):
    """
    Creates an entry in the AuditLog database table to track important system events.

    Parameters:
      account (UserAccount, optional): The user who performed the action (None if not logged in).
      action (str): Category name (e.g. 'LOGIN', 'LOGOUT', 'ATTENDANCE', 'IMPORT', 'EXPORT').
      details (str): Short explanation of what was done.
      username (str, optional): Explicit username string (useful for failed logins).
    """
    # If a user account is passed, use its username
    if account is not None:
        username = account.username

    # Create the audit log record in the database
    AuditLog.objects.create(
        account=account,
        username=username,
        action=action,
        details=details[:300]  # Limit description to 300 characters
    )


def check_password_rules(password):
    """
    Checks if a chosen password meets the minimum length requirement.

    Parameters:
      password (str): The plain-text password to validate.

    Returns:
      str: An error message if the password is too short, or an empty string if valid.
    """
    min_length = getattr(settings, "MIN_PASSWORD_LENGTH", 8)
    if len(password) < min_length:
        return f"Password must contain at least {min_length} characters."
    return ""


def create_account(username, password, role):
    """
    Creates a new login account with a salted hash password.

    Parameters:
      username (str): The unique login username.
      password (str): Plain-text password to hash and store.
      role (str): One of UserAccount.ADMIN, UserAccount.STAFF, or UserAccount.STUDENT.

    Returns:
      UserAccount: The newly created account object.
    """
    # Generate salt and password hash using our security helper
    salt, password_hash = make_password(password)

    # Save and return the new user account
    return UserAccount.objects.create(
        username=username,
        salt=salt,
        password_hash=password_hash,
        role=role
    )


def reset_password(account, new_password):
    """
    Updates the password for an existing UserAccount.

    Parameters:
      account (UserAccount): The account whose password needs to be changed.
      new_password (str): The new plain-text password.
    """
    salt, password_hash = make_password(new_password)
    account.salt = salt
    account.password_hash = password_hash
    account.save()


def save_profile_with_account(form, profile, role):
    """
    Saves a Student or Staff profile along with its associated login UserAccount.

    Workflow:
      - If it's a new profile: creates a new UserAccount using the form's username and password.
      - If it's an existing profile: updates the password only if a new one was entered.
      - Keeps account 'is_active' synchronized with the profile 'is_active'.

    Parameters:
      form: The validated StudentForm or StaffForm instance.
      profile: The unsaved Student or Staff model instance.
      role (str): UserAccount.STUDENT or UserAccount.STAFF.

    Returns:
      str: A description of the action performed ('created' or 'updated').
    """
    password = form.cleaned_data.get("password", "")
    action_type = "updated"

    # Case A: Brand-new profile without an account yet
    if profile.account is None:
        username = form.cleaned_data["username"]
        profile.account = create_account(username, password, role)
        action_type = "created"
    # Case B: Existing profile, but a new password was typed
    elif password:
        reset_password(profile.account, password)
        action_type = "updated (password reset)"

    # Synchronize active status between profile and login account
    profile.account.is_active = profile.is_active
    profile.account.save()

    # Save the profile itself to the database
    profile.save()
    return action_type


# ============================================================================
# 2. Permission and Scoping Helpers
# ============================================================================

def get_staff_profile(account):
    """
    Retrieves the active Staff (teacher) profile associated with a UserAccount.

    Parameters:
      account (UserAccount): The logged-in teacher's account.

    Returns:
      Staff: The teacher's profile, or None if not found or inactive.
    """
    return Staff.objects.filter(account=account, is_active=True).first()


def get_student_profile(account):
    """
    Retrieves the Student profile associated with a UserAccount.

    Parameters:
      account (UserAccount): The logged-in student's account.

    Returns:
      Student: The student's profile, or None if not found.
    """
    return Student.objects.filter(account=account).first()


def get_assignments(account):
    """
    Returns the teaching assignments (classes and subjects) assigned to a teacher.

    Parameters:
      account (UserAccount): The teacher's login account.

    Returns:
      QuerySet: TeachingAssignment objects for this teacher, or empty QuerySet.
    """
    staff = get_staff_profile(account)
    if staff is None:
        return TeachingAssignment.objects.none()
    return TeachingAssignment.objects.filter(staff=staff).select_related("class_section", "subject")


def can_mark(account, class_section, subject):
    """
    Checks if a user is permitted to mark attendance for a class and subject.

    Rules:
      - Admin: Always allowed for any class and subject.
      - Teacher: Allowed ONLY if assigned to that specific class and subject.
      - Students: Never allowed.

    Parameters:
      account (UserAccount): The logged-in user.
      class_section (ClassSection): Target class.
      subject (Subject): Target subject.

    Returns:
      bool: True if allowed to mark, False otherwise.
    """
    if account.role == UserAccount.ADMIN:
        return True

    if account.role == UserAccount.STAFF:
        assignments = get_assignments(account)
        return assignments.filter(class_section=class_section, subject=subject).exists()

    return False


def scoped_students(account):
    """
    Returns the students that the logged-in user is allowed to view in the directory.

    Rules:
      - Admin: Sees all students across all departments.
      - Teacher: Sees only students belonging to classes assigned to them.

    Parameters:
      account (UserAccount): The user viewing the directory.

    Returns:
      QuerySet of Student objects.
    """
    base_query = Student.objects.select_related("department", "class_section", "account")

    if account.role == UserAccount.ADMIN:
        return base_query

    # Teacher: find IDs of classes assigned to this teacher
    teacher_assignments = get_assignments(account)
    assigned_class_ids = teacher_assignments.values_list("class_section_id", flat=True)

    return base_query.filter(class_section_id__in=list(assigned_class_ids))


def scoped_attendance(account):
    """
    Returns the attendance records that the logged-in user is allowed to view.

    Rules:
      - Admin: Can view all attendance records across the institution.
      - Student: Can view ONLY their own attendance records.
      - Teacher: Can view ONLY records for class and subject pairs assigned to them.

    Parameters:
      account (UserAccount): The current user.

    Returns:
      QuerySet of Attendance objects.
    """
    base_query = Attendance.objects.select_related("student", "subject", "class_section", "marked_by")

    # Rule 1: Admin sees everything
    if account.role == UserAccount.ADMIN:
        return base_query

    # Rule 2: Student sees only their own records
    if account.role == UserAccount.STUDENT:
        return base_query.filter(student__account=account)

    # Rule 3: Teacher sees only records matching their assigned classes and subjects
    assignments = get_assignments(account)
    filter_condition = Q()
    for item in assignments:
        filter_condition |= Q(student__class_section=item.class_section, subject=item.subject)

    if not filter_condition:
        return base_query.none()

    return base_query.filter(filter_condition)


# ============================================================================
# 3. Attendance Calculation and Summary Helpers
# ============================================================================

def calculate_percentage(present, total):
    """
    Calculates attendance percentage rounded to one decimal place.

    Formula:
      (present_count / total_classes) * 100

    Parameters:
      present (int): Number of lectures attended.
      total (int): Total number of lectures conducted.

    Returns:
      float: Attendance percentage (0.0 if total is 0).
    """
    if total == 0:
        return 0.0
    return round((present * 100.0) / total, 1)


def make_row(label, sublabel, present, absent):
    """
    Builds a summary dictionary representing one row in report tables or charts.

    Parameters:
      label (str): Primary display label (e.g. Student name or Subject name).
      sublabel (str): Secondary detail (e.g. Roll number or Subject code).
      present (int): Total classes present.
      absent (int): Total classes absent.

    Returns:
      dict: Formatted row dictionary with total, percentage, and low-attendance flag.
    """
    total = present + absent
    percentage = calculate_percentage(present, total)
    low_limit = getattr(settings, "LOW_ATTENDANCE_LIMIT", 75)
    is_low = (total > 0) and (percentage < low_limit)

    return {
        "label": label,
        "sublabel": sublabel,
        "present": present,
        "absent": absent,
        "total": total,
        "percentage": percentage,
        "is_low": is_low,
    }


def summarize(records, group_by):
    """
    Aggregates attendance records by student, subject, class, or staff member.

    Parameters:
      records: QuerySet of Attendance records.
      group_by (str): One of 'student', 'subject', 'class', or 'staff'.

    Returns:
      list: Sorted list of summary row dictionaries (see make_row).
    """
    # Pre-fetch staff names for quick lookup when grouping by staff
    staff_names = {s.account_id: s.full_name for s in Staff.objects.all()}
    
    # Dictionary to aggregate counts: key -> {'label': ..., 'sublabel': ..., 'present': 0, 'absent': 0}
    groups = {}

    for record in records:
        # Determine grouping key and labels based on group_by parameter
        if group_by == "student":
            key = record.student_id
            label = record.student.full_name
            sublabel = record.student.roll_number

        elif group_by == "subject":
            key = record.subject_id
            label = record.subject.name
            sublabel = record.subject.code

        elif group_by == "class":
            key = record.class_section_id
            label = record.class_section.name if record.class_section else "No class"
            sublabel = ""

        else:  # 'staff' (who marked the attendance)
            key = record.marked_by_id
            if record.marked_by is None:
                label = "Unknown"
            elif record.marked_by_id in staff_names:
                label = staff_names[record.marked_by_id]
            else:
                label = f"Admin ({record.marked_by.username})"
            sublabel = ""

        # Initialize group data if this is the first record for this key
        if key not in groups:
            groups[key] = {
                "label": label,
                "sublabel": sublabel,
                "present": 0,
                "absent": 0,
            }

        # Increment present or absent count
        if record.status == Attendance.PRESENT:
            groups[key]["present"] += 1
        else:
            groups[key]["absent"] += 1

    # Convert the aggregated groups into summary row dictionaries
    summary_rows = []
    for item in groups.values():
        row = make_row(
            label=item["label"],
            sublabel=item["sublabel"],
            present=item["present"],
            absent=item["absent"]
        )
        summary_rows.append(row)

    # Sort rows alphabetically by label
    summary_rows.sort(key=lambda r: r["label"])
    return summary_rows


def subject_summary_for_student(student, records=None):
    """
    Calculates subject-by-subject attendance totals for a single student.

    Parameters:
      student (Student): The target student object.
      records (QuerySet, optional): Pre-filtered attendance records.

    Returns:
      list: Summary row dictionaries grouped by subject.
    """
    if records is None:
        records = Attendance.objects.filter(student=student)
    records = records.select_related("subject")
    return summarize(records, group_by="subject")


# ============================================================================
# 4. Input Parsing and Query Filter Helpers
# ============================================================================

def parse_strict_date(text):
    """
    Parses a date string in strict 'YYYY-MM-DD' format.

    Parameters:
      text (str): The date string from a web form or CSV.

    Returns:
      datetime.date: The parsed date, or None if invalid or empty.
    """
    if not text:
        return None
    try:
        return datetime.strptime(text.strip(), "%Y-%m-%d").date()
    except (ValueError, AttributeError):
        return None


def apply_filters(records, data):
    """
    Applies search and filter conditions to an Attendance QuerySet.

    Parameters:
      records (QuerySet): The attendance records to filter.
      data (dict): Cleaned data dictionary from ReportFilterForm.

    Returns:
      QuerySet: The filtered attendance records.
    """
    # Filter by specific class
    if data.get("class_section"):
        records = records.filter(student__class_section=data["class_section"])

    # Filter by specific subject
    if data.get("subject"):
        records = records.filter(subject=data["subject"])

    # Filter by start date
    if data.get("date_from"):
        records = records.filter(date__gte=data["date_from"])

    # Filter by end date
    if data.get("date_to"):
        records = records.filter(date__lte=data["date_to"])

    # Search by student name or roll number
    if data.get("search"):
        query_text = data["search"].strip()
        records = records.filter(
            Q(student__full_name__icontains=query_text) |
            Q(student__roll_number__icontains=query_text)
        )

    return records


def find_by_id(model, value):
    """
    Safely retrieves a single model instance by its primary key ID.
    Prevents ValueError or TypeError from crashing the view when query params are invalid.

    Parameters:
      model: The Django model class (e.g. ClassSection, Subject).
      value: The ID value received from request parameters (str or int).

    Returns:
      Model instance if found, or None if invalid or non-existent.
    """
    if not value:
        return None
    try:
        return model.objects.filter(pk=int(value)).first()
    except (TypeError, ValueError):
        return None
