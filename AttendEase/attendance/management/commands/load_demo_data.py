"""
load_demo_data.py - Django Management Command to Populate Demo Data.

Project: AttendEase – Student Attendance System
Student: Rachin Manoj Singh (MCA - Sem I)

How to run:
  python manage.py load_demo_data

What this command does:
  Populates the SQLite database with realistic sample records:
    - 1 Department (Computer Applications - MCA)
    - 1 Current Academic Term (2026-27 Semester I)
    - 2 Class Divisions (MCA-I Div A, MCA-I Div B)
    - 3 Subjects (Python Programming, DBMS, Web Technologies)
    - 1 Admin account (admin / Admin@1234)
    - 2 Teacher accounts (teacher1 / Teacher@123, teacher2 / Teacher@123)
    - 6 Student accounts (student1 through student6 / Student@123)
    - 4 Teaching Assignments
    - 5 Days of realistic attendance records
"""

from datetime import timedelta
from django.core.management.base import BaseCommand
from django.utils import timezone
from attendance.helpers import create_account
from attendance.models import (
    AcademicTerm,
    Attendance,
    ClassSection,
    Department,
    Staff,
    Student,
    Subject,
    TeachingAssignment,
    UserAccount,
)


class Command(BaseCommand):
    """
    Management command to initialize demo data for quick testing and demonstration.
    """
    help = "Loads sample university data (admin, teachers, students, classes, subjects, attendance)."

    def handle(self, *args, **options):
        """
        Executes the data creation steps sequentially.
        If demo data already exists, stops safely without creating duplicates.
        """
        # Step 1: Check if demo data was already loaded
        if Department.objects.filter(code="MCA").exists():
            self.stdout.write("Demo data already exists - nothing done.")
            return

        today_date = timezone.localdate()

        # Step 2: Create Department
        dept = Department.objects.create(
            name="Computer Applications",
            code="MCA"
        )

        # Step 3: Create Academic Term
        term = AcademicTerm.objects.create(
            name="2026-27 Semester I",
            is_current=True,
            start_date=today_date - timedelta(days=90),
            end_date=today_date + timedelta(days=90)
        )

        # Step 4: Create Class Divisions
        class_a = ClassSection.objects.create(name="MCA-I Div A", department=dept, term=term)
        class_b = ClassSection.objects.create(name="MCA-I Div B", department=dept, term=term)

        # Step 5: Create Subjects
        python_sub = Subject.objects.create(name="Python Programming", code="PY101", department=dept)
        dbms_sub = Subject.objects.create(name="Database Management", code="DB102", department=dept)
        web_sub = Subject.objects.create(name="Web Technologies", code="WT103", department=dept)

        # Step 6: Create Administrator User Account
        if not UserAccount.objects.filter(username="admin").exists():
            create_account("admin", "Admin@1234", UserAccount.ADMIN)

        # Step 7: Create Faculty Accounts and Profiles
        teacher1_acc = create_account("teacher1", "Teacher@123", UserAccount.STAFF)
        teacher1 = Staff.objects.create(
            account=teacher1_acc,
            employee_id="EMP001",
            full_name="Prof. Meera Rao",
            department=dept,
            email="meera@example.com"
        )

        teacher2_acc = create_account("teacher2", "Teacher@123", UserAccount.STAFF)
        teacher2 = Staff.objects.create(
            account=teacher2_acc,
            employee_id="EMP002",
            full_name="Prof. Arun Kale",
            department=dept,
            email="arun@example.com"
        )

        # Step 8: Create Student Accounts and Profiles
        student_names = [
            "Asha Patil",
            "Bhavesh Shah",
            "Chitra Nair",
            "Deepak Joshi",
            "Esha Kulkarni",
            "Farhan Sheikh"
        ]
        students_list = []
        for index, name in enumerate(student_names, start=1):
            student_acc = create_account(f"student{index}", "Student@123", UserAccount.STUDENT)
            assigned_class = class_a if index <= 3 else class_b
            student_obj = Student.objects.create(
                account=student_acc,
                roll_number=f"MCA{index:03d}",
                full_name=name,
                department=dept,
                class_section=assigned_class,
                email=f"student{index}@example.com"
            )
            students_list.append(student_obj)

        # Step 9: Create Teaching Assignments
        # Prof. Meera Rao teaches Python to Div A and Div B
        TeachingAssignment.objects.create(staff=teacher1, class_section=class_a, subject=python_sub)
        TeachingAssignment.objects.create(staff=teacher1, class_section=class_b, subject=python_sub)
        # Prof. Arun Kale teaches DBMS to Div A, and Web Technologies to Div B
        TeachingAssignment.objects.create(staff=teacher2, class_section=class_a, subject=dbms_sub)
        TeachingAssignment.objects.create(staff=teacher2, class_section=class_b, subject=web_sub)

        # Step 10: Create 5 days of past attendance records
        teaching_pairs = [
            (class_a, python_sub, teacher1),
            (class_b, python_sub, teacher1),
            (class_a, dbms_sub, teacher2),
            (class_b, web_sub, teacher2),
        ]

        for day_offset in range(5):
            record_date = today_date - timedelta(days=day_offset)
            for assigned_class, assigned_sub, assigned_teacher in teaching_pairs:
                for student in students_list:
                    # Skip students who do not belong to this class
                    if student.class_section_id != assigned_class.pk:
                        continue

                    # Realistic distribution: mark roughly 1 in 4 absent
                    is_absent = ((student.pk + day_offset) % 4 == 0)
                    Attendance.objects.create(
                        student=student,
                        subject=assigned_sub,
                        date=record_date,
                        class_section=assigned_class,
                        marked_by=assigned_teacher.account,
                        status=Attendance.ABSENT if is_absent else Attendance.PRESENT
                    )

        self.stdout.write(self.style.SUCCESS("Demo data loaded successfully."))
        self.stdout.write("Credentials:")
        self.stdout.write("  Admin:   admin / Admin@1234")
        self.stdout.write("  Staff:   teacher1 / Teacher@123  or  teacher2 / Teacher@123")
        self.stdout.write("  Student: student1 / Student@123  (through student6)")
