"""
views_auth.py - Authentication Views (Login and Logout).

Project: AttendEase – Student Attendance System
Student: Rachin Manoj Singh (MCA - Sem I)

This module handles:
  1. User sign-in (validates username, password hash, and account active status).
  2. Session management (creates a secure session and resets session keys).
  3. User sign-out (destroys the session and logs the event in the audit trail).
"""

from django.shortcuts import redirect, render
from .decorators import current_account
from .helpers import log_action
from .models import UserAccount
from .security import verify_password


def login_view(request):
    """
    Handles user login.

    HTTP Methods:
      - GET: Displays the login form template.
      - POST: Validates the submitted username and password.

    Workflow:
      1. Check if user is already signed in -> redirect to profile page.
      2. If POST request, fetch submitted username and password.
      3. Look up user account in the database.
      4. Verify the password hash using the user's stored salt.
      5. Check if the account is active.
      6. If valid: cycle the session ID (prevents session fixation), store account ID,
         log the login in AuditLog, and redirect to the dashboard.
      7. If invalid: record a failed attempt and display an error message.
    """
    # If the user is already logged in, redirect them directly to their profile
    if current_account(request):
        return redirect("profile")

    error_message = ""

    # When user submits the login form
    if request.method == "POST":
        username = request.POST.get("username", "").strip()
        password = request.POST.get("password", "")

        # Look up the account by username
        account = UserAccount.objects.filter(username=username).first()

        # Check if the account exists and the password matches its hash
        if account is None or not verify_password(password, account.salt, account.password_hash):
            error_message = "Invalid username or password."
            log_action(None, "LOGIN_FAILED", "Failed sign-in attempt", username=username)

        # Check if the account has been deactivated by the admin
        elif not account.is_active:
            error_message = "This account is deactivated. Please contact the university office."
            log_action(account, "LOGIN_FAILED", "Sign-in blocked: account deactivated")

        else:
            # Login successful: renew session key for security
            request.session.cycle_key()
            # Save user account ID into session
            request.session["account_id"] = account.pk
            # Keep session active for up to 8 hours
            request.session.set_expiry(60 * 60 * 8)

            # Record login action in audit log
            log_action(account, "LOGIN", "Signed in")
            return redirect("profile")

    return render(request, "registration/login.html", {"error": error_message})


def logout_view(request):
    """
    Handles user logout.

    Workflow:
      1. Get currently logged in account.
      2. Record LOGOUT in the audit log.
      3. Flush all session data to securely end the user session.
      4. Redirect user to the login page.
    """
    account = current_account(request)
    if account:
        log_action(account, "LOGOUT", "Signed out")

    # Clear all session data from server and browser cookie
    request.session.flush()

    return redirect("login")
