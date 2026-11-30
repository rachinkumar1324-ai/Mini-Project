"""
views_profile.py - User Dashboard and Profile Management Views.

Project: AttendEase – Student Attendance System
Student: Rachin Manoj Singh (MCA - Sem I)

This module handles:
  1. Role-based Dashboard (Admin, Teacher, and Student views).
  2. Student Directory and Management (Admin creates/edits students; Teachers view).
  3. Staff Directory and Management (Admin creates/edits faculty members).
"""

from django.contrib import messages
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from .decorators import (
    login_required,
    admin_required,
    admin_or_staff_required,
    current_account,
)
from .forms import StudentForm, StaffForm
from .helpers import (
    log_action,
    save_profile_with_account,
    scoped_students,
    get_assignments,
    get_staff_profile,
    get_student_profile,
    calculate_percentage,
    subject_summary_for_student,
)
from .models import (
    Attendance,
    Student,
    Staff,
    Subject,
    ClassSection,
    Department,
    UserAccount,
)


# ============================================================================
# 1. Main Dashboard Views
# ============================================================================

@login_required
def profile(request):
    """
    Main home page after a user signs in.
    
    Acts as a traffic controller:
      - Admin users are directed to the Admin Dashboard.
      - Staff / Teacher users are directed to the Staff Dashboard.
      - Student users are directed to the Student Dashboard.
    """
    account = current_account(request)

    if account.role == UserAccount.ADMIN:
        return admin_profile(request, account)

    if account.role == UserAccount.STAFF:
        return staff_profile(request, account)

    return student_profile(request, account)


def admin_profile(request, account):
    """
    Renders the University Administrator Dashboard.

    Displays institution-wide statistics:
      - Total active students and faculty members.
      - Total classes, subjects, and departments.
      - Today's attendance summary (present vs. absent counts).
      - Recent attendance activity feed.
    """
    today_date = timezone.localdate()
    today_records = Attendance.objects.filter(date=today_date)

    context = {
        "role": "admin",
        "total_students": Student.objects.filter(is_active=True).count(),
        "total_staff": Staff.objects.filter(is_active=True).count(),
        "total_classes": ClassSection.objects.count(),
        "total_subjects": Subject.objects.count(),
        "total_departments": Department.objects.count(),
        "today_present": today_records.filter(status=Attendance.PRESENT).count(),
        "today_absent": today_records.filter(status=Attendance.ABSENT).count(),
        "recent": Attendance.objects.select_related("student", "subject")[:8],
    }
    return render(request, "attendance/profile.html", context)


def staff_profile(request, account):
    """
    Renders the Teacher Dashboard.

    Displays:
      - The teacher's personal details and department.
      - The classes and subjects assigned to this teacher.
      - The number of active students enrolled in each assigned class.
    """
    staff = get_staff_profile(account)
    teacher_assignments = []

    # Get list of classes and subjects assigned to this teacher
    for assignment in get_assignments(account):
        # Count active students in the assigned class
        student_count = Student.objects.filter(
            class_section=assignment.class_section,
            is_active=True
        ).count()

        teacher_assignments.append({
            "item": assignment,
            "student_count": student_count,
        })

    context = {
        "role": "staff",
        "staff": staff,
        "assignments": teacher_assignments,
    }
    return render(request, "attendance/profile.html", context)


def student_profile(request, account):
    """
    Renders the Student Dashboard.

    Displays:
      - The student's personal profile (read-only).
      - Overall attendance percentage and totals (present vs. absent).
      - Subject-wise breakdown showing attendance status in each subject.
    """
    student = get_student_profile(account)
    if student is None:
        return render(request, "attendance/profile.html", {"role": "student", "student": None})

    # Fetch all attendance records for this student
    records = Attendance.objects.filter(student=student)
    total_classes = records.count()
    present_classes = records.filter(status=Attendance.PRESENT).count()
    absent_classes = total_classes - present_classes
    attendance_percentage = calculate_percentage(present_classes, total_classes)

    context = {
        "role": "student",
        "student": student,
        "total": total_classes,
        "present": present_classes,
        "absent": absent_classes,
        "percentage": attendance_percentage,
        "subject_stats": subject_summary_for_student(student),
    }
    return render(request, "attendance/profile.html", context)


# ============================================================================
# 2. Student Directory and Management Views
# ============================================================================

@admin_or_staff_required
def student_list(request):
    """
    Displays the Student Directory with an optional search filter.

    Access Control:
      - Admin: Can view all students in the university.
      - Teacher: Can view only students in classes assigned to them.
    """
    account = current_account(request)
    search_query = request.GET.get("q", "").strip()

    # Get permitted students based on user's role
    students = scoped_students(account)

    # Apply search filter if query text is entered
    if search_query:
        students = students.filter(
            Q(full_name__icontains=search_query) |
            Q(roll_number__icontains=search_query)
        )

    context = {
        "students": students,
        "q": search_query,
        "is_admin": (account.role == UserAccount.ADMIN),
    }
    return render(request, "attendance/student_list.html", context)


@admin_required
def student_create(request):
    """
    Admin View: Add a new student.
    
    Creates both the Student profile and their login UserAccount (role='student').
    """
    form = StudentForm(request.POST or None)

    if form.is_valid():
        student = form.save(commit=False)
        # Create student profile and user account
        action_desc = save_profile_with_account(form, student, UserAccount.STUDENT)
        # Log action in audit trail
        log_action(current_account(request), "ACCOUNT", f"Student {student.roll_number} {action_desc}")
        messages.success(request, "Student added successfully.")
        return redirect("student_list")

    return render(request, "attendance/form.html", {
        "form": form,
        "title": "Add student",
        "cancel_url": "student_list",
    })


@admin_required
def student_edit(request, pk):
    """
    Admin View: Edit an existing student profile.
    
    Allows updating contact details, class division, active status, or resetting password.
    """
    student = get_object_or_404(Student, pk=pk)
    form = StudentForm(request.POST or None, instance=student)

    if form.is_valid():
        student = form.save(commit=False)
        action_desc = save_profile_with_account(form, student, UserAccount.STUDENT)
        log_action(current_account(request), "ACCOUNT", f"Student {student.roll_number} {action_desc}")
        messages.success(request, "Student updated successfully.")
        return redirect("student_list")

    return render(request, "attendance/form.html", {
        "form": form,
        "title": "Edit student",
        "cancel_url": "student_list",
    })


# ============================================================================
# 3. Staff (Faculty) Directory and Management Views - Admin Only
# ============================================================================

@admin_required
def staff_list(request):
    """
    Admin View: Displays the list of all teachers / faculty members.
    Includes search by name or employee ID.
    """
    search_query = request.GET.get("q", "").strip()
    staff_members = Staff.objects.select_related("department", "account")

    if search_query:
        staff_members = staff_members.filter(
            Q(full_name__icontains=search_query) |
            Q(employee_id__icontains=search_query)
        )

    context = {
        "staff_members": staff_members,
        "q": search_query,
    }
    return render(request, "attendance/staff_list.html", context)


@admin_required
def staff_create(request):
    """
    Admin View: Add a new teacher / faculty member.
    
    Creates both the Staff profile and their login UserAccount (role='staff').
    """
    form = StaffForm(request.POST or None)

    if form.is_valid():
        staff = form.save(commit=False)
        action_desc = save_profile_with_account(form, staff, UserAccount.STAFF)
        log_action(current_account(request), "ACCOUNT", f"Staff {staff.employee_id} {action_desc}")
        messages.success(request, "Staff member added successfully.")
        return redirect("staff_list")

    return render(request, "attendance/form.html", {
        "form": form,
        "title": "Add staff",
        "cancel_url": "staff_list",
    })


@admin_required
def staff_edit(request, pk):
    """
    Admin View: Edit an existing teacher's profile.
    
    Allows updating department, contact info, active status, or resetting password.
    """
    staff = get_object_or_404(Staff, pk=pk)
    form = StaffForm(request.POST or None, instance=staff)

    if form.is_valid():
        staff = form.save(commit=False)
        action_desc = save_profile_with_account(form, staff, UserAccount.STAFF)
        log_action(current_account(request), "ACCOUNT", f"Staff {staff.employee_id} {action_desc}")
        messages.success(request, "Staff member updated successfully.")
        return redirect("staff_list")

    return render(request, "attendance/form.html", {
        "form": form,
        "title": "Edit staff",
        "cancel_url": "staff_list",
    })
