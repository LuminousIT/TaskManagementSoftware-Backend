"""
Input Validation Utilities
"""
import re
from datetime import datetime


class ValidationError(Exception):
    """Custom validation error with field details"""
    def __init__(self, field_errors):
        self.field_errors = field_errors
        super().__init__("Validation failed")


def validate_email(email):
    """
    Validate email format

    Returns:
        str: Normalized email (lowercase, trimmed)

    Raises:
        ValueError: If email is invalid
    """
    if not email:
        raise ValueError("Email is required")

    email = email.strip().lower()

    # Email regex pattern
    pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
    if not re.match(pattern, email):
        raise ValueError("Invalid email format")

    if len(email) > 255:
        raise ValueError("Email must be less than 255 characters")

    return email


def validate_password(password):
    """
    Validate password strength

    Requirements:
        - At least 8 characters
        - At least one uppercase letter
        - At least one lowercase letter
        - At least one number

    Raises:
        ValueError: If password doesn't meet requirements
    """
    if not password:
        raise ValueError("Password is required")

    if len(password) < 8:
        raise ValueError("Password must be at least 8 characters")

    if len(password) > 128:
        raise ValueError("Password must be less than 128 characters")

    if not re.search(r'[A-Z]', password):
        raise ValueError("Password must contain at least one uppercase letter")

    if not re.search(r'[a-z]', password):
        raise ValueError("Password must contain at least one lowercase letter")

    if not re.search(r'\d', password):
        raise ValueError("Password must contain at least one number")


def validate_required_string(value, field_name, min_length=1, max_length=None):
    """
    Validate required string field

    Args:
        value: String value to validate
        field_name: Field name for error messages
        min_length: Minimum length (default: 1)
        max_length: Maximum length (optional)

    Returns:
        str: Trimmed string

    Raises:
        ValueError: If validation fails
    """
    if not value:
        raise ValueError(f"{field_name} is required")

    if not isinstance(value, str):
        raise ValueError(f"{field_name} must be a string")

    value = value.strip()

    if len(value) < min_length:
        raise ValueError(f"{field_name} must be at least {min_length} characters")

    if max_length and len(value) > max_length:
        raise ValueError(f"{field_name} must be less than {max_length} characters")

    if not value:  # After trimming
        raise ValueError(f"{field_name} cannot be empty or only whitespace")

    return value


def validate_date(date_string, field_name="Date"):
    """
    Validate date in YYYY-MM-DD format

    Returns:
        str: Validated date string

    Raises:
        ValueError: If date is invalid
    """
    if not date_string:
        return None

    # Check format
    pattern = r'^\d{4}-\d{2}-\d{2}$'
    if not re.match(pattern, date_string):
        raise ValueError(f"{field_name} must be in YYYY-MM-DD format")

    # Check if valid date
    try:
        datetime.strptime(date_string, '%Y-%m-%d')
    except ValueError:
        raise ValueError(f"{field_name} is not a valid date")

    return date_string


def validate_enum(value, allowed_values, field_name):
    """
    Validate enum value

    Args:
        value: Value to validate
        allowed_values: List of allowed values
        field_name: Field name for error messages

    Returns:
        str: Validated value

    Raises:
        ValueError: If value not in allowed values
    """
    if value not in allowed_values:
        allowed_str = "', '".join(allowed_values)
        raise ValueError(f"{field_name} must be one of: '{allowed_str}'")

    return value
