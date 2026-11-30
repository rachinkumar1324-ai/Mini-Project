"""
decorators.py - Server-Side Role and Access Control Decorators.

Project: AttendEase – Student Attendance System
Student: Rachin Manoj Singh (MCA - Sem I)

What is a Decorator?
  In Python, a decorator is a helper function that wraps around a view function.
  It executes BEFORE the view function runs.
  
Why we use decorators here:
  Section 4.7 of the synopsis requires that the system validates user permissions
  on the server side for every protected action.
  If an unauthorized user attempts to open a URL directly by typing it in their browser,
  the decorator blocks access and redirects them to the proper page.
"""

from functools import wraps
from django.contrib import messages
from django.shortcuts import redirect
from .models import UserAccount


def current_account(request):
    """
    Retrieves the currently logged-in UserAccount from the session.

    Parameters:
      request: The current Django HTTP request object.

    Returns:
      UserAccount object if a valid, active user is signed in; otherwise None.
    """
    # Read the account primary key stored in the session during login
    account_id = request.session.get("account_id")
    if not account_id:
        return None

    # Fetch the account from the database, ensuring it is active
    account = UserAccount.objects.filter(pk=account_id, is_active=True).first()

    # If the account does not exist or was deactivated, clear the session
    if account is None:
        request.session.flush()

    return account


def _check_roles(view_func, allowed_roles):
    """
    Internal helper function to enforce role-based access.

    Parameters:
      view_func: The Django view function to be protected.
      allowed_roles (list): List of allowed roles, e.g. ['admin', 'staff'].
                            If empty, any signed-in user is allowed.

    Returns:
      The wrapped view function that checks permissions before executing.
    """
    @wraps(view_func)
    def wrapper(request, *args, **kwargs):
        # Step 1: Check if any user is logged in
        account = current_account(request)
        if account is None:
            # Not logged in -> redirect to login page
            return redirect("login")

        # Step 2: If specific roles are required, verify the user's role
        if allowed_roles and (account.role not in allowed_roles):
            # Logged in, but does not have permission for this page
            messages.error(request, "You do not have permission to open that page.")
            return redirect("profile")

        # Step 3: Permission check passed -> run the actual view function
        return view_func(request, *args, **kwargs)

    return wrapper


def login_required(view_func):
    """
    Decorator: Ensures the user is signed in.
    Allowed: Admin, Staff, and Students.
    """
    return _check_roles(view_func, allowed_roles=[])


def admin_required(view_func):
    """
    Decorator: Restricts page access to University Admin only.
    Allowed: Admin.
    Blocked: Staff and Students.
    """
    return _check_roles(view_func, allowed_roles=[UserAccount.ADMIN])


def admin_or_staff_required(view_func):
    """
    Decorator: Restricts page access to Admin and Teachers.
    Allowed: Admin, Staff.
    Blocked: Students.
    """
    return _check_roles(view_func, allowed_roles=[UserAccount.ADMIN, UserAccount.STAFF])


def student_required(view_func):
    """
    Decorator: Restricts page access to Students only.
    Allowed: Student.
    Blocked: Admin and Staff.
    """
    return _check_roles(view_func, allowed_roles=[UserAccount.STUDENT])
