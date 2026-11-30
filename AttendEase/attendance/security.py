"""
security.py - Password Security and Hashing Functions.

Project: AttendEase – Student Attendance System
Student: Rachin Manoj Singh (MCA - Sem I)

Why this file exists:
  In any secure web application, user passwords must NEVER be saved as plain text.
  If an unauthorized person views the database, plain text passwords would be exposed.
  Instead, this file uses:
    1. A random "Salt" (a unique secret random string added to each password).
    2. "PBKDF2" (Password-Based Key Derivation Function 2) with SHA-256.
       This hashes the password thousands of times so it cannot be easily guessed.
"""

import hashlib
import hmac
import secrets

# The number of hash iterations. Higher iterations make brute-force attacks much harder.
ITERATIONS = 260000


def make_password(password, salt=None):
    """
    Hashes a plain-text password using a random salt.

    Parameters:
      password (str): The plain-text password typed by the user.
      salt (str, optional): A 32-character hex salt string. If None, a new random
                            salt is automatically generated.

    Returns:
      tuple: (salt, password_hash)
        - salt (str): The random salt used.
        - password_hash (str): The resulting secure 64-character hexadecimal hash.
    """
    # Step 1: If no salt was provided, generate a new random 16-byte (32 hex characters) string
    if salt is None:
        salt = secrets.token_hex(16)

    # Step 2: Compute PBKDF2 HMAC SHA-256 hash
    # We convert strings to bytes using .encode('utf-8')
    derived_key = hashlib.pbkdf2_hmac(
        hash_name="sha256",
        password=password.encode("utf-8"),
        salt=salt.encode("utf-8"),
        iterations=ITERATIONS
    )

    # Step 3: Return the salt and the hexadecimal hash string
    password_hash = derived_key.hex()
    return salt, password_hash


def verify_password(password, salt, expected_hash):
    """
    Verifies if a typed plain-text password matches the stored password hash.

    Parameters:
      password (str): The plain-text password typed by the user on the login form.
      salt (str): The salt string that was stored in the database for this user.
      expected_hash (str): The hash string stored in the database.

    Returns:
      bool: True if the password matches the hash, False otherwise.
    """
    # Step 1: Compute the hash of the typed password using the same salt
    _, actual_hash = make_password(password, salt=salt)

    # Step 2: Compare the two hash strings safely.
    # We use hmac.compare_digest instead of '==' to prevent timing attacks.
    is_valid = hmac.compare_digest(actual_hash, expected_hash)
    return is_valid
