"""
forms.py - Django Forms for AttendEase (Input Validation and Sanitization).

Project: AttendEase – Student Attendance System
Student: Rachin Manoj Singh (MCA - Sem I)

What are Django Forms?
  Django Forms handle HTML form generation, user input parsing, data cleaning,
  and validation before saving records to the database.

This file defines:
  1. Academic Setup Forms: DepartmentForm, TermForm, ClassSectionForm, SubjectForm, AssignmentForm.
  2. Profile Forms: StudentForm and StaffForm (inheriting from AccountFieldsForm).
  3. Filter Forms: ReportFilterForm (for Admin and Staff) and StudentFilterForm (for Students).
"""

from django import forms
from django.conf import settings
from .helpers import check_password_rules, get_assignments
from .models import (
    Department,
    AcademicTerm,
    ClassSection,
    Subject,
    Staff,
    Student,
    TeachingAssignment,
    UserAccount,
)


class DateInput(forms.DateInput):
    """
    Custom Form Widget:
    Renders an HTML5 <input type="date"> input box so modern browsers
    display an interactive calendar date-picker.
    """
    input_type = "date"


# ============================================================================
# 1. Academic Setup Forms (Admin Only)
# ============================================================================

class DepartmentForm(forms.ModelForm):
    """
    Form to add or edit an Academic Department (e.g. MCA, MBA).
    """
    class Meta:
        model = Department
        fields = ["name", "code"]


class TermForm(forms.ModelForm):
    """
    Form to add or edit an Academic Term or Semester.
    Includes custom validation to ensure end_date is after start_date.
    """
    class Meta:
        model = AcademicTerm
        fields = ["name", "start_date", "end_date", "is_current"]
        widgets = {
            "start_date": DateInput(),
            "end_date": DateInput(),
        }

    def clean(self):
        """
        Cross-field validation:
        Verifies that the term's end date is not earlier than its start date.
        """
        cleaned_data = super().clean()
        start = cleaned_data.get("start_date")
        end = cleaned_data.get("end_date")

        if start and end and (end < start):
            self.add_error("end_date", "End date cannot be before the start date.")

        return cleaned_data


class ClassSectionForm(forms.ModelForm):
    """
    Form to add or edit a Class Section / Division (e.g. 'MCA-I Div A').
    """
    class Meta:
        model = ClassSection
        fields = ["name", "department", "term"]


class SubjectForm(forms.ModelForm):
    """
    Form to add or edit a Subject (e.g. 'Python Programming', code 'PY101').
    """
    class Meta:
        model = Subject
        fields = ["name", "code", "department"]


class AssignmentForm(forms.ModelForm):
    """
    Form to create or edit a Teaching Assignment.
    Assigns a teacher to a specific class and subject combination.
    """
    class Meta:
        model = TeachingAssignment
        fields = ["staff", "class_section", "subject"]

    def __init__(self, *args, **kwargs):
        """
        Custom initialization:
        Restricts the teacher drop-down list to active staff members only.
        """
        super().__init__(*args, **kwargs)
        self.fields["staff"].queryset = Staff.objects.filter(is_active=True)


# ============================================================================
# 2. Profile and Login Account Forms (Admin Only)
# ============================================================================

class AccountFieldsForm(forms.ModelForm):
    """
    Base Form:
    Combines profile fields (name, phone, email) with login credentials (username, password).
    Inherited by StudentForm and StaffForm.
    """

    username = forms.CharField(max_length=80, label="Login username")
    password = forms.CharField(
        required=False,
        label="Password",
        widget=forms.PasswordInput(render_value=False)
    )
    field_order = ["username", "password"]

    def __init__(self, *args, **kwargs):
        """
        Custom initialization:
          - New Profile: Both username and password are required.
          - Existing Profile: Username is fixed (hidden), and password is optional
            (only filled if changing/resetting password).
        """
        super().__init__(*args, **kwargs)
        self.is_new = (self.instance.pk is None)

        if self.is_new:
            min_len = getattr(settings, "MIN_PASSWORD_LENGTH", 8)
            self.fields["password"].required = True
            self.fields["password"].help_text = f"At least {min_len} characters."
        else:
            # When editing an existing profile, username cannot be edited
            del self.fields["username"]
            self.fields["password"].label = "New password"
            self.fields["password"].help_text = "Leave blank to keep the current password."

    def clean_username(self):
        """
        Validates that the chosen username is not already registered in the system.
        """
        username = self.cleaned_data["username"].strip()
        if UserAccount.objects.filter(username=username).exists():
            raise forms.ValidationError("This username is already taken.")
        return username

    def clean_password(self):
        """
        Validates password rules (e.g. minimum length of 8 characters).
        """
        password = self.cleaned_data.get("password", "")
        if password:
            error_message = check_password_rules(password)
            if error_message:
                raise forms.ValidationError(error_message)
        return password


class StudentForm(AccountFieldsForm):
    """
    Form to create or update a Student profile along with their login account.
    """
    class Meta:
        model = Student
        fields = [
            "roll_number",
            "full_name",
            "email",
            "phone",
            "department",
            "class_section",
            "is_active",
        ]


class StaffForm(AccountFieldsForm):
    """
    Form to create or update a Faculty / Staff profile along with their login account.
    """
    class Meta:
        model = Staff
        fields = [
            "employee_id",
            "full_name",
            "email",
            "phone",
            "department",
            "is_active",
        ]


# ============================================================================
# 3. Report and Search Filter Forms
# ============================================================================

class ReportFilterForm(forms.Form):
    """
    Filter Form displayed on the Reports page.
    Used by Administrators and Teachers to filter attendance data.
    """

    REPORT_TYPES = [
        ("records", "Attendance records"),
        ("student", "Student-wise summary"),
        ("subject", "Subject-wise summary"),
        ("class", "Class-wise summary"),
        ("staff", "Staff-wise summary"),
    ]

    report_type = forms.ChoiceField(
        choices=REPORT_TYPES,
        required=False,
        label="Report"
    )
    class_section = forms.ModelChoiceField(
        queryset=ClassSection.objects.all(),
        required=False,
        empty_label="All classes",
        label="Class"
    )
    subject = forms.ModelChoiceField(
        queryset=Subject.objects.all(),
        required=False,
        empty_label="All subjects"
    )
    date_from = forms.DateField(
        required=False,
        widget=DateInput(),
        label="From date"
    )
    date_to = forms.DateField(
        required=False,
        widget=DateInput(),
        label="To date"
    )
    search = forms.CharField(
        required=False,
        label="Student",
        widget=forms.TextInput(attrs={"placeholder": "Name or roll number"})
    )
    low_only = forms.BooleanField(
        required=False,
        label="Show only low attendance (summary reports)"
    )

    def __init__(self, *args, account=None, **kwargs):
        """
        Custom initialization:
        Restricts class and subject drop-downs to assigned classes if the user is a Teacher.
        Also disables the institution-wide 'staff' summary option for Teachers.
        """
        super().__init__(*args, **kwargs)
        if account is not None and account.role == UserAccount.STAFF:
            assignments = get_assignments(account)
            assigned_class_ids = [a.class_section_id for a in assignments]
            assigned_subject_ids = [a.subject_id for a in assignments]

            self.fields["class_section"].queryset = ClassSection.objects.filter(pk__in=assigned_class_ids)
            self.fields["subject"].queryset = Subject.objects.filter(pk__in=assigned_subject_ids)
            # Remove 'Staff-wise summary' option for teachers
            self.fields["report_type"].choices = [c for c in self.REPORT_TYPES if c[0] != "staff"]

    def clean(self):
        """
        Cross-field validation:
        Verifies that 'From date' is not later than 'To date'.
        """
        cleaned_data = super().clean()
        start = cleaned_data.get("date_from")
        end = cleaned_data.get("date_to")

        if start and end and (start > end):
            self.add_error("date_to", "'To date' cannot be before 'From date'.")

        return cleaned_data


class StudentFilterForm(forms.Form):
    """
    Filter Form displayed on the Student's personal attendance page.
    Allows filtering by Subject and Date Range.
    """
    subject = forms.ModelChoiceField(
        queryset=Subject.objects.all(),
        required=False,
        empty_label="All subjects"
    )
    date_from = forms.DateField(
        required=False,
        widget=DateInput(),
        label="From date"
    )
    date_to = forms.DateField(
        required=False,
        widget=DateInput(),
        label="To date"
    )
