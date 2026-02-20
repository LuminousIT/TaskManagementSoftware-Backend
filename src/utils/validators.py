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


TASK_STATUSES = ('todo', 'in-progress', 'done')
TASK_PRIORITIES = ('low', 'medium', 'high', 'urgent')

def validate_task_title(title):
    """
    Docstring for validate_task_title
    
    :param title: Description
    """
    if not title:
        raise ValueError("Title is required")
    
    if not isinstance(title, str):
        raise ValueError("Title must be a string")
    
    title = title.strip()

    if not title:
        raise ValueError("Title cannot be empty or only whitespace")
    
    if len(title) > 255:
        raise ValueError("title must be less than 255 characters")
    
    return title


def validate_task_description(description):
    """
    Docstring for validate_task_description
    
    :param description: Description
    """
    if not description:
        raise ValueError("Description is required")
    
    if not isinstance(description, str):
        raise ValueError("Description must be a string")
    
    description = description.strip()

    if not description:
        raise ValueError("Description cannot be empty or only whitespace")
    
    if len(description) > 10000:
        raise ValueError("Description must be less than 10000 characters")
    
    return description

def validate_task_status(status):
    """
    Docstring for validate_task_status
    
    :param status: Description
    """
    if status is None:
        return 'todo'
    
    return validate_enum(status, TASK_STATUSES, "Status")


def validate_task_priority(priority):
    """
    Docstring for validate_task_priority
    
    :param priority: Description
    """
    if priority is None:
        return 'medium'
    
    return validate_enum(priority, TASK_PRIORITIES, "Priority")

def validate_due_date(due_date):
    """
    Docstring for validate_due_date
    
    :param due_date: Description
    """
    if due_date is None:
        return None
    
    return validate_date(due_date,  "Due date")

def validate_version(version):
    """
    Docstring for validate_version
    
    :param version: Description
    """
    if version is None:
        raise ValueError("Version is required for updates")
    
    if not isinstance(version, int):
        try:
            version = int(version)
        except (TypeError, ValueError):
            raise ValueError("Version must be a positive integer")
        
    if version < 1:
        raise ValueError("Version must be a positive integer")
    
    return version 

def validate_client_id(client_id):
    """
    Docstring for validate_client_id
    
    :param client_id: Description
    """
    if not client_id:
        raise ValueError("Client ID is required")
    
    if not isinstance(client_id, str):
        raise ValueError("Client ID must be a string")
    
    client_id = client_id.strip()

    if not client_id:
        raise ValueError("Client ID cannot be empty")
    
    if len(client_id) > 100:
        raise ValueError("Client ID must be less than 100 characters")
    
    return client_id

def validate_tag_ids(tag_ids):
    """
    Docstring for validate_tag_ids
    
    :param tag_ids: Description
    """
    if tag_ids is None:
        return []
    
    if not isinstance(tag_ids, list):
        raise ValueError("Tags must be an array of UUIDs")
    
    if len(tag_ids) > 20:
        raise ValueError("Maximum 20 tags allowed per task")
    
    uuid_pattern = re.compile(
        r'^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$',
        re.IGNORECASE
    )

    validated_ids = []
    for tag_id in tag_ids:
        if not isinstance(tag_id, str):
            raise ValueError("Each tag ID must be a string")
        if not uuid_pattern.match(tag_id):
            raise ValueError(f"Invalid tag ID format: {tag_id}")
        validated_ids.append(tag_id)

    return validated_ids
    

def validate_uuid(value, field_name="ID"):
    """
    Docstring for validate_uuid

    :param value: Description
    :param field_name: Description
    """
    if not value:
        raise ValueError(f"{field_name} is required")

    uuid_pattern = re.compile(
        r'^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$',
        re.IGNORECASE
    )

    if not uuid_pattern.match(str(value)):
        raise ValueError(f"Invalid {field_name} format")

    return str(value)


def validate_tag_name(name):
    """
    Validate tag name

    :param name: Tag name to validate
    :return: Trimmed tag name
    :raises ValueError: If validation fails
    """
    if not name:
        raise ValueError("Tag name is required")

    if not isinstance(name, str):
        raise ValueError("Tag name must be a string")

    name = name.strip()

    if not name:
        raise ValueError("Tag name cannot be empty or only whitespace")

    if len(name) > 50:
        raise ValueError("Tag name must be less than 50 characters")

    return name


def validate_tag_color(color):
    """
    Validate hex color format

    :param color: Hex color code (optional)
    :return: Uppercase hex string (e.g., '#FF5733') or default
    :raises ValueError: If format is invalid
    """
    # Return default if not provided
    if color is None or color == '':
        return '#808080'

    if not isinstance(color, str):
        raise ValueError("Color must be a string")

    # Validate hex color format
    hex_pattern = re.compile(r'^#[0-9A-Fa-f]{6}$')

    if not hex_pattern.match(color):
        raise ValueError("Color must be in hex format (#RRGGBB)")

    return color.upper()


# =============================================================================
# Sync Validators
# =============================================================================

SYNC_OPERATION_TYPES = ('create', 'update', 'delete')
SYNC_ENTITY_TYPES = ('task', 'tag')
SYNC_RESOLUTION_STRATEGIES = ('use-local', 'use-remote', 'merge')


def validate_sync_operations(operations):
    """
    Validate operations array for sync push.

    :param operations: List of sync operations
    :return: Validated operations list
    :raises ValueError: If validation fails
    """
    if not operations:
        raise ValueError("Operations array is required")

    if not isinstance(operations, list):
        raise ValueError("Operations must be an array")

    if len(operations) > 100:
        raise ValueError("Maximum 100 operations per request")

    if len(operations) == 0:
        raise ValueError("Operations array cannot be empty")

    return operations


def validate_operation_type(op_type):
    """
    Validate sync operation type.

    :param op_type: Operation type to validate
    :return: Validated operation type
    :raises ValueError: If not a valid operation type
    """
    if not op_type:
        raise ValueError("Operation type is required")

    if op_type not in SYNC_OPERATION_TYPES:
        allowed_str = "', '".join(SYNC_OPERATION_TYPES)
        raise ValueError(f"Operation type must be one of: '{allowed_str}'")

    return op_type


def validate_entity_type(entity_type):
    """
    Validate entity type for sync operations.

    :param entity_type: Entity type to validate ('task' or 'tag')
    :return: Validated entity type
    :raises ValueError: If not a valid entity type
    """
    if not entity_type:
        raise ValueError("Entity type is required")

    if entity_type not in SYNC_ENTITY_TYPES:
        allowed_str = "', '".join(SYNC_ENTITY_TYPES)
        raise ValueError(f"Entity type must be one of: '{allowed_str}'")

    return entity_type


def validate_resolution_strategy(resolution):
    """
    Validate conflict resolution strategy.

    :param resolution: Resolution strategy to validate
    :return: Validated resolution strategy
    :raises ValueError: If not a valid strategy
    """
    if not resolution:
        raise ValueError("Resolution strategy is required")

    if resolution not in SYNC_RESOLUTION_STRATEGIES:
        allowed_str = "', '".join(SYNC_RESOLUTION_STRATEGIES)
        raise ValueError(f"Resolution must be one of: '{allowed_str}'")

    return resolution


def validate_iso_timestamp(timestamp_str, field_name="Timestamp"):
    """
    Validate and parse ISO8601 timestamp.

    :param timestamp_str: ISO8601 timestamp string (e.g., '2024-01-20T10:00:00Z')
    :param field_name: Field name for error messages
    :return: datetime object or None if not provided
    :raises ValueError: If format is invalid
    """
    if not timestamp_str:
        return None

    if not isinstance(timestamp_str, str):
        raise ValueError(f"{field_name} must be a string")

    try:
        # Handle 'Z' suffix and various timezone formats
        timestamp_str = timestamp_str.replace('Z', '+00:00')
        return datetime.fromisoformat(timestamp_str)
    except ValueError:
        raise ValueError(f"{field_name} must be a valid ISO8601 timestamp")


def validate_operation_id(operation_id):
    """
    Validate sync operation ID for idempotency.

    :param operation_id: Client-provided unique operation ID
    :return: Validated operation ID
    :raises ValueError: If validation fails
    """
    if not operation_id:
        raise ValueError("Operation ID is required")

    if not isinstance(operation_id, str):
        raise ValueError("Operation ID must be a string")

    operation_id = operation_id.strip()

    if not operation_id:
        raise ValueError("Operation ID cannot be empty")

    if len(operation_id) > 100:
        raise ValueError("Operation ID must be less than 100 characters")

    return operation_id


def validate_temp_id(temp_id):
    """
    Validate temporary ID for create operations.

    :param temp_id: Client-provided temporary ID for new entities
    :return: Validated temp ID or None
    :raises ValueError: If validation fails
    """
    if not temp_id:
        return None

    if not isinstance(temp_id, str):
        raise ValueError("Temp ID must be a string")

    temp_id = temp_id.strip()

    if len(temp_id) > 100:
        raise ValueError("Temp ID must be less than 100 characters")

    return temp_id


def validate_sync_pull_limit(limit):
    """
    Validate limit parameter for sync pull.

    :param limit: Number of changes to return
    :return: Validated limit (default 100, max 500)
    :raises ValueError: If invalid
    """
    if limit is None:
        return 100

    try:
        limit = int(limit)
    except (TypeError, ValueError):
        raise ValueError("Limit must be a positive integer")

    if limit < 1:
        raise ValueError("Limit must be at least 1")

    if limit > 500:
        raise ValueError("Limit cannot exceed 500")

    return limit