"""
views_setup.py - Academic Setup and Audit Log Management Views (Admin Only).

Project: AttendEase – Student Attendance System
Student: Rachin Manoj Singh (MCA - Sem I)

This module handles:
  1. Academic Structure Setup (Module 4.3 of Synopsis):
     - Departments (e.g. MCA, MBA, Engineering)
     - Academic Terms / Semesters (e.g. 2026-27 Semester I)
     - Classes / Divisions (e.g. MCA-I Div A)
     - Subjects (e.g. Python Programming, DBMS)
     - Teaching Assignments (linking teachers to classes and subjects)
  2. Audit Log Viewer (Module 4.7 of Synopsis):
     - Displays historical audit events with action-type filtering.
"""

from django.contrib import messages
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from .decorators import admin_required, current_account
from .forms import (
    DepartmentForm,
    TermForm,
    ClassSectionForm,
    SubjectForm,
    AssignmentForm,
)
from .helpers import log_action
from .models import (
    Department,
    AcademicTerm,
    ClassSection,
    Subject,
    TeachingAssignment,
    AuditLog,
)


# ============================================================================
# Row Formatting Helpers for the Generic Setup Table
# ============================================================================

def department_row(dept):
    """Formats table columns for a Department object."""
    return [dept.code, dept.name]


def term_row(term):
    """Formats table columns for an AcademicTerm object."""
    return [
        term.name,
        term.start_date.strftime("%d %b %Y"),
        term.end_date.strftime("%d %b %Y"),
        "Yes" if term.is_current else "No"
    ]


def class_row(class_sec):
    """Formats table columns for a ClassSection object."""
    dept_name = class_sec.department.name if class_sec.department else "-"
    term_name = class_sec.term.name if class_sec.term else "-"
    return [class_sec.name, dept_name, term_name]


def subject_row(subj):
    """Formats table columns for a Subject object."""
    dept_name = subj.department.name if subj.department else "-"
    return [subj.code, subj.name, dept_name]


def assignment_row(assign):
    """Formats table columns for a TeachingAssignment object."""
    return [
        assign.staff.full_name,
        assign.class_section.name,
        f"{assign.subject.code} - {assign.subject.name}"
    ]


# Configuration dictionary defining the setup entities managed by this module
SETUP_ITEMS = {
    "departments": {
        "model": Department,
        "form": DepartmentForm,
        "title": "Departments",
        "singular": "department",
        "headers": ["Code", "Name"],
        "row": department_row,
        "help": "Academic departments of the institution.",
    },
    "terms": {
        "model": AcademicTerm,
        "form": TermForm,
        "title": "Academic terms",
        "singular": "term",
        "headers": ["Term", "Start", "End", "Current"],
        "row": term_row,
        "help": "Academic semesters and terms.",
    },
    "classes": {
        "model": ClassSection,
        "form": ClassSectionForm,
        "title": "Classes",
        "singular": "class",
        "headers": ["Class", "Department", "Term"],
        "row": class_row,
        "help": "Class divisions (e.g. Div A, Div B).",
    },
    "subjects": {
        "model": Subject,
        "form": SubjectForm,
        "title": "Subjects",
        "singular": "subject",
        "headers": ["Code", "Subject", "Department"],
        "row": subject_row,
        "help": "Subjects taught within departments.",
    },
    "assignments": {
        "model": TeachingAssignment,
        "form": AssignmentForm,
        "title": "Teacher assignments",
        "singular": "assignment",
        "headers": ["Teacher", "Class", "Subject"],
        "row": assignment_row,
        "help": "Assigns teachers to specific classes and subjects.",
    },
}


def get_item_or_404(item_name):
    """
    Safely retrieves the setup configuration dictionary for the given item name.
    Raises Http404 if the item name is not recognized.
    """
    if item_name not in SETUP_ITEMS:
        raise Http404("Unknown setup item")
    return SETUP_ITEMS[item_name]


# ============================================================================
# Generic CRUD Views for Setup Items (Admin Only)
# ============================================================================

@admin_required
def setup_list(request, item):
    """
    Admin View: Lists all database records for the specified setup entity
    (Departments, Terms, Classes, Subjects, or Assignments).
    """
    config = get_item_or_404(item)
    rows_data = []

    for obj in config["model"].objects.all():
        rows_data.append({
            "cells": config["row"](obj),
            "pk": obj.pk
        })

    context = {
        "item": item,
        "title": config["title"],
        "help": config["help"],
        "singular": config["singular"],
        "headers": config["headers"],
        "rows": rows_data,
    }
    return render(request, "attendance/setup_list.html", context)


@admin_required
def setup_create(request, item):
    """
    Admin View: Displays form (GET) and creates a new setup record (POST).
    """
    config = get_item_or_404(item)
    form = config["form"](request.POST or None)

    if form.is_valid():
        saved_obj = form.save()
        log_action(current_account(request), "SETUP", f"Added {config['singular']}: {saved_obj}")
        messages.success(request, f"{config['singular'].capitalize()} added successfully.")
        return redirect("setup_list", item=item)

    return render(request, "attendance/form.html", {
        "form": form,
        "title": f"Add {config['singular']}",
        "cancel_url": "setup_list",
        "cancel_arg": item,
    })


@admin_required
def setup_edit(request, item, pk):
    """
    Admin View: Displays form (GET) and updates an existing setup record (POST).
    """
    config = get_item_or_404(item)
    target_obj = get_object_or_404(config["model"], pk=pk)
    form = config["form"](request.POST or None, instance=target_obj)

    if form.is_valid():
        saved_obj = form.save()
        log_action(current_account(request), "SETUP", f"Updated {config['singular']}: {saved_obj}")
        messages.success(request, f"{config['singular'].capitalize()} updated successfully.")
        return redirect("setup_list", item=item)

    return render(request, "attendance/form.html", {
        "form": form,
        "title": f"Edit {config['singular']}",
        "cancel_url": "setup_list",
        "cancel_arg": item,
    })


@admin_required
def setup_delete(request, item, pk):
    """
    Admin View: Displays confirmation dialog (GET) and deletes the record (POST).
    """
    config = get_item_or_404(item)
    target_obj = get_object_or_404(config["model"], pk=pk)

    if request.method == "POST":
        obj_name = str(target_obj)
        target_obj.delete()
        log_action(current_account(request), "SETUP", f"Deleted {config['singular']}: {obj_name}")
        messages.success(request, f"{config['singular'].capitalize()} deleted.")
        return redirect("setup_list", item=item)

    return render(request, "attendance/confirm_delete.html", {
        "object": target_obj,
        "cancel_url": "setup_list",
        "cancel_arg": item,
    })


# ============================================================================
# Audit Log Viewer View (Admin Only)
# ============================================================================

@admin_required
def audit_log(request):
    """
    Admin View: Displays the recent 200 system events recorded in the AuditLog.
    Allows filtering by action category (e.g. LOGIN, ATTENDANCE, IMPORT, EXPORT).
    """
    selected_action = request.GET.get("action", "").strip()
    log_entries = AuditLog.objects.all()

    if selected_action:
        log_entries = log_entries.filter(action=selected_action)

    # Distinct action categories for the filter drop-down
    distinct_actions = AuditLog.objects.values_list("action", flat=True).distinct().order_by("action")

    context = {
        "entries": log_entries[:200],
        "actions": distinct_actions,
        "selected_action": selected_action,
    }
    return render(request, "attendance/audit_log.html", context)
