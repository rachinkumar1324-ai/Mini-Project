"""
views_csv.py - CSV Import and Export Views (Module 4.6 of Synopsis).

Project: AttendEase – Student Attendance System
Student: Rachin Manoj Singh (MCA - Sem I)

This module handles:
  1. Validated CSV Import:
     - Admin can import Attendance, Students, and Staff.
     - Teachers can import Attendance only if TEACHER_CAN_IMPORT=True and only
       for their assigned classes/subjects.
     - All rows are validated first (columns, date formats, valid IDs, no duplicates).
       If ANY row contains an error, the entire import is rolled back (nothing saved).
  2. Filtered CSV Export:
     - Attendance records (filtered by class, subject, date range).
     - Student and Staff directories (Admin only).
     - Student self-export of their own summary (if STUDENT_CAN_EXPORT=True).
  3. Downloadable CSV Templates with sample header and data rows.
"""

import csv
import io
from django.conf import settings
from django.contrib import messages
from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.db import transaction
from django.http import Http404, HttpResponse
from django.shortcuts import redirect, render
from django.utils import timezone
from .decorators import admin_or_staff_required, student_required, current_account
from .forms import ReportFilterForm
from .helpers import (
    apply_filters,
    check_password_rules,
    create_account,
    get_assignments,
    get_student_profile,
    log_action,
    parse_strict_date,
    scoped_attendance,
    summarize,
)
from .models import (
    Attendance,
    ClassSection,
    Department,
    Staff,
    Student,
    Subject,
    UserAccount,
)

# Limits on uploaded files
MAX_FILE_SIZE = 2 * 1024 * 1024  # Maximum 2 MB file size
MAX_ROWS = 5000                   # Maximum 5000 rows per file
MAX_ERRORS_SHOWN = 25             # Show at most 25 errors on the screen

# Required and optional columns expected in CSV files
IMPORT_TYPES = {
    "attendance": {
        "label": "Attendance",
        "required": ["roll_number", "subject_code", "date", "status"],
        "optional": [],
    },
    "students": {
        "label": "Students",
        "required": ["roll_number", "full_name", "username", "password"],
        "optional": ["email", "phone", "department_code", "class_name"],
    },
    "staff": {
        "label": "Staff (teachers)",
        "required": ["employee_id", "full_name", "username", "password"],
        "optional": ["email", "phone", "department_code"],
    },
}

# Example rows provided in downloaded templates
TEMPLATE_EXAMPLES = {
    "attendance": [
        ["MCA001", "PY101", "2026-10-18", "P"],
        ["MCA002", "PY101", "2026-10-18", "A"],
    ],
    "students": [
        ["MCA001", "Asha Patil", "asha01", "Pass@1234", "asha@example.com", "9999900001", "MCA", "MCA-I Div A"],
    ],
    "staff": [
        ["EMP001", "Prof. Meera Rao", "rao01", "Pass@1234", "rao@example.com", "9999900002", "MCA"],
    ],
}


# ============================================================================
# 1. Low-Level CSV Helpers
# ============================================================================

def csv_response(filename):
    """
    Creates an HTTP response configured for downloading a CSV file.

    Parameters:
      filename (str): The name for the downloaded file (e.g. 'attendance.csv').

    Returns:
      tuple: (HttpResponse, csv.writer)
    """
    response = HttpResponse(content_type="text/csv; charset=utf-8")
    response["Content-Disposition"] = f'attachment; filename="{filename}"'
    # Write UTF-8 Byte-Order Mark (BOM) so Microsoft Excel opens special characters correctly
    response.write("\ufeff")
    writer = csv.writer(response)
    return response, writer


def cell(row, column_name):
    """
    Safely extracts and trims a cell value from a CSV row dictionary.

    Parameters:
      row (dict): CSV row dictionary from csv.DictReader.
      column_name (str): Column name to read.

    Returns:
      str: Trimmed string value (or empty string if missing).
    """
    return (row.get(column_name) or "").strip()


def read_csv_rows(uploaded_file, required_columns):
    """
    Reads and parses an uploaded CSV file.

    Validations performed:
      - File extension must be '.csv'.
      - File size must not exceed 2 MB.
      - Required header columns must all be present.
      - File must contain at least one data row and at most MAX_ROWS.

    Parameters:
      uploaded_file: Django UploadedFile object from request.FILES.
      required_columns (list): Column header names required for this import type.

    Returns:
      tuple: (rows_list, error_message)
        - rows_list: List of tuples (line_number, row_dict).
        - error_message: String describing any failure (or empty string on success).
    """
    # Check 1: File extension
    if not uploaded_file.name.lower().endswith(".csv"):
        return [], "Please upload a .csv file."

    # Check 2: File size limit
    if uploaded_file.size > MAX_FILE_SIZE:
        return [], "The file is too large (maximum 2 MB)."

    try:
        # Decode the file bytes into UTF-8 text
        text_content = uploaded_file.read().decode("utf-8-sig")
        reader = csv.DictReader(io.StringIO(text_content))

        # Normalize column header names to lowercase trimmed text
        if reader.fieldnames:
            reader.fieldnames = [name.strip().lower() for name in reader.fieldnames]

        # Check 3: Verify all required columns are present in the header
        missing_columns = [col for col in required_columns if col not in (reader.fieldnames or [])]
        if missing_columns:
            return [], "Missing required column(s): " + ", ".join(missing_columns)

        # Enumerate rows starting from line 2 (line 1 is the header row)
        rows_list = [(line_num, row) for line_num, row in enumerate(reader, start=2)]

    except (UnicodeDecodeError, csv.Error):
        return [], "Could not read this file. Save it as a UTF-8 CSV and try again."

    # Check 4: Check if file is empty
    if not rows_list:
        return [], "The file has no data rows."

    # Check 5: Check row limit
    if len(rows_list) > MAX_ROWS:
        return [], f"Too many rows (maximum {MAX_ROWS})."

    return rows_list, ""


# ============================================================================
# 2. Validation and Database Saving Helpers
# ============================================================================

def validate_attendance(rows, account):
    """
    Validates attendance rows before saving them to the database.

    Checks for each row:
      1. Student exists by roll_number and is active.
      2. Subject exists by subject_code.
      3. Date is in valid 'YYYY-MM-DD' format and is not in the future.
      4. Status is one of P, A, Present, or Absent.
      5. If marked by a Teacher, verifies the class and subject are assigned to them.
      6. No duplicate entries within the same CSV file.

    Parameters:
      rows (list): List of (line_num, row_dict).
      account (UserAccount): The user performing the import.

    Returns:
      tuple: (errors_list, clean_rows_list)
    """
    errors = []
    clean_rows = []

    # Pre-fetch lookup dictionaries from database for speed
    students_by_roll = {s.roll_number: s for s in Student.objects.select_related("class_section")}
    subjects_by_code = {s.code: s for s in Subject.objects.all()}

    # Permitted (class_id, subject_id) pairs for teacher accounts
    allowed_assignments = {(a.class_section_id, a.subject_id) for a in get_assignments(account)}
    seen_in_file = set()
    today_date = timezone.localdate()

    for line_num, row in rows:
        roll = cell(row, "roll_number")
        code = cell(row, "subject_code")
        raw_status = cell(row, "status").upper()
        date_str = cell(row, "date")
        record_date = parse_strict_date(date_str)

        student = students_by_roll.get(roll)
        subject = subjects_by_code.get(code)

        # Validation: Student check
        if student is None:
            errors.append(f"Row {line_num}: unknown roll number '{roll}'.")
        elif not student.is_active:
            errors.append(f"Row {line_num}: student '{roll}' is deactivated.")

        # Validation: Subject check
        if subject is None:
            errors.append(f"Row {line_num}: unknown subject code '{code}'.")

        # Validation: Date check
        if record_date is None:
            errors.append(f"Row {line_num}: date '{date_str}' must be in YYYY-MM-DD format.")
        elif record_date > today_date:
            errors.append(f"Row {line_num}: date {record_date} is in the future.")

        # Validation: Status check
        if raw_status not in ("P", "A", "PRESENT", "ABSENT"):
            errors.append(f"Row {line_num}: status '{cell(row, 'status')}' must be P, A, Present or Absent.")

        # Validation: Teacher assignment check
        if student and subject and record_date and (account.role == UserAccount.STAFF):
            if (student.class_section_id, subject.pk) not in allowed_assignments:
                errors.append(f"Row {line_num}: you are not assigned to {student.class_section} / {code}.")

        # Validation: Duplicate row check within this upload
        if student and subject and record_date:
            key = (student.pk, subject.pk, record_date)
            if key in seen_in_file:
                errors.append(f"Row {line_num}: duplicate of an earlier row (same student, subject and date).")
            seen_in_file.add(key)

        # Standardize status to single-letter 'P' or 'A'
        final_status = "P" if raw_status in ("P", "PRESENT") else "A"
        clean_rows.append((student, subject, record_date, final_status))

    return errors, clean_rows


def save_attendance_rows(clean_rows, account):
    """
    Saves validated attendance records into the database within an atomic transaction.

    Synopsis Rule:
      Updates existing records if found; otherwise creates new records (no duplicates).

    Parameters:
      clean_rows (list): Validated tuples of (student, subject, record_date, status).
      account (UserAccount): Account of the user performing the import.

    Returns:
      tuple: (created_count, updated_count)
    """
    created_count = 0
    updated_count = 0

    # Use atomic transaction: if an error occurs, nothing is saved to the database
    with transaction.atomic():
        for student, subject, record_date, status in clean_rows:
            record, is_created = Attendance.objects.update_or_create(
                student=student,
                subject=subject,
                date=record_date,
                defaults={
                    "status": status,
                    "class_section": student.class_section,
                    "marked_by": account,
                }
            )
            if is_created:
                created_count += 1
            else:
                updated_count += 1

    return created_count, updated_count


def check_person_row(line_num, row, errors, seen_ids, seen_usernames, id_column, id_exists_func):
    """
    Validates common person fields shared between Students and Faculty rows.

    Checks:
      - Unique identifier (roll_number or employee_id).
      - Full name is not empty.
      - Username is not empty and not already taken.
      - Password conforms to length requirements.
      - Email is in valid format (if provided).
      - Department code exists in database (if provided).

    Returns:
      Department object if department_code was provided, otherwise None.
    """
    person_id = cell(row, id_column)
    username = cell(row, "username")

    # Check ID
    if not person_id:
        errors.append(f"Row {line_num}: {id_column} is empty.")
    elif person_id in seen_ids or id_exists_func(person_id):
        errors.append(f"Row {line_num}: {id_column} '{person_id}' already exists.")
    seen_ids.add(person_id)

    # Check Full Name
    if not cell(row, "full_name"):
        errors.append(f"Row {line_num}: full_name is empty.")

    # Check Username
    if not username:
        errors.append(f"Row {line_num}: username is empty.")
    elif username in seen_usernames or UserAccount.objects.filter(username=username).exists():
        errors.append(f"Row {line_num}: username '{username}' is already taken.")
    seen_usernames.add(username)

    # Check Password length
    password_error = check_password_rules(cell(row, "password"))
    if password_error:
        errors.append(f"Row {line_num}: {password_error}")

    # Check Email format
    email_text = cell(row, "email")
    if email_text:
        try:
            validate_email(email_text)
        except ValidationError:
            errors.append(f"Row {line_num}: email '{email_text}' is not valid.")

    # Check Department code
    department = None
    dept_code = cell(row, "department_code")
    if dept_code:
        department = Department.objects.filter(code=dept_code).first()
        if department is None:
            errors.append(f"Row {line_num}: unknown department_code '{dept_code}'.")

    return department


def validate_students(rows):
    """
    Validates CSV rows for importing new students.
    """
    errors = []
    clean_rows = []
    seen_ids = set()
    seen_usernames = set()

    for line_num, row in rows:
        department = check_person_row(
            line_num=line_num,
            row=row,
            errors=errors,
            seen_ids=seen_ids,
            seen_usernames=seen_usernames,
            id_column="roll_number",
            id_exists_func=lambda val: Student.objects.filter(roll_number=val).exists()
        )

        class_section = None
        class_name = cell(row, "class_name")
        if class_name:
            class_section = ClassSection.objects.filter(name=class_name).first()
            if class_section is None:
                errors.append(f"Row {line_num}: unknown class_name '{class_name}'.")

        clean_rows.append((row, department, class_section))

    return errors, clean_rows


def validate_staff(rows):
    """
    Validates CSV rows for importing new teachers / staff members.
    """
    errors = []
    clean_rows = []
    seen_ids = set()
    seen_usernames = set()

    for line_num, row in rows:
        department = check_person_row(
            line_num=line_num,
            row=row,
            errors=errors,
            seen_ids=seen_ids,
            seen_usernames=seen_usernames,
            id_column="employee_id",
            id_exists_func=lambda val: Staff.objects.filter(employee_id=val).exists()
        )
        clean_rows.append((row, department, None))

    return errors, clean_rows


def save_people(clean_rows, role):
    """
    Creates UserAccount and associated Student or Staff profiles from validated rows.

    Parameters:
      clean_rows (list): Validated row data tuples.
      role (str): UserAccount.STUDENT or UserAccount.STAFF.

    Returns:
      int: Count of profiles created.
    """
    with transaction.atomic():
        for row, department, class_section in clean_rows:
            account = create_account(
                username=cell(row, "username"),
                password=cell(row, "password"),
                role=role
            )
            if role == UserAccount.STUDENT:
                Student.objects.create(
                    account=account,
                    roll_number=cell(row, "roll_number"),
                    full_name=cell(row, "full_name"),
                    email=cell(row, "email"),
                    phone=cell(row, "phone"),
                    department=department,
                    class_section=class_section,
                )
            else:
                Staff.objects.create(
                    account=account,
                    employee_id=cell(row, "employee_id"),
                    full_name=cell(row, "full_name"),
                    email=cell(row, "email"),
                    phone=cell(row, "phone"),
                    department=department,
                )
    return len(clean_rows)


# ============================================================================
# 3. CSV Import View
# ============================================================================

def allowed_import_types(account):
    """
    Returns the list of import categories allowed for this user account.
      - Admin: ['attendance', 'students', 'staff']
      - Teacher: ['attendance'] if TEACHER_CAN_IMPORT=True in settings.py
      - Students: None
    """
    if account.role == UserAccount.ADMIN:
        return ["attendance", "students", "staff"]
    if getattr(settings, "TEACHER_CAN_IMPORT", True):
        return ["attendance"]
    return []


@admin_or_staff_required
def import_export(request):
    """
    Renders the Import/Export management screen (GET) and processes CSV uploads (POST).
    """
    account = current_account(request)
    allowed_types = allowed_import_types(account)
    import_errors = []

    if request.method == "POST":
        import_type = request.POST.get("import_type", "")
        uploaded_file = request.FILES.get("csv_file")

        # Verify user permission for the selected import type
        if import_type not in allowed_types:
            messages.error(request, "You are not allowed to import this kind of data.")
        elif uploaded_file is None:
            messages.error(request, "Please choose a CSV file.")
        else:
            required_cols = IMPORT_TYPES[import_type]["required"]
            rows, file_error = read_csv_rows(uploaded_file, required_cols)

            if file_error:
                messages.error(request, file_error)
            else:
                # Step 1: Run validation on all rows
                if import_type == "attendance":
                    import_errors, clean_rows = validate_attendance(rows, account)
                elif import_type == "students":
                    import_errors, clean_rows = validate_students(rows)
                else:
                    import_errors, clean_rows = validate_staff(rows)

                # Step 2: If errors were found, cancel the import and display errors
                if import_errors:
                    messages.error(
                        request,
                        f"Import cancelled: {len(import_errors)} problem(s) found. "
                        "Nothing was saved. Fix the file and try again."
                    )
                else:
                    # Step 3: All rows valid -> save records
                    if import_type == "attendance":
                        created_count, updated_count = save_attendance_rows(clean_rows, account)
                        result_msg = f"{created_count} new and {updated_count} updated attendance record(s)"
                    elif import_type == "students":
                        saved_count = save_people(clean_rows, UserAccount.STUDENT)
                        result_msg = f"{saved_count} student(s) created"
                    else:
                        saved_count = save_people(clean_rows, UserAccount.STAFF)
                        result_msg = f"{saved_count} staff member(s) created"

                    # Log import action in audit trail
                    log_action(account, "IMPORT", f"{import_type} CSV '{uploaded_file.name}': {result_msg}")
                    messages.success(request, f"Import complete: {result_msg}.")
                    return redirect("import_export")

    context = {
        "is_admin": (account.role == UserAccount.ADMIN),
        "import_choices": [(k, IMPORT_TYPES[k]["label"]) for k in allowed_types],
        "import_info": [(k, IMPORT_TYPES[k]) for k in allowed_types],
        "import_errors": import_errors[:MAX_ERRORS_SHOWN],
        "more_errors": max(0, len(import_errors) - MAX_ERRORS_SHOWN),
    }
    return render(request, "attendance/import_export.html", context)


@admin_or_staff_required
def download_template(request, kind):
    """
    Downloads an example CSV template file with the required headers and sample rows.
    """
    account = current_account(request)
    if kind not in IMPORT_TYPES:
        raise Http404("Unknown template")

    if kind not in allowed_import_types(account):
        messages.error(request, "You are not allowed to use this template.")
        return redirect("import_export")

    response, writer = csv_response(f"{kind}_template.csv")
    # Write header columns
    all_columns = IMPORT_TYPES[kind]["required"] + IMPORT_TYPES[kind]["optional"]
    writer.writerow(all_columns)

    # Write sample rows
    for sample_row in TEMPLATE_EXAMPLES[kind]:
        writer.writerow(sample_row)

    return response


# ============================================================================
# 4. CSV Export Views
# ============================================================================

@admin_or_staff_required
def export_attendance(request):
    """
    Exports filtered attendance records to a downloadable CSV file.
    Teachers only export records for classes and subjects assigned to them.
    """
    account = current_account(request)
    records = scoped_attendance(account)
    form = ReportFilterForm(request.GET or None, account=account)

    if form.is_bound:
        if form.is_valid():
            records = apply_filters(records, form.cleaned_data)
        else:
            records = records.none()

    response, writer = csv_response("attendance_report.csv")
    writer.writerow(["Roll Number", "Student Name", "Class", "Subject Code", "Subject", "Date", "Status"])

    record_count = 0
    for rec in records:
        writer.writerow([
            rec.student.roll_number,
            rec.student.full_name,
            rec.class_section.name if rec.class_section else "",
            rec.subject.code,
            rec.subject.name,
            rec.date.isoformat(),
            rec.get_status_display()
        ])
        record_count += 1

    log_action(account, "EXPORT", f"Attendance CSV exported ({record_count} records)")
    return response


@admin_or_staff_required
def export_directory(request, kind):
    """
    Admin Only: Exports the Student or Staff directory to CSV.
    """
    account = current_account(request)
    if account.role != UserAccount.ADMIN:
        messages.error(request, "Only the admin can export the directory.")
        return redirect("profile")

    if kind == "students":
        response, writer = csv_response("students.csv")
        writer.writerow(["Roll Number", "Full Name", "Email", "Phone", "Department", "Class", "Active"])
        for s in Student.objects.select_related("department", "class_section"):
            writer.writerow([
                s.roll_number,
                s.full_name,
                s.email,
                s.phone,
                s.department.code if s.department else "",
                s.class_section.name if s.class_section else "",
                "Yes" if s.is_active else "No"
            ])
    elif kind == "staff":
        response, writer = csv_response("staff.csv")
        writer.writerow(["Employee ID", "Full Name", "Email", "Phone", "Department", "Active"])
        for s in Staff.objects.select_related("department"):
            writer.writerow([
                s.employee_id,
                s.full_name,
                s.email,
                s.phone,
                s.department.code if s.department else "",
                "Yes" if s.is_active else "No"
            ])
    else:
        raise Http404("Unknown export")

    log_action(account, "EXPORT", f"{kind} directory exported")
    return response


@student_required
def export_my_summary(request):
    """
    Student View: Allows a student to download their personal subject-wise attendance summary.
    Controlled by the STUDENT_CAN_EXPORT setting.
    """
    account = current_account(request)
    student = get_student_profile(account)

    if not getattr(settings, "STUDENT_CAN_EXPORT", True) or (student is None):
        messages.error(request, "Exporting is not available for your account.")
        return redirect("profile")

    records = Attendance.objects.filter(student=student).select_related("subject")
    response, writer = csv_response("my_attendance_summary.csv")
    writer.writerow(["Subject Code", "Subject", "Present", "Absent", "Total", "Percentage"])

    for row in summarize(records, group_by="subject"):
        writer.writerow([
            row["sublabel"],
            row["label"],
            row["present"],
            row["absent"],
            row["total"],
            row["percentage"]
        ])

    log_action(account, "EXPORT", "Own attendance summary exported")
    return response
