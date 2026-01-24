import uuid 
from datetime import datetime 
from sqlalchemy import or_, and_, func, desc, asc 
from sqlalchemy.orm import joinedload 

from src.database import db 
from src.models import Task, Tag, User 
from src.models.task import TASK_STATUSES, TASK_PRIORITIES
from src.utils.validators import (
    validate_task_title,
    validate_task_description,
    validate_task_status,
    validate_task_priority,
    validate_due_date,
    validate_client_id,
    validate_date,
    validate_tag_ids,
    validate_version,
    validate_uuid
)

class TaskServiceError(Exception):
    """
    Docstring for TaskServiceError
    """
    def __init__(self, message, code="TASK_ERROR"):
        self.message = message
        self.code = code 
        super().__init__(message)


class TaskNotFoundError(TaskServiceError):
    """
    Docstring for TaskNotFoundError
    """
    def __init__(self, task_id=None):
        message = f"Task not found: {task_id}" if task_id else "Task not found"
        super().__init__(message, code='TASK_NOT_FOUND')

class TaskForbiddenError(TaskServiceError):
    """
    Docstring for TaskForbiddenError
    """
    def __init__(self):
        super().__init__("Not authorized to access this task", code="FORBIDDEN")
    
class TaskConflictError(TaskServiceError):
    """
    Docstring for TaskConflictError
    """
    def __init__(self, server_version, client_version, task=None):
        self.server_version= server_version
        self.client_version= client_version 
        self.task = task 
        super().__init__("Task modified by another client", code="CONFLICT")

class TaskValidationError(TaskServiceError):
    def __init__(self, field_errors):
        self.field_errors = field_errors 
        super().__init__("Validation failed", code="VALIDATION_ERROR")


class TaskService:
    """
    Docstring for TaskService
    """

    @staticmethod 
    def get_tasks(
        user_id,
        status=None, 
        priority=None,
        tags=None,
        due_before=None,
        due_after=None,
        has_no_due_date=False,
        is_deleted=False,
        search=None,
        last_synced_at=None,
        page=1,
        limit=50,
        sort_by='createdAt',
        sort_order='desc'
    ):
        """
        Docstring for get_tasks
        
        :param user_id: Description
        :param status: Description
        :param priority: Description
        :param tags: Description
        :param due_before: Description
        :param due_after: Description
        :param has_no_due_date: Description
        :param is_deleted: Description
        :param search: Description
        :param last_synced_at: Description
        :param page: Description
        :param limit: Description
        :param sort_by: Description
        :param sort_order: Description
        """

        if isinstance(user_id, str):
            user_id = uuid.UUID(user_id)

        page = max(1, page)
        limit = min(max(1, limit), 100)

        query = db.session.query(Task).options(
            joinedload(Task.tags)
        ).filter(
            Task.user_id == user_id
        )

        applied_filters = []

        if is_deleted:
            query = query.filter(Task.is_deleted == True)
            applied_filters.append("isDeleted=True")
        else:
            query = query.filter(Task.is_deleted == False)

        if status:
            if isinstance(status, str):
                status = [s.strip() for s in status.split(',') ]
            valid_statuses = [s for s in status if s in TASK_STATUSES]
            if valid_statuses:
                query = query.filter(Task.status.in_(valid_statuses))
                applied_filters.append(f"status: {','.join(valid_statuses)}")

        if priority:
            if isinstance(priority, str):
                priority = [p.strip() for p in priority.split(',')]
            valid_priorities = [p for p in priority if p in TASK_PRIORITIES]
            if valid_priorities:
                query = query.filter(Task.priority.in_(valid_priorities))
                applied_filters.append(f"priority: {','.join(valid_priorities)}")

        if tags:
            if isinstance(tags, str):
                tags = [t.strip() for t in tags.split(',')]
            try:
                tag_uuids = [uuid.UUID(t) for t in tags if t]
                if tag_uuids:
                    query = query.filter(Task.tags.any(Tag.id.in_(tag_uuids)))
                    applied_filters.append(f"tags:{len(tag_uuids)}")
            except ValueError:
                pass

        if due_before:
            try:
                due_before_date = datetime.strptime(due_before, "%Y-%m-%d").date()
                query = query.filter(Task.due_date <= due_before_date)
                applied_filters.append(f"dueBefore:{due_before}")
            except ValueError:
                pass

        if due_after:
            try:
                due_after_date = datetime.strptime(due_after, "%Y-%m-%d").date()
                query = query.filter(Task.due_date >= due_after_date)
                applied_filters.append(f"dueAfter:{due_after}")
            except ValueError:
                pass

        if has_no_due_date:
            query = query.filter(Task.due_date.is_(None))
            applied_filters.append("hasNoDueDate:True")

        if search:
            search_term = f"%{search.strip()}%"
            query = query.filter(
                or_(
                    Task.title.ilike(search_term),
                    Task.description.ilike(search_term)
                )
            )
            applied_filters.append(f"search:{search}")

        if last_synced_at:
            try:
                sync_time = datetime.fromisoformat(last_synced_at.replace("Z", "+00:00"))
                query = query.filter(Task.updated_at > sync_time)
                applied_filters.append(f"lastSyncedAt:{last_synced_at}")
            except ValueError:
                pass

        total = query.count()

        sort_column = TaskService._get_sort_column(sort_by)
        if sort_order == 'asc':
            query = query.order_by(asc(sort_column))
        else:
            query = query.order_by(desc(sort_column))

        
        offset = (page - 1) * limit
        tasks = query.offset(offset).limit(limit).all()

        total_pages = (total + limit - 1) // limit if total > 0 else 0 
        has_more = page < total_pages 

        latest_version_query = db.session.query(func.max(Task.version)).filter(
            Task.user_id == user_id
        ).scalar()
        latest_version = latest_version_query if latest_version_query else 0

        return {
            "tasks": [task.to_dict() for task in tasks],
            "pagination": {
                "page": page,
                "limit": limit,
                "total": total,
                "totalPages": total_pages,
                "hasMore": has_more
            },
            "filters": {
                "applied": applied_filters
            },
            "syncMetadata": {
                "latestVersion": latest_version,
                "serverTime": datetime.utcnow().isoformat() + "Z"
            }
        }

    @staticmethod
    def get_task(user_id, task_id):
        """
        Docstring for get_task
        
        :param user_id: Description
        : param task_id: Description
        """
        task = TaskService._get_task_or_404(task_id)
        TaskService._check_ownership(task, user_id)

        return {"task": task.to_dict()}
    
    @staticmethod
    def create_task(user_id, data, client_id, temp_id=None):
        """
        Docstring for create_task
        
        :param user_id: Description
        :param data: Description
        :param client_id: Description
        :param temp_id: Description
        """
        if isinstance(user_id, str):
            user_id = uuid.UUID(user_id)

        field_errors = {}

        try:
            title = validate_task_title(data.get('title'))
        except ValueError as e:
            field_errors["title"] = str(e)
            title = None 

        try:
            description = validate_task_description(data.get("description"))
        except ValueError as e:
            field_errors['description'] = str(e)
            description = None 

        try:
            status = validate_task_status(data.get("status"))
        except ValueError as e:
            field_errors['status'] = str(e)
            status = 'todo'

        try:
            priority = validate_task_priority(data.get('priority'))
        except ValueError as e:
            field_errors['priority'] = str(e)
            priority = 'medium'

        try:
            due_date_str = validate_due_date(data.get('dueDate'))
            due_date = datetime.strptime(due_date_str, "%Y-%m-%d").date() if due_date_str else None 
        except ValueError as e:
            field_errors["dueDate"] = str(e)
            due_date = None 

        try:
            client_id = validate_client_id(client_id or data.get('clientId'))
        except ValueError as e:
            field_errors['clientId'] = str(e)
            client_id = None 

        try:
            tag_ids = validate_tag_ids(data.get('tags'))
        except ValueError as e:
            field_errors['tags'] = str(e)
            tag_ids = []

        if field_errors:
            raise TaskValidationError(field_errors)
        
        tags = []
        if tag_ids:
            tags = db.session.query(Tag).filter(
                Tag.id.in_([uuid.UUID(t) for t in tag_ids]),
                Tag.user_id == user_id
            ).all()

            if len(tags) != len(tag_ids):
                raise TaskServiceError("One or more tag IDs are invalid", code="INVALID_TAG")
            
        task = Task(
            user_id=user_id,
            title=title,
            description=description,
            status=status,
            priority=priority,
            due_date=due_date,
            client_id=client_id,
            tags=tags
        )

        db.session.add(task)
        db.session.commit()

        result = { "task": task.to_dict() }

        if temp_id:
            result['tempId'] = temp_id

        return result

    @staticmethod
    def update_task(user_id, task_id, data, version, client_id, partial=False):
        """
        Docstring for update_task
        
        :param user_id: Description
        :param task_id: Description
        :param data: Description
        :param version: Description
        :param client_id: Description
        :param partial: Description
        """
        task = TaskService._get_task_or_404(task_id)
        TaskService._check_ownership(task, user_id)

        if task.is_deleted:
            raise TaskNotFoundError(task_id)
        
        try:
            version = validate_version(version or data.get("version"))
        except ValueError as e:
            raise TaskValidationError({"version": str(e)})
        
        try:
            client_id = validate_client_id(client_id or data.get('clientId'))
        except ValueError as e:
            raise TaskValidationError({"clientId": str(e)})
        
        if task.version != version:
            return {
                "task": task.to_dict(),
                "conflict": {
                    "hasConflict": True,
                    "serverVersion": task.to_dict(),
                    "clientVersion": data,
                    "message": "Task modified by another client"
                }
            }
        
        field_errors = {}

        if "title" in data or not partial:
            try:
                title = validate_task_title(data.get("title", task.title if partial else None))
                task.title = title 
            except ValueError as e:
                field_errors["title"] = str(e)

        if "description" in data:
            try:
                task.description = validate_task_description(data.get("description"))
            except ValueError as e:
                field_errors['description'] = str(e)

        if "status" in data:
            try:
                task.status = validate_task_status(data.get("status"))
            except ValueError as e:
                field_errors['status'] = str(e)

        if "priority" in data:
            try:
                task.priority = validate_task_priority(data.get("priority"))
            except ValueError as e:
                field_errors['priority'] = str(e)

        if "dueDate" in data:
            try:
                due_date_str = validate_due_date(data.get("dueDate"))
                task.due_date = datetime.strptime(due_date_str, "%Y-%m-%d").date() if due_date_str else None 
            except ValueError as e:
                field_errors['dueDate'] = str(e)

        if "tags" in data:
            try:
                tag_ids = validate_tag_ids(data.get('tags'))
                if tag_ids:
                    user_id_uuid = uuid.UUID(user_id) if isinstance(user_id, str) else user_id
                    tags = db.session.query(Tag).filter(
                        Tag.id.in_([uuid.UUID(t) for t in tag_ids]),
                        Tag.user_id == user_id_uuid
                    ).all()

                    if len(tags) != len(tag_ids):
                        field_errors['tags'] = "One or more tag IDs are invalid"
                    else:
                        task.tags = tags 
                else:
                    task.tags = []

            except ValueError as e:
                field_errors['tags'] = str(e)

        if field_errors:
            raise TaskValidationError(field_errors)
        
        task.client_id = client_id 
        task.increment_version()

        db.session.commit()

        return {
            "task": task.to_dict(),
            "conflict": {"hasConflict": False}
        }
        
    @staticmethod
    def delete_task(user_id, task_id, version, permanent=False):
        """
        Docstring for delete_task
        
        :param user_id: Description
        :param task_id: Description
        :param version: Description
        :param permanent: Description
        """
        task = TaskService._get_task_or_404(task_id)
        TaskService._check_ownership(task, user_id)

        
        if task.is_deleted and not permanent:
            raise TaskNotFoundError(task_id)

        try:
            version = validate_version(version)
        except ValueError as e:
            raise TaskValidationError({"version": str(e)})

        if task.version != version:
            raise TaskConflictError(
                server_version=task.version,
                client_version=version,
                task=task.to_dict()
            )
        
        deleted_at = datetime.utcnow()

        if permanent:
            db.session.delete(task)
            db.session.commit()

            return {
                "success": True,
                "deletedAt": deleted_at.isoformat() + "Z",
                "message": "Task permanently deleted"
            }
        else:
            task.soft_delete()
            db.session.commit()

            return {
                "success": True,
                "deletedAt": task.deleted_at.isoformat() + "Z",
                "task": task.to_dict()
            }

    @staticmethod
    def bulk_operations(user_id, operations, client_id, timestamp=None):
        """
        Docstring for bulk_operations
        
        :param user_id: Description
        :param operations: Description
        :param client_id: Description
        :param timestamp: Description
        """
        if not operations:
            return {
                "results": [],
                "summary": {
                    "total": 0,
                    "succeeded": 0,
                    "failed": 0,
                    "conflicts": 0
                }
            }
        
        if len(operations) > 100:
            raise TaskServiceError("Cannot process more than 100 operations at once", code="PAYLOAD_TOO_LARGE")
        
        results = []
        succeeded = 0
        failed = 0
        conflicts = 0

        for op in operations:
            op_type = op.get("type")
            op_data = op.get("data", {})
            task_id = op.get("taskId")
            temp_id = op.get("tempId")
            version = op.get("version")

            try:
                if op_type == "create":
                    result = TaskService.create_task(user_id, op_data, client_id, temp_id) 
                    results.append({
                        "success": True,
                        "tempId": temp_id,
                        "taskId": result["task"]["id"],
                        "task": result["task"]
                    })
                    succeeded += 1
                elif op_type == "update":
                    if not task_id:
                        raise TaskServiceError("taskId is required for update operations", code="VALIDATION_ERROR")
                    result = TaskService.update_task(
                        user_id,
                        task_id,
                        op_data,
                        version,
                        client_id,
                        partial=True
                    )
                    if result.get("conflict", {}).get("hasConflict"):
                        results.append({
                            "success": False,
                            "taskId": task_id,
                            "error": {
                                "code": "CONFLICT",
                                "message": "Version mismatch - task modified by another client",
                                "serverVersion": result["conflict"]["serverVersion"],
                                "clientVersion": result["conflict"]["clientVersion"]
                            }
                        })
                        conflicts += 1
                        failed += 1
                    else:
                        results.append({
                            "success": True,
                            "taskId": task_id,
                            "task": result["task"]
                        })
                        succeeded += 1

                elif op_type == "delete":
                    if not task_id:
                        raise TaskServiceError("taskId is required for delete operations", code="VALIDATION_ERROR")
                    
                    result = TaskService.delete_task(
                        user_id,
                        task_id,
                        version,
                    )
                    results.append({
                        "success": True,
                        "taskId": task_id,
                        "deletedAt": result["deletedAt"],
                        "task": result.get("task")
                    })
                    succeeded += 1

                else:
                    results.append({
                        "success": False,
                        "error": {
                            "code": "INVALID_OPERATION",
                            "message": f"Invalid operation type: {op_type}"
                        }
                    })
                    failed += 1

                
            except TaskConflictError as e:
                results.append({
                    "success": False,
                    "taskId": task_id,
                    "error": {
                        "code":"CONFLICT",
                        "message": e.message,
                        "serverVersion": e.server_version,
                        "clientVersion": e.client_version,
                        "task": e.task
                    }
                })
                conflicts += 1
                failed += 1

            except TaskValidationError as e:
                results.append({
                    "success": False,
                    "taskId": task_id,
                    "tempId": temp_id,
                    "error": {
                        "code":e.code,
                        "message": e.message,
                        "fieldErrors": e.field_errors
                    }
                })
                failed += 1

            except TaskServiceError as e:
                results.append({
                    "success": False,
                    "tempId": temp_id,
                    "taskId": task_id,
                    "error": {
                        "code": e.code,
                        "message": e.message
                    }
                })
                failed += 1

        return {
            "results": results,
            "summary": {
                "total": len(operations),
                "succeeded": succeeded,
                "failed": failed,
                "conflicts": conflicts
            }
        }

    @staticmethod 
    def _get_task_or_404(task_id):
        """
        Docstring for _get_task_or_404
        
        :param task_id: Description
        """
        if isinstance(task_id, str):
            try:
                task_id = uuid.UUID(task_id)
            except ValueError:
                raise TaskNotFoundError(task_id)
            
        task = db.session.query(Task).options(
            joinedload(Task.tags)
        ).filter(Task.id == task_id).first()

        if not task:
            raise TaskNotFoundError(str(task_id))
        
        return task

    @staticmethod
    def _check_ownership(task, user_id):
        """
        Docstring for _check_ownership
        
        :param task: Description
        :param user_id: Description
        """
        if isinstance(user_id, str):
            user_id = uuid.UUID(user_id)

        if task.user_id != user_id:
            raise TaskForbiddenError()

    @staticmethod 
    def _get_sort_column(sort_by):
        """
        Docstring for _get_sort_column
        
        :param sort_by: Description
        """
        sort_map = {
            "createdAt": Task.created_at,
            "updatedAt": Task.updated_at,
            "dueDate": Task.due_date,
            "priority": Task.priority,
            "title": Task.title,
            "status": Task.status
        } 

        return sort_map.get(sort_by, Task.created_at)
    
