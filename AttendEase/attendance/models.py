"""
models.py - Database Models for AttendEase (Student Attendance System).

Project: AttendEase – Student Attendance System
Student: Rachin Manoj Singh (MCA - Sem I, Sinhgad Institute of Management)
Guide: Prof. Balchandra Doddi

This file defines the database structure (tables) using Django's Object-Relational
Mapping (ORM). Each class represents a table in the SQLite database, and each
attribute inside a class represents a table column.

The responsibility hierarchy from the synopsis is:
    University Admin -> Staff / Teachers -> Students
"""

from django.db import models


class UserAccount(models.Model):
    """
    UserAccount Model:
    Stores login credentials and role-based access information for all users.
    
    Roles supported:
      1. 'admin'   - University Administrator (full access to setup, reports, users).
      2. 'staff'   - Teachers (mark attendance for assigned classes, view reports).
      3. 'student' - Students (view their own attendance only).
      
    Security:
      Passwords are never stored in plain text. We store a unique random 'salt'
      and a secure 'password_hash' computed with PBKDF2-SHA256.
    """

    ADMIN = "admin"
    STAFF = "staff"
    STUDENT = "student"
    
    # Drop-down choices for user roles
    ROLE_CHOICES = [
        (ADMIN, "Admin (University)"),
        (STAFF, "Staff (Teacher)"),
        (STUDENT, "Student"),
    ]

    # Unique username for logging into the system
    username = models.CharField(max_length=80, unique=True)
    
    # Secure hashed password (never plain text)
    password_hash = models.CharField(max_length=256)
    
    # Random salt string used during password hashing
    salt = models.CharField(max_length=64)
    
    # User's role determining what pages they can access
    role = models.CharField(max_length=10, choices=ROLE_CHOICES, default=STUDENT)
    
    # If False, the user cannot log in, but their historical records are preserved
    is_active = models.BooleanField(default=True)
    
    # Timestamp when this account was created
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        """
        Returns a friendly string representation of the account object.
        Example: 'admin (admin)' or 'teacher1 (staff)'
        """
        return f"{self.username} ({self.role})"


class Department(models.Model):
    """
    Department Model:
    Represents an academic department in the university.
    Example: 'Master of Computer Applications' with code 'MCA'.
    """

    # Full name of the department
    name = models.CharField(max_length=120, unique=True)
    
    # Short code for the department
    code = models.CharField(max_length=20, unique=True)

    class Meta:
        # Sort departments alphabetically by their code
        ordering = ["code"]

    def __str__(self):
        """
        Returns the department code and name for drop-downs and tables.
        Example: 'MCA - Master of Computer Applications'
        """
        return f"{self.code} - {self.name}"


class AcademicTerm(models.Model):
    """
    AcademicTerm Model:
    Represents an academic term or semester.
    Example: '2026-27 Semester I' with start and end dates.
    """

    # Name of the semester or academic year
    name = models.CharField(max_length=80, unique=True)
    
    # Date when the term begins
    start_date = models.DateField()
    
    # Date when the term ends
    end_date = models.DateField()
    
    # Indicates whether this term is currently active
    is_current = models.BooleanField(default=False)

    class Meta:
        # Sort terms with newest start date first
        ordering = ["-start_date"]

    def __str__(self):
        """
        Returns the name of the academic term.
        Example: '2026-27 Semester I'
        """
        return self.name


class ClassSection(models.Model):
    """
    ClassSection Model:
    Represents a specific class division or batch of students.
    Example: 'MCA-I Div A' linked to the MCA Department and current Term.
    """

    # Name of the class division
    name = models.CharField(max_length=80, unique=True)
    
    # Department this class belongs to
    department = models.ForeignKey(Department, on_delete=models.SET_NULL, null=True, blank=True)
    
    # Academic term for this class
    term = models.ForeignKey(AcademicTerm, on_delete=models.SET_NULL, null=True, blank=True)

    class Meta:
        # Sort classes alphabetically by name
        ordering = ["name"]

    def __str__(self):
        """
        Returns the name of the class section.
        Example: 'MCA-I Div A'
        """
        return self.name


class Subject(models.Model):
    """
    Subject Model:
    Represents a course or subject taught in a department.
    Example: 'Python Programming' with code 'PY101'.
    """

    # Full name of the subject
    name = models.CharField(max_length=120)
    
    # Unique subject code
    code = models.CharField(max_length=20, unique=True)
    
    # Department that offers this subject
    department = models.ForeignKey(Department, on_delete=models.SET_NULL, null=True, blank=True)

    class Meta:
        # Sort subjects alphabetically by subject code
        ordering = ["code"]

    def __str__(self):
        """
        Returns the code and name of the subject.
        Example: 'PY101 - Python Programming'
        """
        return f"{self.code} - {self.name}"


class Staff(models.Model):
    """
    Staff Model:
    Represents a teacher or faculty member profile.
    Linked 1-to-1 with a UserAccount with the role 'staff'.
    """

    # Login account linked to this teacher
    account = models.OneToOneField(
        UserAccount,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="staff_profile"
    )
    
    # Unique employee identifier
    employee_id = models.CharField(max_length=30, unique=True)
    
    # Full name of the teacher
    full_name = models.CharField(max_length=120)
    
    # Contact email address
    email = models.EmailField(blank=True)
    
    # Contact phone number
    phone = models.CharField(max_length=20, blank=True)
    
    # Department the teacher belongs to
    department = models.ForeignKey(Department, on_delete=models.SET_NULL, null=True, blank=True)
    
    # Whether this teacher profile is currently active
    is_active = models.BooleanField(default=True)

    class Meta:
        # Sort staff alphabetically by full name
        ordering = ["full_name"]
        verbose_name_plural = "staff"

    def __str__(self):
        """
        Returns employee ID and full name.
        Example: 'EMP001 - Prof. Meera Rao'
        """
        return f"{self.employee_id} - {self.full_name}"


class Student(models.Model):
    """
    Student Model:
    Represents a student profile.
    Linked 1-to-1 with a UserAccount with the role 'student'.
    """

    # Login account linked to this student
    account = models.OneToOneField(
        UserAccount,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="student_profile"
    )
    
    # Unique student roll number
    roll_number = models.CharField(max_length=30, unique=True)
    
    # Full name of the student
    full_name = models.CharField(max_length=120)
    
    # Contact email address
    email = models.EmailField(blank=True)
    
    # Contact phone number
    phone = models.CharField(max_length=20, blank=True)
    
    # Department the student belongs to
    department = models.ForeignKey(Department, on_delete=models.SET_NULL, null=True, blank=True)
    
    # Class / division the student is assigned to
    class_section = models.ForeignKey(ClassSection, on_delete=models.SET_NULL, null=True, blank=True)
    
    # Whether this student is currently active
    is_active = models.BooleanField(default=True)

    class Meta:
        # Sort students alphabetically by roll number
        ordering = ["roll_number"]

    def __str__(self):
        """
        Returns roll number and student's full name.
        Example: 'MCA001 - Asha Patil'
        """
        return f"{self.roll_number} - {self.full_name}"


class TeachingAssignment(models.Model):
    """
    TeachingAssignment Model:
    Maps which teacher teaches which subject to which class division.
    
    Synopsis Rule:
      Teachers can only mark attendance and view reports for classes
      and subjects that have been assigned to them by the Admin.
    """

    # The teacher assigned
    staff = models.ForeignKey(Staff, on_delete=models.CASCADE, related_name="assignments")
    
    # The class section assigned
    class_section = models.ForeignKey(ClassSection, on_delete=models.CASCADE, related_name="assignments")
    
    # The subject assigned
    subject = models.ForeignKey(Subject, on_delete=models.CASCADE, related_name="assignments")

    class Meta:
        # Sort assignments by class name, then subject code
        ordering = ["class_section__name", "subject__code"]
        # Ensure the same teacher is not assigned to the exact same class and subject twice
        constraints = [
            models.UniqueConstraint(
                fields=["staff", "class_section", "subject"],
                name="unique_teaching_assignment"
            )
        ]

    def __str__(self):
        """
        Returns a readable string showing teacher, class, and subject.
        Example: 'Prof. Meera Rao -> MCA-I Div A / PY101'
        """
        return f"{self.staff.full_name} -> {self.class_section.name} / {self.subject.code}"


class Attendance(models.Model):
    """
    Attendance Model:
    Stores an individual attendance record for a student for a subject on a date.
    
    Status:
      'P' = Present
      'A' = Absent
      
    Synopsis Rule:
      Duplicate attendance records for the exact same student, subject, and date
      are prevented by a unique database constraint. Updating a record updates
      its status rather than creating a duplicate.
    """

    PRESENT = "P"
    ABSENT = "A"
    STATUS_CHOICES = [
        (PRESENT, "Present"),
        (ABSENT, "Absent"),
    ]

    # The student whose attendance is recorded
    student = models.ForeignKey(Student, on_delete=models.CASCADE, related_name="attendance_records")
    
    # The subject for which attendance was taken
    subject = models.ForeignKey(Subject, on_delete=models.CASCADE, related_name="attendance_records")
    
    # The class division of the student at the time of recording
    class_section = models.ForeignKey(ClassSection, on_delete=models.SET_NULL, null=True, blank=True,
                                      related_name="attendance_records")
    
    # The date of the lecture / session
    date = models.DateField()
    
    # Attendance status: Present (P) or Absent (A)
    status = models.CharField(max_length=1, choices=STATUS_CHOICES, default=PRESENT)
    
    # Account of the teacher or admin who marked or last updated this entry
    marked_by = models.ForeignKey(UserAccount, on_delete=models.SET_NULL, null=True, blank=True)
    
    # Timestamp of when this record was last modified
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        # Sort attendance records by newest date first, then by roll number
        ordering = ["-date", "student__roll_number"]
        # Prevent duplicate attendance on the same day for the same student and subject
        constraints = [
            models.UniqueConstraint(
                fields=["student", "subject", "date"],
                name="unique_student_subject_date"
            )
        ]

    def __str__(self):
        """
        Returns a string representation of the attendance record.
        Example: 'MCA001 - Asha Patil | PY101 | 2026-10-18 | Present'
        """
        return f"{self.student} | {self.subject.code} | {self.date} | {self.get_status_display()}"


class AuditLog(models.Model):
    """
    AuditLog Model:
    Maintains a security trail of important actions performed in the system.
    Examples of logged actions:
      - LOGIN / LOGOUT
      - LOGIN_FAILED
      - ATTENDANCE (marking / corrections)
      - IMPORT / EXPORT (CSV operations)
      - ACCOUNT (creating / updating users)
      - SETUP (adding / modifying academic structures)
    """

    # The user account that performed the action (can be None if login failed)
    account = models.ForeignKey(UserAccount, on_delete=models.SET_NULL, null=True, blank=True)
    
    # Stored username text so the log remains intact even if the user is deleted
    username = models.CharField(max_length=80, blank=True)
    
    # Short action category identifier (e.g. 'LOGIN', 'ATTENDANCE')
    action = models.CharField(max_length=30)
    
    # Human-readable description of what took place
    details = models.CharField(max_length=300, blank=True)
    
    # Date and time when the event occurred
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        # Sort logs with the newest events first
        ordering = ["-created_at"]

    def __str__(self):
        """
        Returns a readable audit log entry summary.
        Example: '2026-10-18 10:30 admin LOGIN'
        """
        return f"{self.created_at:%Y-%m-%d %H:%M} {self.username} {self.action}"
