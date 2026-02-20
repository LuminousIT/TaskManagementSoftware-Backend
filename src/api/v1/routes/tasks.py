from flask import request, jsonify
from src.services.task_service import ( 
    TaskService, 
    TaskServiceError, 
    TaskNotFoundError,
    TaskValidationError,
    TaskConflictError, 
    TaskForbiddenError 
    )

from src.utils.responses import (
    success_response, 
    error_response, 
    validation_error_response
)

from src.api.middleware.auth import token_required

def register_routes(bp):
    @bp.route("/tasks", methods=["GET"])
    @token_required
    def get_tasks(current_user):
        """
        Docstring for get_tasks
        
        :param current_user: Description
        """

        user_id = current_user['sub']

        status = request.args.get("status")
        priority = request.args.get("priority")
        due_before = request.args.get("dueBefore")
        due_after = request.args.get("dueAfter")
        has_no_due_date = request.args.get("hasNoDueDate")
        search = request.args.get("search")
        tags = request.args.getlist("tags")
        is_deleted = request.args.get("isDeleted", "").lower() == "true"
        last_synced_at = request.args.get("lastSyncedAt")

        try:
            page = int(request.args.get("page", 1))
        except ValueError:
            page = 1

        try:
            limit = int(request.args.get("limit", 50))
        except ValueError:
            limit = 50

        sort_by = request.args.get("sortBy", "createdAt")
        sort_order = request.args.get("sortOrder", "desc")

        result = TaskService.get_tasks(
            user_id=user_id,
            status=status,
            priority=priority,
            due_before=due_before,
            due_after=due_after,
            has_no_due_date=has_no_due_date if has_no_due_date else None,
            search=search,
            tags=tags,
            is_deleted=is_deleted,
            last_synced_at=last_synced_at,
            page=page,
            limit=limit,
            sort_by=sort_by,
            sort_order=sort_order
        )

        return jsonify(result), 200
        
    @bp.route("/tasks/<task_id>", methods=["GET"]) 
    @token_required
    def get_task(current_user, task_id):
        """
        Docstring for get_task
        
        :param current_user: Description
        :param task_id: Description
        :return: Description
        :rtype: Any
        """

        user_id = current_user['sub']

        try:
            result = TaskService.get_task(user_id, task_id)
            return success_response(result)
        
        except TaskNotFoundError as e:
            return error_response(
                e.code,
                e.message,
                status_code=404
            )
        
        except TaskForbiddenError as e:
            return error_response(
                e.code,
                e.message,
                status_code=403
            )
        
    @bp.route("/tasks", methods=["POST"])
    @token_required
    def create_task(current_user):
        """
        Docstring for create_task
        
        :param current_user: Description
        :return: Description
        :rtype: Any
        """

        user_id = current_user['sub']
        data = request.get_json()

        if not data:
            return error_response(
                "INVALID_REQUEST",
                "Request body is required",
                status_code=400
            )
        
        try:
            result = TaskService.create_task(
                user_id, 
                data, 
                client_id=data.get("clientId"),
                temp_id=data.get("tempId")
            ) 
            return success_response(result, status_code=201)

        except TaskValidationError as e:
            return validation_error_response(e.field_errors)

        except TaskServiceError as e:
            if e.code == "INVALID_TAG":
                return error_response(
                    e.code,
                    e.message,
                    status_code=400
                )
            return error_response(
                e.code,
                e.message,
                status_code=500
            )

    @bp.route("/tasks/<task_id>", methods=["PUT"])
    @token_required
    def update_task(current_user, task_id):
        """
        Docstring for update_task
        
        :param current_user: Description
        :param task_id: Description
        :return: Description
        :rtype: Any
        """
        
        user_id = current_user['sub']
        data = request.get_json()

        if not data:
            return error_response(
                "INVALID_REQUEST",
                "Request body is required",
                status_code=400
            )
        
        try:
            result = TaskService.update_task(
                user_id=user_id,
                task_id=task_id,
                data=data,
                version=data.get("version"),
                client_id=data.get("clientId"),
                partial=False
            )
            return success_response(result)

        except TaskNotFoundError as e:
            return error_response(
                e.code,
                e.message,
                status_code=404
            )

        except TaskForbiddenError as e:
            return error_response(
                e.code,
                e.message,
                status_code=403
            )

        except TaskConflictError as e:
            return error_response(
                e.code,
                e.message,
                status_code=409
            )

        except TaskValidationError as e:
            return validation_error_response(e.field_errors)

        except TaskServiceError as e:
            return error_response(
                e.code,
                e.message,
                status_code=500
            )


    @bp.route("/tasks/<task_id>", methods=["PATCH"])
    @token_required
    def patch_task(current_user, task_id):
        """
        Docstring for patch_task
        
        :param current_user: Description
        :param task_id: Description
        :return: Description
        :rtype: Any
        """

        user_id = current_user['sub']
        data = request.get_json()

        if not data:
            return error_response(
                "INVALID_REQUEST",
                "Request body is required",
                status_code=400
            )
        
        try:
            result = TaskService.update_task(
                user_id=user_id,
                task_id=task_id,
                data=data,
                version=data.get("version"),
                client_id=data.get("clientId"),
                partial=True
            )
            return success_response(result)

        except TaskNotFoundError as e:
            return error_response(
                e.code,
                e.message,
                status_code=404
            )

        except TaskForbiddenError as e:
            return error_response(
                e.code,
                e.message,
                status_code=403
            )

        except TaskConflictError as e:
            return error_response(
                e.code,
                e.message,
                status_code=409
            )

        except TaskValidationError as e:
            return validation_error_response(e.field_errors)

        except TaskServiceError as e:
            return error_response(
                e.code,
                e.message,
                status_code=500
            )
        
    @bp.route("/tasks/<task_id>", methods=["DELETE"])
    @token_required
    def delete_task(current_user, task_id):
        """
        Docstring for delete_task
        
        :param current_user: Description
        :param task_id: Description
        :return: Description
        :rtype: Any
        """

        user_id = current_user['sub']
        # print(f"Delete task request received for task_id: {task_id}, user_id: {user_id}")  # Debug log
        data = request.get_json()
        # print(f"2: Delete task request received for task_id: {task_id}, user_id: {user_id}")  # Debug log
       
        try:
            version = int(data.get("version", 0))
        except ValueError as e:
            return error_response(
                "VALIDATION_ERROR",
                "Version must be a positive integer",
                status_code=400
            )
        
        # print(f"3: Delete task request received for task_id: {task_id}, user_id: {user_id}")  # Debug log
       
        permanent = request.args.get("permanent", "").lower() == "true"

        try:
            result = TaskService.delete_task(
                user_id=user_id,
                task_id=task_id,
                version=version,
                permanent=permanent
            )
            return success_response(result)
        except TaskNotFoundError as e:
            return error_response(
                e.code,
                e.message,
                status_code=404
            )
        except TaskForbiddenError as e:
            return error_response(
                e.code,
                e.message,
                status_code=403
            )
        except TaskConflictError as e:
            return error_response(
                e.code,
                e.message,
                details={
                    "clientVersion": e.client_version,
                    "serverVersion": e.server_version
                },
                status_code=409
            )
        
        except TaskValidationError as e:
            return validation_error_response(e.field_errors)  
        

    @bp.route("/tasks/bulk", methods=["POST"])
    @token_required
    def bulk_operations(current_user):
        """
        Docstring for bulk_operations
        
        :param current_user: Description
        :return: Description
        :rtype: Any
        """

        user_id = current_user['sub']
        data = request.get_json()

        if not data:
            return error_response(
                "INVALID_REQUEST",
                "Request body is required",
                status_code=400
            )
        
        operations = data.get("operations", [])
        client_id = data.get("clientId")
        timestamp = data.get("timestamp")

        if not client_id:
            return error_response(
                "VALIDATION_ERROR",
                "clientId is required for bulk operations",
                status_code=400
            )
        

        try:
            result = TaskService.bulk_operations(
                user_id, 
                operations=operations,
                client_id=client_id,
                timestamp=timestamp
            )
            return success_response(result)

        except TaskValidationError as e:
            return validation_error_response(e.field_errors)

        except TaskServiceError as e:
            if e.code == "PAYLOAD_TOO_LARGE":
                return error_response(
                    e.code,
                    e.message,
                    status_code=413
                )  
            return error_response(
                e.code,
                e.message,
                status_code=500
            )