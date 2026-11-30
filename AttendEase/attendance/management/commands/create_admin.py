"""
create_admin.py - Django Management Command to Create an Administrator Account.

Project: AttendEase – Student Attendance System
Student: Rachin Manoj Singh (MCA - Sem I)

How to run:
  python manage.py create_admin

Why this command is used:
  AttendEase uses a custom authentication system with salted password hashes
  instead of Django's default auth system. This command prompts the administrator
  for a username and password in the terminal and securely stores them.
"""

from getpass import getpass
from django.core.management.base import BaseCommand, CommandError
from attendance.helpers import check_password_rules, create_account
from attendance.models import UserAccount


class Command(BaseCommand):
    """
    Management command to create the initial super-admin account for the system.
    """
    help = "Creates an administrator account with the 'admin' role in AttendEase."

    def handle(self, *args, **options):
        """
        Interactively prompts for username and password, validates input,
        and saves the administrator account.
        """
        # Step 1: Prompt for username
        username = input("Admin username: ").strip()
        if not username:
            raise CommandError("Username cannot be empty.")

        # Check if username already exists
        if UserAccount.objects.filter(username=username).exists():
            raise CommandError(f"Username '{username}' already exists.")

        # Step 2: Prompt for password securely (without echoing characters)
        password = getpass("Password: ")
        confirm_password = getpass("Confirm password: ")

        # Step 3: Validate password length
        validation_error = check_password_rules(password)
        if validation_error:
            raise CommandError(validation_error)

        # Step 4: Ensure passwords match
        if password != confirm_password:
            raise CommandError("Passwords do not match.")

        # Step 5: Create and save the admin account
        create_account(
            username=username,
            password=password,
            role=UserAccount.ADMIN
        )

        self.stdout.write(
            self.style.SUCCESS(f"Administrator account '{username}' created successfully.")
        )
