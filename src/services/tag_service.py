import uuid
from datetime import datetime
from sqlalchemy import or_, and_, func, desc, asc
from sqlalchemy.exc import IntegrityError

from src.database import db
from src.models import Tag, User
from src.utils.validators import validate_tag_name, validate_tag_color, validate_uuid


class TagServiceError(Exception):
    """Base exception for tag service errors"""
    def __init__(self, message, code="TAG_ERROR"):
        self.message = message
        self.code = code
        super().__init__(message)


class TagNotFoundError(TagServiceError):
    """Raised when tag doesn't exist"""
    def __init__(self, tag_id=None):
        message = f"Tag not found: {tag_id}" if tag_id else "Tag not found"
        super().__init__(message, code='TAG_NOT_FOUND')


class TagForbiddenError(TagServiceError):
    """Raised when user doesn't own the tag"""
    def __init__(self):
        super().__init__("Not authorized to access this tag", code="FORBIDDEN")


class TagValidationError(TagServiceError):
    """Raised for validation errors"""
    def __init__(self, field_errors):
        self.field_errors = field_errors
        super().__init__("Validation failed", code='VALIDATION_ERROR')


class TagConflictError(TagServiceError):
    """Raised for unique constraint violations"""
    def __init__(self, message="A tag with this name already exists"):
        super().__init__(message, code="TAG_NAME_EXISTS")


class TagService:
    """Service layer for tag operations"""

    @staticmethod
    def _get_tag_or_404(tag_id):
        """
        Get tag by ID or raise 404

        :param tag_id: Tag UUID or string
        :return: Tag instance
        :raises TagNotFoundError: If tag not found
        """
        try:
            if isinstance(tag_id, str):
                tag_id = uuid.UUID(tag_id)
        except (ValueError, AttributeError):
            raise TagNotFoundError(tag_id)

        tag = db.session.query(Tag).filter_by(id=tag_id).first()
        if not tag:
            raise TagNotFoundError(tag_id)

        return tag

    @staticmethod
    def _check_ownership(tag, user_id):
        """
        Verify user owns the tag or raise 403

        :param tag: Tag instance
        :param user_id: User UUID or string
        :raises TagForbiddenError: If user doesn't own tag
        """
        try:
            if isinstance(user_id, str):
                user_id = uuid.UUID(user_id)
        except (ValueError, AttributeError):
            raise TagForbiddenError()

        if tag.user_id != user_id:
            raise TagForbiddenError()

    @staticmethod
    def get_tags(user_id, page=1, limit=50, search=None, sort_by='name', sort_order='asc'):
        """
        List all tags for authenticated user with pagination

        :param user_id: UUID of authenticated user
        :param page: Page number (default 1, min 1)
        :param limit: Items per page (default 50, max 100, min 1)
        :param search: Optional search term for name filtering
        :param sort_by: Sort field: 'name', 'createdAt', 'updatedAt'
        :param sort_order: Sort direction: 'asc' or 'desc'
        :return: Dictionary with tags and pagination metadata
        """
        # Normalize pagination
        page = max(1, page)
        limit = max(1, min(100, limit))

        # Convert user_id to UUID
        try:
            if isinstance(user_id, str):
                user_id = uuid.UUID(user_id)
        except (ValueError, AttributeError):
            return {"tags": [], "pagination": {"page": page, "limit": limit, "total": 0, "totalPages": 0, "hasMore": False}}

        # Build base query
        query = db.session.query(Tag).filter_by(user_id=user_id)

        # Apply search filter
        if search:
            search_pattern = f"%{search}%"
            query = query.filter(Tag.name.ilike(search_pattern))

        # Apply sorting
        sort_column = Tag.name  # default
        if sort_by == 'createdAt':
            sort_column = Tag.created_at
        elif sort_by == 'updatedAt':
            sort_column = Tag.updated_at

        if sort_order.lower() == 'desc':
            query = query.order_by(desc(sort_column))
        else:
            query = query.order_by(asc(sort_column))

        # Get total count
        total = query.count()

        # Apply pagination
        offset = (page - 1) * limit
        tags = query.offset(offset).limit(limit).all()

        # Calculate pagination metadata
        total_pages = (total + limit - 1) // limit if total > 0 else 0
        has_more = page < total_pages

        return {
            "tags": [tag.to_dict() for tag in tags],
            "pagination": {
                "page": page,
                "limit": limit,
                "total": total,
                "totalPages": total_pages,
                "hasMore": has_more
            }
        }

    @staticmethod
    def get_tag(user_id, tag_id):
        """
        Get single tag by ID with ownership verification

        :param user_id: UUID of authenticated user
        :param tag_id: UUID of tag to retrieve
        :return: Dictionary with tag data
        :raises TagNotFoundError: If tag not found
        :raises TagForbiddenError: If user doesn't own tag
        """
        tag = TagService._get_tag_or_404(tag_id)
        TagService._check_ownership(tag, user_id)

        return {"tag": tag.to_dict()}

    @staticmethod
    def create_tag(user_id, data):
        """
        Create new tag for user

        :param user_id: UUID of authenticated user
        :param data: Dictionary with 'name' (required) and 'color' (optional)
        :return: Dictionary with created tag
        :raises TagValidationError: If validation fails
        :raises TagConflictError: If tag name already exists for user
        """
        field_errors = {}

        # Validate name
        try:
            name = validate_tag_name(data.get('name'))
        except ValueError as e:
            field_errors['name'] = str(e)
            name = None

        # Validate color
        try:
            color = validate_tag_color(data.get('color'))
        except ValueError as e:
            field_errors['color'] = str(e)
            color = None

        # If validation errors, raise exception
        if field_errors:
            raise TagValidationError(field_errors)

        # Convert user_id to UUID
        try:
            if isinstance(user_id, str):
                user_id = uuid.UUID(user_id)
        except (ValueError, AttributeError):
            raise TagValidationError({"user_id": "Invalid user ID"})

        # Create tag
        tag = Tag(
            user_id=user_id,
            name=name,
            color=color
        )

        try:
            db.session.add(tag)
            db.session.commit()
        except IntegrityError as e:
            db.session.rollback()
            # Check if it's a unique constraint violation
            if 'uq_tags_user_name' in str(e.orig):
                raise TagConflictError("A tag with this name already exists")
            raise TagServiceError("Database error occurred", code="DATABASE_ERROR")

        return {"tag": tag.to_dict()}

    @staticmethod
    def update_tag(user_id, tag_id, data, partial=False):
        """
        Update existing tag (full or partial)

        :param user_id: UUID of authenticated user
        :param tag_id: UUID of tag to update
        :param data: Dictionary with 'name' and/or 'color'
        :param partial: Boolean (True for PATCH, False for PUT)
        :return: Dictionary with updated tag
        :raises TagNotFoundError: If tag not found
        :raises TagForbiddenError: If user doesn't own tag
        :raises TagValidationError: If validation fails
        :raises TagConflictError: If updated name conflicts with existing tag
        """
        # Get tag with ownership verification
        tag = TagService._get_tag_or_404(tag_id)
        TagService._check_ownership(tag, user_id)

        field_errors = {}
        validated_data = {}

        # For PUT, both fields are required
        if not partial:
            if 'name' not in data:
                field_errors['name'] = "Name is required for full update"
            if 'color' not in data:
                field_errors['color'] = "Color is required for full update"

        # Validate name if present
        if 'name' in data:
            try:
                validated_data['name'] = validate_tag_name(data.get('name'))
            except ValueError as e:
                field_errors['name'] = str(e)

        # Validate color if present
        if 'color' in data:
            try:
                validated_data['color'] = validate_tag_color(data.get('color'))
            except ValueError as e:
                field_errors['color'] = str(e)

        # If validation errors, raise exception
        if field_errors:
            raise TagValidationError(field_errors)

        # Update tag properties
        if 'name' in validated_data:
            tag.name = validated_data['name']
        if 'color' in validated_data:
            tag.color = validated_data['color']

        # Update timestamp
        tag.updated_at = datetime.utcnow()

        try:
            db.session.commit()
        except IntegrityError as e:
            db.session.rollback()
            # Check if it's a unique constraint violation
            if 'uq_tags_user_name' in str(e.orig):
                raise TagConflictError("A tag with this name already exists")
            raise TagServiceError("Database error occurred", code="DATABASE_ERROR")

        return {"tag": tag.to_dict()}

    @staticmethod
    def delete_tag(user_id, tag_id):
        """
        Permanently delete tag (cascade removes from task_tags)

        :param user_id: UUID of authenticated user
        :param tag_id: UUID of tag to delete
        :return: Dictionary with success message and timestamp
        :raises TagNotFoundError: If tag not found
        :raises TagForbiddenError: If user doesn't own tag
        """
        # Get tag with ownership verification
        tag = TagService._get_tag_or_404(tag_id)
        TagService._check_ownership(tag, user_id)

        # Delete tag (cascade will remove task_tags entries)
        db.session.delete(tag)
        db.session.commit()

        return {
            "success": True,
            "message": "Tag deleted successfully",
            "deletedAt": datetime.utcnow().isoformat() + "Z"
        }
