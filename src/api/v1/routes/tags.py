from flask import request, jsonify
from src.api.middleware.auth import token_required
from src.services.tag_service import (
    TagService,
    TagServiceError,
    TagNotFoundError,
    TagForbiddenError,
    TagValidationError,
    TagConflictError
)
from src.utils.responses import success_response, error_response, validation_error_response


def register_routes(bp):
    """Register tag routes with the blueprint"""

    @bp.route("/tags", methods=["GET"])
    @token_required
    def get_tags(current_user):
        """
        Get all tags for the authenticated user

        :param current_user: Authenticated user from token
        """
        user_id = current_user['sub']

        # Parse query parameters
        page = int(request.args.get("page", 1))
        limit = int(request.args.get("limit", 50))
        search = request.args.get("search")
        sort_by = request.args.get("sortBy", "name")
        sort_order = request.args.get("sortOrder", "asc")

        try:
            result = TagService.get_tags(
                user_id=user_id,
                page=page,
                limit=limit,
                search=search,
                sort_by=sort_by,
                sort_order=sort_order
            )
            return jsonify(result), 200
        except Exception as e:
            return error_response(
                "INTERNAL_ERROR",
                "An unexpected error occurred",
                status_code=500
            )

    @bp.route("/tags/<tag_id>", methods=["GET"])
    @token_required
    def get_tag(current_user, tag_id):
        """
        Get a single tag by ID

        :param current_user: Authenticated user from token
        :param tag_id: UUID of the tag
        """
        user_id = current_user['sub']

        try:
            result = TagService.get_tag(user_id, tag_id)
            return success_response(result)
        except TagNotFoundError as e:
            return error_response(e.code, e.message, status_code=404)
        except TagForbiddenError as e:
            return error_response(e.code, e.message, status_code=403)
        except Exception as e:
            return error_response(
                "INTERNAL_ERROR",
                "An unexpected error occurred",
                status_code=500
            )

    @bp.route("/tags", methods=["POST"])
    @token_required
    def create_tag(current_user):
        """
        Create a new tag

        :param current_user: Authenticated user from token
        """
        user_id = current_user['sub']

        # Get JSON data
        data = request.get_json()

        if not data:
            return error_response(
                "INVALID_REQUEST",
                "Request body is required",
                status_code=400
            )

        try:
            result = TagService.create_tag(user_id, data)
            return success_response(result, status_code=201)
        except TagValidationError as e:
            return validation_error_response(e.field_errors)
        except TagConflictError as e:
            return error_response(e.code, e.message, status_code=409)
        except Exception as e:
            return error_response(
                "INTERNAL_ERROR",
                "An unexpected error occurred",
                status_code=500
            )

    @bp.route("/tags/<tag_id>", methods=["PUT"])
    @token_required
    def update_tag(current_user, tag_id):
        """
        Full update of a tag (both name and color required)

        :param current_user: Authenticated user from token
        :param tag_id: UUID of the tag
        """
        user_id = current_user['sub']

        # Get JSON data
        data = request.get_json()

        if not data:
            return error_response(
                "INVALID_REQUEST",
                "Request body is required",
                status_code=400
            )

        try:
            result = TagService.update_tag(user_id, tag_id, data, partial=False)
            return success_response(result)
        except TagNotFoundError as e:
            return error_response(e.code, e.message, status_code=404)
        except TagForbiddenError as e:
            return error_response(e.code, e.message, status_code=403)
        except TagValidationError as e:
            return validation_error_response(e.field_errors)
        except TagConflictError as e:
            return error_response(e.code, e.message, status_code=409)
        except Exception as e:
            return error_response(
                "INTERNAL_ERROR",
                "An unexpected error occurred",
                status_code=500
            )

    @bp.route("/tags/<tag_id>", methods=["PATCH"])
    @token_required
    def patch_tag(current_user, tag_id):
        """
        Partial update of a tag (name or color, not both required)

        :param current_user: Authenticated user from token
        :param tag_id: UUID of the tag
        """
        user_id = current_user['sub']

        # Get JSON data
        data = request.get_json()

        if not data:
            return error_response(
                "INVALID_REQUEST",
                "Request body is required",
                status_code=400
            )

        try:
            result = TagService.update_tag(user_id, tag_id, data, partial=True)
            return success_response(result)
        except TagNotFoundError as e:
            return error_response(e.code, e.message, status_code=404)
        except TagForbiddenError as e:
            return error_response(e.code, e.message, status_code=403)
        except TagValidationError as e:
            return validation_error_response(e.field_errors)
        except TagConflictError as e:
            return error_response(e.code, e.message, status_code=409)
        except Exception as e:
            return error_response(
                "INTERNAL_ERROR",
                "An unexpected error occurred",
                status_code=500
            )

    @bp.route("/tags/<tag_id>", methods=["DELETE"])
    @token_required
    def delete_tag(current_user, tag_id):
        """
        Delete a tag permanently

        :param current_user: Authenticated user from token
        :param tag_id: UUID of the tag
        """
        user_id = current_user['sub']

        try:
            result = TagService.delete_tag(user_id, tag_id)
            return success_response(result)
        except TagNotFoundError as e:
            return error_response(e.code, e.message, status_code=404)
        except TagForbiddenError as e:
            return error_response(e.code, e.message, status_code=403)
        except Exception as e:
            return error_response(
                "INTERNAL_ERROR",
                "An unexpected error occurred",
                status_code=500
            )
