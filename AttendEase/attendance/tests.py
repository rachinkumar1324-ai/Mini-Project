"""
tests.py - Automated Unit Tests for AttendEase.

Project: AttendEase – Student Attendance System
Student: Rachin Manoj Singh (MCA - Sem I, Sinhgad Institute of Management)
Guide: Prof. Balchandra Doddi

How to run tests:
  python manage.py test attendance

Why Automated Testing is Important:
  These tests verify that every requirement and security rule described in the
  project synopsis works properly and cannot be accidentally broken.
  Tests run against an isolated, temporary in-memory database, so existing data
  in db.sqlite3 is never touched or modified.
"""

from datetime import timedelta
from io import BytesIO, StringIO
from django.core.management import call_command
from django.test import TestCase, override_settings
from django.utils import timezone
from .models import (
    Attendance,
    AuditLog,
    Student,
    Subject,
    ClassSection,
    UserAccount,
)


class AttendEaseTests(TestCase):
    """
    Test suite covering:
      - Authentication & Session handling
      - Server-side role-based access control (Admin, Teacher, Student)
      - Attendance marking, duplicate prevention, and corrections
      - Filtered reports and visual chart generation
      - Validated CSV import and export workflows
    """

    def setUp(self):
        """
        Setup method executed automatically before EACH test method.
        Loads demo university data (Admin, 2 Teachers, 6 Students, 2 Classes, 3 Subjects).
        """
        call_command("load_demo_data", stdout=StringIO())
        self.today = timezone.localdate()
        self.class_a = ClassSection.objects.get(name="MCA-I Div A")
        self.class_b = ClassSection.objects.get(name="MCA-I Div B")
        self.python = Subject.objects.get(code="PY101")
        self.dbms = Subject.objects.get(code="DB102")

    def login(self, username, password):
        """
        Helper method to submit credentials to the login view via HTTP POST.
        """
        return self.client.post("/login/", {"username": username, "password": password})

    def csv_file(self, text, name="data.csv"):
        """
        Helper method to create an in-memory CSV file for file upload testing.
        """
        file = BytesIO(text.encode("utf-8"))
        file.name = name
        return file

    # =========================================================================
    # 1. Authentication Tests
    # =========================================================================

    def test_login_and_logout(self):
        """
        Test that valid credentials allow sign-in, invalid credentials show an error,
        and logging out clears the session.
        """
        # Test A: Wrong password fails
        response = self.login("admin", "wrong-password")
        self.assertContains(response, "Invalid username or password")

        # Test B: Correct password succeeds (HTTP 302 redirect to profile)
        response = self.login("admin", "Admin@1234")
        self.assertEqual(response.status_code, 302)

        # Test C: Logged-in session allows opening the home page (HTTP 200)
        self.assertEqual(self.client.get("/").status_code, 200)

        # Test D: Logout clears session and redirects to login page
        self.client.post("/logout/")
        self.assertEqual(self.client.get("/").status_code, 302)

    def test_deactivated_account_cannot_login(self):
        """
        Test that an account marked as is_active=False is rejected even with the correct password.
        """
        UserAccount.objects.filter(username="student1").update(is_active=False)
        response = self.login("student1", "Student@123")
        self.assertContains(response, "deactivated")

    # =========================================================================
    # 2. Server-Side Role-Based Access Control Tests
    # =========================================================================

    def test_every_role_opens_its_pages(self):
        """
        Test that each role (Admin, Teacher, Student) can successfully open their permitted pages.
        """
        pages = {
            "admin": [
                "/",
                "/students/",
                "/staff/",
                "/setup/departments/",
                "/setup/terms/",
                "/setup/classes/",
                "/setup/subjects/",
                "/setup/assignments/",
                "/attendance/mark/",
                "/reports/",
                "/import-export/",
                "/audit-log/",
                "/students/add/",
                "/staff/add/",
                "/setup/subjects/add/",
            ],
            "teacher1": [
                "/",
                "/students/",
                "/attendance/mark/",
                "/reports/",
                "/import-export/",
            ],
            "student1": [
                "/",
                "/my-attendance/",
            ],
        }
        passwords = {
            "admin": "Admin@1234",
            "teacher1": "Teacher@123",
            "student1": "Student@123",
        }

        for username, urls in pages.items():
            self.client.post("/logout/")
            self.login(username, passwords[username])
            for url in urls:
                response = self.client.get(url)
                self.assertEqual(response.status_code, 200, f"Failed for {username} accessing {url}")

    def test_teacher_and_student_blocked_from_admin_pages(self):
        """
        Test that non-admin accounts (Teacher and Student) cannot access admin-only pages.
        The server-side decorator should redirect them (HTTP 302).
        """
        admin_only_urls = [
            "/students/add/",
            "/staff/",
            "/setup/subjects/",
            "/audit-log/",
            "/export/directory/students/",
        ]

        # Test teacher is blocked
        self.login("teacher1", "Teacher@123")
        for url in admin_only_urls:
            self.assertEqual(self.client.get(url).status_code, 302, url)

        # Test student is blocked
        self.client.post("/logout/")
        self.login("student1", "Student@123")
        all_restricted = admin_only_urls + [
            "/reports/",
            "/attendance/mark/",
            "/import-export/",
            "/export/attendance/",
        ]
        for url in all_restricted:
            self.assertEqual(self.client.get(url).status_code, 302, url)

    def test_student_cannot_open_student_only_page_as_teacher(self):
        """
        Test that teachers cannot open the student-specific '/my-attendance/' URL.
        """
        self.login("teacher1", "Teacher@123")
        response = self.client.get("/my-attendance/")
        self.assertEqual(response.status_code, 302)

    # =========================================================================
    # 3. Attendance Marking & Duplicate Prevention Tests
    # =========================================================================

    def test_teacher_can_mark_assigned_class_and_corrections_do_not_duplicate(self):
        """
        Test that a teacher can mark attendance for an assigned class,
        and submitting again updates the existing record rather than duplicating it.
        """
        self.login("teacher1", "Teacher@123")
        new_date = self.today - timedelta(days=30)
        students = Student.objects.filter(class_section=self.class_a)

        # Mark all students in Div A Present ('P')
        post_data = {
            "class_section": self.class_a.pk,
            "subject": self.python.pk,
            "date": str(new_date),
        }
        for s in students:
            post_data[f"status_{s.id}"] = "P"

        self.client.post("/attendance/mark/", post_data)
        # Should create exactly 3 records
        self.assertEqual(Attendance.objects.filter(subject=self.python, date=new_date).count(), 3)

        # Correct one student from Present ('P') to Absent ('A')
        first_student = students[0]
        post_data[f"status_{first_student.id}"] = "A"
        self.client.post("/attendance/mark/", post_data)

        # Record count should STILL be exactly 3 (no duplicate was created!)
        self.assertEqual(Attendance.objects.filter(subject=self.python, date=new_date).count(), 3)

        # Verify the student's status was updated to 'A'
        updated_rec = Attendance.objects.get(student=first_student, subject=self.python, date=new_date)
        self.assertEqual(updated_rec.status, "A")

        # Verify audit log recorded the action
        self.assertTrue(AuditLog.objects.filter(action="ATTENDANCE").exists())

    def test_teacher_cannot_mark_unassigned_class(self):
        """
        Test that teacher1 (who does NOT teach DBMS) cannot mark attendance for DBMS.
        """
        self.login("teacher1", "Teacher@123")
        new_date = self.today - timedelta(days=40)
        student = Student.objects.filter(class_section=self.class_a).first()

        response = self.client.post("/attendance/mark/", {
            "class_section": self.class_a.pk,
            "subject": self.dbms.pk,
            "date": str(new_date),
            f"status_{student.id}": "P"
        })
        self.assertContains(response, "not assigned")
        # Ensure nothing was saved
        self.assertFalse(Attendance.objects.filter(date=new_date).exists())

    def test_future_date_rejected(self):
        """
        Test that attendance cannot be recorded for future dates.
        """
        self.login("admin", "Admin@1234")
        student = Student.objects.filter(class_section=self.class_a).first()
        tomorrow_date = self.today + timedelta(days=1)

        self.client.post("/attendance/mark/", {
            "class_section": self.class_a.pk,
            "subject": self.python.pk,
            "date": str(tomorrow_date),
            f"status_{student.id}": "P"
        })
        # Ensure no attendance record was created for tomorrow
        self.assertFalse(Attendance.objects.filter(date=tomorrow_date).exists())

    # =========================================================================
    # 4. Reports & Visual Charts Tests
    # =========================================================================

    def test_teacher_report_is_limited_to_own_assignments(self):
        """
        Test that reports for teachers only show subjects and classes assigned to them.
        """
        self.login("teacher1", "Teacher@123")
        response = self.client.get("/reports/?report_type=subject")
        self.assertContains(response, "Python Programming")
        self.assertNotContains(response, "Database Management")

        # Admin sees all subjects
        self.client.post("/logout/")
        self.login("admin", "Admin@1234")
        response = self.client.get("/reports/?report_type=subject")
        self.assertContains(response, "Database Management")

    def test_report_types_and_chart(self):
        """
        Test that all report summary types work and that chart.png returns a valid PNG image.
        """
        self.login("admin", "Admin@1234")
        for summary_type in ["records", "student", "subject", "class", "staff"]:
            res = self.client.get(f"/reports/?report_type={summary_type}")
            self.assertEqual(res.status_code, 200)

        # Test chart generation
        chart_response = self.client.get("/reports/chart.png?report_type=student")
        self.assertEqual(chart_response["Content-Type"], "image/png")
        # PNG files always begin with the magic bytes \x89PNG
        self.assertTrue(chart_response.content.startswith(b"\x89PNG"))

    def test_teacher_cannot_use_staff_wise_report(self):
        """
        Test that the staff-wise institutional report is not accessible to teachers.
        """
        self.login("teacher1", "Teacher@123")
        response = self.client.get("/reports/?report_type=staff")
        self.assertNotContains(response, "Staff-wise summary")

    def test_student_sees_only_own_records(self):
        """
        Test that student1 can only view their own attendance records and not anyone else's.
        """
        self.login("student1", "Student@123")
        response = self.client.get("/my-attendance/")
        self.assertContains(response, "Asha Patil")

        total_student1_records = Attendance.objects.filter(student__roll_number="MCA001").count()
        self.assertEqual(response.context["total"], total_student1_records)

        for record in response.context["records"]:
            self.assertEqual(record.student.roll_number, "MCA001")

    def test_student_filter_by_subject_and_dates(self):
        """
        Test student filtering attendance by subject and date range.
        """
        self.login("student1", "Student@123")
        url = f"/my-attendance/?subject={self.python.pk}&date_from={self.today}&date_to={self.today}"
        response = self.client.get(url)
        self.assertEqual(response.context["total"], 1)

    # =========================================================================
    # 5. CSV Export Tests
    # =========================================================================

    def test_exports_respect_roles(self):
        """
        Test that teacher exports contain only their assigned subjects,
        and student export respects the STUDENT_CAN_EXPORT setting.
        """
        self.login("teacher1", "Teacher@123")
        csv_content = self.client.get("/export/attendance/").content.decode("utf-8")
        self.assertTrue(csv_content.startswith("\ufeffRoll Number"))
        self.assertIn("PY101", csv_content)
        self.assertNotIn("DB102", csv_content)

        # Test student export
        self.client.post("/logout/")
        self.login("student1", "Student@123")
        self.assertEqual(self.client.get("/export/my-summary/").status_code, 200)

        # Test disabling export feature
        with override_settings(STUDENT_CAN_EXPORT=False):
            self.assertEqual(self.client.get("/export/my-summary/").status_code, 302)

    # =========================================================================
    # 6. CSV Import Tests
    # =========================================================================

    def test_import_with_a_bad_row_saves_nothing(self):
        """
        Test atomic validation: if even one row in a CSV file contains errors,
        the entire import is cancelled and zero records are saved.
        """
        self.login("admin", "Admin@1234")
        test_date = str(self.today - timedelta(days=50))
        csv_text = (
            "roll_number,subject_code,date,status\n"
            f"MCA001,PY101,{test_date},P\n"
            f"INVALID_ROLL,PY101,{test_date},P\n"
            "MCA002,PY101,18/10/2026,P\n"
            f"MCA003,PY101,{test_date},UNKNOWN_STATUS\n"
            f"MCA001,PY101,{test_date},A\n"
        )
        response = self.client.post("/import-export/", {
            "import_type": "attendance",
            "csv_file": self.csv_file(csv_text)
        })
        self.assertContains(response, "unknown roll number")
        self.assertContains(response, "YYYY-MM-DD")
        self.assertContains(response, "must be P, A")
        self.assertContains(response, "duplicate")
        # Verify nothing was saved to database
        self.assertFalse(Attendance.objects.filter(date=test_date).exists())

    def test_import_missing_column(self):
        """
        Test that a CSV file missing required header columns is rejected.
        """
        self.login("admin", "Admin@1234")
        response = self.client.post("/import-export/", {
            "import_type": "attendance",
            "csv_file": self.csv_file("roll_number,date\nMCA001,2026-01-01\n")
        }, follow=True)
        self.assertContains(response, "Missing required column")

    def test_valid_attendance_import_and_update(self):
        """
        Test importing valid attendance records and updating existing records via CSV.
        """
        self.login("admin", "Admin@1234")
        test_date = str(self.today - timedelta(days=60))
        csv_header = "roll_number,subject_code,date,status\n"

        # Step A: Import 2 attendance records
        csv_content = csv_header + f"MCA001,PY101,{test_date},P\nMCA002,PY101,{test_date},Absent\n"
        self.client.post("/import-export/", {
            "import_type": "attendance",
            "csv_file": self.csv_file(csv_content)
        })
        self.assertEqual(Attendance.objects.filter(date=test_date).count(), 2)

        # Step B: Re-importing MCA001 with status 'A' updates the record instead of duplicating
        update_content = csv_header + f"MCA001,PY101,{test_date},A\n"
        self.client.post("/import-export/", {
            "import_type": "attendance",
            "csv_file": self.csv_file(update_content)
        })
        self.assertEqual(Attendance.objects.filter(date=test_date).count(), 2)
        self.assertEqual(
            Attendance.objects.get(student__roll_number="MCA001", date=test_date).status,
            "A"
        )
        self.assertTrue(AuditLog.objects.filter(action="IMPORT").exists())

    def test_teacher_import_only_for_assigned_classes_and_switch(self):
        """
        Test that a teacher can only import attendance for assigned classes/subjects,
        and cannot import students or staff.
        """
        self.login("teacher1", "Teacher@123")
        test_date = str(self.today - timedelta(days=70))
        csv_header = "roll_number,subject_code,date,status\n"

        # Unassigned subject (DB102) should be rejected
        unassigned_csv = csv_header + f"MCA001,DB102,{test_date},P\n"
        res = self.client.post("/import-export/", {
            "import_type": "attendance",
            "csv_file": self.csv_file(unassigned_csv)
        })
        self.assertContains(res, "not assigned")
        self.assertFalse(Attendance.objects.filter(date=test_date).exists())

        # Assigned subject (PY101) should succeed
        assigned_csv = csv_header + f"MCA001,PY101,{test_date},P\n"
        self.client.post("/import-export/", {
            "import_type": "attendance",
            "csv_file": self.csv_file(assigned_csv)
        })
        self.assertEqual(Attendance.objects.filter(date=test_date).count(), 1)

        # Disabling teacher import via settings
        with override_settings(TEACHER_CAN_IMPORT=False):
            res = self.client.post("/import-export/", {
                "import_type": "attendance",
                "csv_file": self.csv_file(csv_header + f"MCA002,PY101,{test_date},P\n")
            })
            self.assertContains(res, "not allowed")

        # Teachers may never import student profiles
        res = self.client.post("/import-export/", {
            "import_type": "students",
            "csv_file": self.csv_file("roll_number,full_name,username,password\n")
        })
        self.assertContains(res, "not allowed")

    def test_student_and_staff_import(self):
        """
        Test that the Admin can bulk-import students and teachers via CSV.
        """
        self.login("admin", "Admin@1234")

        # Import a new student
        student_csv = (
            "roll_number,full_name,username,password,class_name,department_code\n"
            "MCA100,New Student,new100,Secret@123,MCA-I Div A,MCA\n"
        )
        self.client.post("/import-export/", {
            "import_type": "students",
            "csv_file": self.csv_file(student_csv)
        })
        new_student = Student.objects.get(roll_number="MCA100")
        self.assertEqual(new_student.class_section, self.class_a)
        self.assertTrue(new_student.account.is_active)

        # Import a new faculty member
        staff_csv = (
            "employee_id,full_name,username,password\n"
            "EMP100,New Teacher,newt,Secret@123\n"
        )
        self.client.post("/import-export/", {
            "import_type": "staff",
            "csv_file": self.csv_file(staff_csv)
        })
        self.assertTrue(UserAccount.objects.filter(username="newt", role="staff").exists())

        # Attempting to re-import existing student roll number should show duplicate error
        res = self.client.post("/import-export/", {
            "import_type": "students",
            "csv_file": self.csv_file("roll_number,full_name,username,password\nMCA100,Again,another,Secret@123\n")
        })
        self.assertContains(res, "already exists")

        # Test that newly imported student login credentials work
        self.client.post("/logout/")
        self.assertEqual(self.login("new100", "Secret@123").status_code, 302)

    # =========================================================================
    # 7. Administrator Management and Academic Setup Tests
    # =========================================================================

    def test_admin_creates_student_and_deactivates(self):
        """
        Test that Admin can create a new student with a login, verify the student can
        sign in, and verify that deactivating the student blocks future sign-in attempts.
        """
        self.login("admin", "Admin@1234")
        self.client.post("/students/add/", {
            "username": "newkid",
            "password": "Kid@12345",
            "roll_number": "MCA200",
            "full_name": "New Kid",
            "class_section": self.class_a.pk,
            "is_active": "on",
        })
        student = Student.objects.get(roll_number="MCA200")
        self.assertEqual(student.account.role, "student")

        # Deactivate student by unchecking 'is_active' (omit from POST)
        self.client.post(f"/students/{student.pk}/edit/", {
            "roll_number": "MCA200",
            "full_name": "New Kid",
        })
        student.refresh_from_db()
        self.assertFalse(student.is_active)

        # Log out admin and verify deactivated student cannot sign in
        self.client.post("/logout/")
        self.assertContains(self.login("newkid", "Kid@12345"), "deactivated")

    def test_admin_setup_crud_and_assignment(self):
        """
        Test that Admin can create, edit, delete academic entities (e.g. Subject)
        and create teaching assignments.
        """
        self.login("admin", "Admin@1234")

        # Create Subject
        self.client.post("/setup/subjects/add/", {"name": "Networks", "code": "NW104"})
        subject = Subject.objects.get(code="NW104")

        # Edit Subject
        self.client.post(f"/setup/subjects/{subject.pk}/edit/", {
            "name": "Computer Networks",
            "code": "NW104",
        })
        subject.refresh_from_db()
        self.assertEqual(subject.name, "Computer Networks")

        # Assign Subject to Teacher
        teacher = UserAccount.objects.get(username="teacher1").staff_profile
        self.client.post("/setup/assignments/add/", {
            "staff": teacher.pk,
            "class_section": self.class_a.pk,
            "subject": subject.pk,
        })
        self.assertEqual(teacher.assignments.filter(subject=subject).count(), 1)

        # Prevent duplicate assignment of same teacher, class, and subject
        self.client.post("/setup/assignments/add/", {
            "staff": teacher.pk,
            "class_section": self.class_a.pk,
            "subject": subject.pk,
        })
        self.assertEqual(teacher.assignments.filter(subject=subject).count(), 1)

        # Delete Subject
        self.client.post(f"/setup/subjects/{subject.pk}/delete/")
        self.assertFalse(Subject.objects.filter(code="NW104").exists())

        # Unknown setup entity returns 404
        self.assertEqual(self.client.get("/setup/unknown/").status_code, 404)

    def test_password_too_short_rejected(self):
        """
        Test that form validation enforces the minimum password length requirement.
        """
        self.login("admin", "Admin@1234")
        response = self.client.post("/students/add/", {
            "username": "short",
            "password": "abc",  # Too short (less than 8 characters)
            "roll_number": "MCA300",
            "full_name": "Short Pw",
            "is_active": "on",
        })
        self.assertContains(response, "at least 8")
        self.assertFalse(Student.objects.filter(roll_number="MCA300").exists())

