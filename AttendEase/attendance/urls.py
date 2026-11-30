"""
urls.py (Application Level) - URL Routing for AttendEase 'attendance' App.

Project: AttendEase – Student Attendance System
Student: Rachin Manoj Singh (MCA - Sem I)

What is urls.py?
  This file maps incoming URL paths requested by the browser to specific view
  functions in the application.

Security Note:
  Every view connected below is protected by role-based server-side decorators
  (@login_required, @admin_required, @admin_or_staff_required, @student_required).
"""

from django.urls import path
from . import (
    views_profile,
    views_setup,
    views_attendance,
    views_reports,
    views_csv,
    views_student,
)

urlpatterns = [
    # -------------------------------------------------------------------------
    # 1. Main Dashboard (Profile) - Accessible to All Logged-in Roles
    # -------------------------------------------------------------------------
    path("", views_profile.profile, name="profile"),

    # -------------------------------------------------------------------------
    # 2. Student Directory & Management (Module 4.2)
    # -------------------------------------------------------------------------
    path("students/", views_profile.student_list, name="student_list"),
    path("students/add/", views_profile.student_create, name="student_create"),
    path("students/<int:pk>/edit/", views_profile.student_edit, name="student_edit"),

    # -------------------------------------------------------------------------
    # 3. Staff / Teacher Directory & Management (Module 4.2 - Admin Only)
    # -------------------------------------------------------------------------
    path("staff/", views_profile.staff_list, name="staff_list"),
    path("staff/add/", views_profile.staff_create, name="staff_create"),
    path("staff/<int:pk>/edit/", views_profile.staff_edit, name="staff_edit"),

    # -------------------------------------------------------------------------
    # 4. Academic Structure Setup (Module 4.3 - Admin Only)
    #    item can be: 'departments', 'terms', 'classes', 'subjects', 'assignments'
    # -------------------------------------------------------------------------
    path("setup/<str:item>/", views_setup.setup_list, name="setup_list"),
    path("setup/<str:item>/add/", views_setup.setup_create, name="setup_create"),
    path("setup/<str:item>/<int:pk>/edit/", views_setup.setup_edit, name="setup_edit"),
    path("setup/<str:item>/<int:pk>/delete/", views_setup.setup_delete, name="setup_delete"),

    # -------------------------------------------------------------------------
    # 5. Attendance Recording & Reports (Modules 4.4 and 4.5)
    # -------------------------------------------------------------------------
    path("attendance/mark/", views_attendance.mark_attendance, name="mark_attendance"),
    path("reports/", views_reports.reports, name="reports"),
    path("reports/chart.png", views_reports.report_chart, name="report_chart"),

    # -------------------------------------------------------------------------
    # 6. CSV Import and Export (Module 4.6)
    # -------------------------------------------------------------------------
    path("import-export/", views_csv.import_export, name="import_export"),
    path("import-export/template/<str:kind>/", views_csv.download_template, name="download_template"),
    path("export/attendance/", views_csv.export_attendance, name="export_attendance"),
    path("export/directory/<str:kind>/", views_csv.export_directory, name="export_directory"),
    path("export/my-summary/", views_csv.export_my_summary, name="export_my_summary"),

    # -------------------------------------------------------------------------
    # 7. Student Self-View of Attendance (Module 4.4 - Students Only)
    # -------------------------------------------------------------------------
    path("my-attendance/", views_student.my_attendance, name="my_attendance"),

    # -------------------------------------------------------------------------
    # 8. Audit Log Viewer (Module 4.7 - Admin Only)
    # -------------------------------------------------------------------------
    path("audit-log/", views_setup.audit_log, name="audit_log"),
]
