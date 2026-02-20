"""
Sync Service - Handles offline-first synchronization operations.

Provides:
- Push: Upload local changes (batch operations) to server
- Pull: Download changes from server since last sync
- Status: Check sync status and pending changes
- Resolve: Handle conflict resolution
- Full: Combined push + pull in single atomic request
"""
import uuid
import json
from datetime import datetime, timedelta
from sqlalchemy import or_, and_, func, desc
from sqlalchemy.orm import joinedload

from src.database import db
from src.models import Task, Tag, SyncOperation
from src.services.task_service import (
    TaskService,
    TaskServiceError,
    TaskNotFoundError,
    TaskValidationError,
    TaskConflictError,
    TaskForbiddenError
)
from src.utils.validators import (
    validate_sync_operations,
    validate_operation_type,
    validate_entity_type,
    validate_resolution_strategy,
    validate_iso_timestamp,
    validate_operation_id,
    validate_temp_id,
    validate_sync_pull_limit,
    validate_client_id,
    validate_version,
    validate_uuid,
    validate_tag_name,
    validate_tag_color
)


# =============================================================================
# Exception Classes
# =============================================================================

class SyncServiceError(Exception):
    """Base exception for sync service errors."""
    def __init__(self, message, code="SYNC_ERROR"):
        self.message = message
        self.code = code
        super().__init__(message)


class SyncValidationError(SyncServiceError):
    """Validation error with field-level details."""
    def __init__(self, field_errors):
        self.field_errors = field_errors
        super().__init__("Sync validation failed", code="SYNC_VALIDATION_ERROR")


class SyncConflictError(SyncServiceError):
    """Conflict detected during sync operation."""
    def __init__(self, entity_type, entity_id, server_version, client_version, server_data):
        self.entity_type = entity_type
        self.entity_id = entity_id
        self.server_version = server_version
        self.client_version = client_version
        self.server_data = server_data
        super().__init__("Sync conflict detected", code="SYNC_CONFLICT")


class SyncOperationError(SyncServiceError):
    """Error during a specific sync operation."""
    def __init__(self, operation_id, message, code="OPERATION_ERROR"):
        self.operation_id = operation_id
        super().__init__(message, code)


class SyncEntityNotFoundError(SyncServiceError):
    """Entity not found during sync."""
    def __init__(self, entity_type, entity_id):
        self.entity_type = entity_type
        self.entity_id = entity_id
        super().__init__(f"{entity_type.capitalize()} not found: {entity_id}", code="NOT_FOUND")


# =============================================================================
# Sync Service
# =============================================================================

class SyncService:
    """
    Service for handling offline-first synchronization.

    Supports:
    - Batch push operations with idempotency
    - Incremental pull with client exclusion
    - Optimistic locking for conflict detection
    - Manual conflict resolution
    """

    # -------------------------------------------------------------------------
    # Push Operations
    # -------------------------------------------------------------------------

    @staticmethod
    def push_changes(user_id, client_id, operations):
        """
        Process batch operations from client.

        Args:
            user_id: User performing the sync
            client_id: Client device identifier
            operations: List of sync operations

        Returns:
            dict with accepted, rejected, conflicts, idMapping, and syncedAt
        """
        if isinstance(user_id, str):
            user_id = uuid.UUID(user_id)

        # Validate inputs
        field_errors = {}
        try:
            client_id = validate_client_id(client_id)
        except ValueError as e:
            field_errors['clientId'] = str(e)

        try:
            operations = validate_sync_operations(operations)
        except ValueError as e:
            field_errors['operations'] = str(e)

        if field_errors:
            raise SyncValidationError(field_errors)

        accepted = []
        rejected = []
        conflicts = []
        id_mapping = {}

        for op in operations:
            result = SyncService._process_operation(user_id, client_id, op)

            if result.get('accepted'):
                accepted.append(result['data'])
                if result.get('tempId') and result.get('entityId'):
                    id_mapping[result['tempId']] = result['entityId']
            elif result.get('conflict'):
                conflicts.append(result['data'])
                rejected.append({
                    'operationId': result.get('operationId'),
                    'reason': 'CONFLICT',
                    'error': result['data'].get('message', 'Version conflict'),
                    'serverVersion': result['data'].get('serverVersion')
                })
            else:
                rejected.append(result['data'])

        server_time = datetime.utcnow().isoformat() + "Z"

        return {
            'accepted': accepted,
            'rejected': rejected,
            'conflicts': conflicts,
            'idMapping': id_mapping,
            'summary': {
                'total': len(operations),
                'accepted': len(accepted),
                'rejected': len(rejected),
                'conflicts': len(conflicts)
            },
            'serverTime': server_time,
            'syncedAt': server_time
        }

    @staticmethod
    def _process_operation(user_id, client_id, op):
        """Process a single sync operation with idempotency check."""
        operation_id = op.get('id') or op.get('operationId')
        op_type = op.get('type')
        entity_type = op.get('entity') or op.get('entityType')
        entity_id = op.get('entityId')
        temp_id = op.get('tempId')
        payload = op.get('payload') or op.get('data', {})
        version = op.get('version')

        # Validate operation structure
        try:
            if operation_id:
                operation_id = validate_operation_id(operation_id)
            op_type = validate_operation_type(op_type)
            entity_type = validate_entity_type(entity_type)
        except ValueError as e:
            return {
                'accepted': False,
                'data': {
                    'operationId': operation_id,
                    'reason': 'VALIDATION_ERROR',
                    'error': str(e)
                }
            }

        # Check idempotency - if operation already processed, return cached result
        if operation_id:
            existing = SyncService._get_cached_operation(user_id, operation_id)
            if existing:
                return SyncService._replay_operation(existing)

        # Process based on entity type and operation type
        try:
            if entity_type == 'task':
                result = SyncService._process_task_operation(
                    user_id, client_id, op_type, entity_id, temp_id, payload, version
                )
            else:  # tag
                result = SyncService._process_tag_operation(
                    user_id, client_id, op_type, entity_id, temp_id, payload, version
                )

            # Cache the operation for idempotency
            if operation_id and result.get('accepted'):
                SyncService._cache_operation(
                    user_id, operation_id, entity_type,
                    result.get('entityId'), op_type, result
                )

            result['operationId'] = operation_id
            result['tempId'] = temp_id
            return result

        except Exception as e:
            return {
                'accepted': False,
                'operationId': operation_id,
                'data': {
                    'operationId': operation_id,
                    'reason': 'INTERNAL_ERROR',
                    'error': str(e)
                }
            }

    @staticmethod
    def _process_task_operation(user_id, client_id, op_type, entity_id, temp_id, payload, version):
        """Process a task-specific operation."""
        try:
            if op_type == 'create':
                result = TaskService.create_task(user_id, payload, client_id, temp_id)
                return {
                    'accepted': True,
                    'entityId': result['task']['id'],
                    'data': {
                        'operationId': None,
                        'entityId': result['task']['id'],
                        'tempId': temp_id,
                        'entity': result['task'],
                        'version': result['task']['version']
                    }
                }

            elif op_type == 'update':
                if not entity_id:
                    raise SyncValidationError({'entityId': 'Entity ID is required for update'})

                result = TaskService.update_task(
                    user_id, entity_id, payload, version, client_id, partial=True
                )

                if result.get('conflict', {}).get('hasConflict'):
                    return {
                        'accepted': False,
                        'conflict': True,
                        'data': {
                            'entityType': 'task',
                            'entityId': entity_id,
                            'serverVersion': result['conflict']['serverVersion'],
                            'clientVersion': result['conflict']['clientVersion'],
                            'conflictFields': SyncService._detect_conflict_fields(
                                result['conflict']['serverVersion'],
                                result['conflict']['clientVersion']
                            ),
                            'message': 'Task modified by another client'
                        }
                    }

                return {
                    'accepted': True,
                    'entityId': entity_id,
                    'data': {
                        'operationId': None,
                        'entityId': entity_id,
                        'entity': result['task'],
                        'version': result['task']['version']
                    }
                }

            elif op_type == 'delete':
                if not entity_id:
                    raise SyncValidationError({'entityId': 'Entity ID is required for delete'})

                result = TaskService.delete_task(user_id, entity_id, version)
                return {
                    'accepted': True,
                    'entityId': entity_id,
                    'data': {
                        'operationId': None,
                        'entityId': entity_id,
                        'entity': result.get('task'),
                        'deletedAt': result['deletedAt'],
                        'version': result.get('task', {}).get('version')
                    }
                }

        except TaskValidationError as e:
            return {
                'accepted': False,
                'data': {
                    'operationId': None,
                    'reason': 'VALIDATION_ERROR',
                    'error': e.message,
                    'fieldErrors': e.field_errors
                }
            }
        except TaskNotFoundError as e:
            return {
                'accepted': False,
                'data': {
                    'operationId': None,
                    'reason': 'NOT_FOUND',
                    'error': e.message
                }
            }
        except TaskConflictError as e:
            return {
                'accepted': False,
                'conflict': True,
                'data': {
                    'entityType': 'task',
                    'entityId': entity_id,
                    'serverVersion': e.task,
                    'clientVersion': {'version': e.client_version},
                    'message': e.message
                }
            }
        except TaskForbiddenError as e:
            return {
                'accepted': False,
                'data': {
                    'operationId': None,
                    'reason': 'FORBIDDEN',
                    'error': e.message
                }
            }
        except TaskServiceError as e:
            return {
                'accepted': False,
                'data': {
                    'operationId': None,
                    'reason': e.code,
                    'error': e.message
                }
            }

    @staticmethod
    def _process_tag_operation(user_id, client_id, op_type, entity_id, temp_id, payload, version):
        """Process a tag-specific operation."""
        if isinstance(user_id, str):
            user_id = uuid.UUID(user_id)

        try:
            if op_type == 'create':
                # Validate tag data
                field_errors = {}
                try:
                    name = validate_tag_name(payload.get('name'))
                except ValueError as e:
                    field_errors['name'] = str(e)

                try:
                    color = validate_tag_color(payload.get('color'))
                except ValueError as e:
                    field_errors['color'] = str(e)

                if field_errors:
                    raise SyncValidationError(field_errors)

                # Check for duplicate name
                existing = db.session.query(Tag).filter(
                    Tag.user_id == user_id,
                    Tag.name == name,
                    Tag.is_deleted == False
                ).first()

                if existing:
                    return {
                        'accepted': False,
                        'data': {
                            'operationId': None,
                            'reason': 'DUPLICATE',
                            'error': f"Tag with name '{name}' already exists"
                        }
                    }

                tag = Tag(
                    user_id=user_id,
                    name=name,
                    color=color,
                    client_id=client_id
                )
                db.session.add(tag)
                db.session.commit()

                return {
                    'accepted': True,
                    'entityId': str(tag.id),
                    'data': {
                        'operationId': None,
                        'entityId': str(tag.id),
                        'tempId': temp_id,
                        'entity': tag.to_dict(),
                        'version': tag.version
                    }
                }

            elif op_type == 'update':
                if not entity_id:
                    raise SyncValidationError({'entityId': 'Entity ID is required for update'})

                tag = SyncService._get_tag_or_404(entity_id, user_id)

                if tag.is_deleted:
                    raise SyncEntityNotFoundError('tag', entity_id)

                # Check version for conflict
                if version is not None and tag.version != version:
                    return {
                        'accepted': False,
                        'conflict': True,
                        'data': {
                            'entityType': 'tag',
                            'entityId': entity_id,
                            'serverVersion': tag.to_dict(),
                            'clientVersion': payload,
                            'message': 'Tag modified by another client'
                        }
                    }

                # Update fields
                if 'name' in payload:
                    try:
                        name = validate_tag_name(payload['name'])
                        # Check for duplicate
                        existing = db.session.query(Tag).filter(
                            Tag.user_id == user_id,
                            Tag.name == name,
                            Tag.id != tag.id,
                            Tag.is_deleted == False
                        ).first()
                        if existing:
                            return {
                                'accepted': False,
                                'data': {
                                    'operationId': None,
                                    'reason': 'DUPLICATE',
                                    'error': f"Tag with name '{name}' already exists"
                                }
                            }
                        tag.name = name
                    except ValueError as e:
                        raise SyncValidationError({'name': str(e)})

                if 'color' in payload:
                    try:
                        tag.color = validate_tag_color(payload['color'])
                    except ValueError as e:
                        raise SyncValidationError({'color': str(e)})

                tag.client_id = client_id
                tag.increment_version()
                db.session.commit()

                return {
                    'accepted': True,
                    'entityId': entity_id,
                    'data': {
                        'operationId': None,
                        'entityId': entity_id,
                        'entity': tag.to_dict(),
                        'version': tag.version
                    }
                }

            elif op_type == 'delete':
                if not entity_id:
                    raise SyncValidationError({'entityId': 'Entity ID is required for delete'})

                tag = SyncService._get_tag_or_404(entity_id, user_id)

                if tag.is_deleted:
                    raise SyncEntityNotFoundError('tag', entity_id)

                # Check version for conflict
                if version is not None and tag.version != version:
                    return {
                        'accepted': False,
                        'conflict': True,
                        'data': {
                            'entityType': 'tag',
                            'entityId': entity_id,
                            'serverVersion': tag.to_dict(),
                            'clientVersion': {'version': version},
                            'message': 'Tag modified by another client'
                        }
                    }

                tag.soft_delete()
                tag.client_id = client_id
                db.session.commit()

                return {
                    'accepted': True,
                    'entityId': entity_id,
                    'data': {
                        'operationId': None,
                        'entityId': entity_id,
                        'entity': tag.to_dict(),
                        'deletedAt': tag.deleted_at.isoformat() + "Z",
                        'version': tag.version
                    }
                }

        except SyncValidationError:
            raise
        except SyncEntityNotFoundError:
            raise
        except Exception as e:
            return {
                'accepted': False,
                'data': {
                    'operationId': None,
                    'reason': 'INTERNAL_ERROR',
                    'error': str(e)
                }
            }

    # -------------------------------------------------------------------------
    # Pull Operations
    # -------------------------------------------------------------------------

    @staticmethod
    def pull_changes(user_id, client_id, last_synced_at=None, entity_types=None, limit=100):
        """
        Fetch changes since last sync, excluding changes made by requesting client.

        Args:
            user_id: User performing the sync
            client_id: Client device identifier (to exclude own changes)
            last_synced_at: ISO timestamp or datetime of last sync
            entity_types: List of entity types to include ('task', 'tag')
            limit: Maximum number of changes to return

        Returns:
            dict with changes, deletions, syncedAt, and hasMore
        """
        if isinstance(user_id, str):
            user_id = uuid.UUID(user_id)

        # Validate inputs
        field_errors = {}
        try:
            client_id = validate_client_id(client_id)
        except ValueError as e:
            field_errors['clientId'] = str(e)

        try:
            limit = validate_sync_pull_limit(limit)
        except ValueError as e:
            field_errors['limit'] = str(e)

        # Parse last_synced_at
        sync_time = None
        if last_synced_at:
            try:
                if isinstance(last_synced_at, str):
                    sync_time = validate_iso_timestamp(last_synced_at, 'lastSyncedAt')
                else:
                    sync_time = last_synced_at
            except ValueError as e:
                field_errors['lastSyncedAt'] = str(e)

        if field_errors:
            raise SyncValidationError(field_errors)

        # Default to all entity types
        if not entity_types:
            entity_types = ['task', 'tag']

        changes = {'tasks': [], 'tags': []}
        deletions = {'tasks': [], 'tags': []}
        total_count = 0
        has_more = False

        # Fetch task changes
        if 'task' in entity_types:
            task_changes, task_deletions, task_count, task_has_more = SyncService._pull_tasks(
                user_id, client_id, sync_time, limit
            )
            changes['tasks'] = task_changes
            deletions['tasks'] = task_deletions
            total_count += task_count
            has_more = has_more or task_has_more

        # Fetch tag changes
        if 'tag' in entity_types:
            remaining_limit = max(0, limit - len(changes['tasks']))
            tag_changes, tag_deletions, tag_count, tag_has_more = SyncService._pull_tags(
                user_id, client_id, sync_time, remaining_limit
            )
            changes['tags'] = tag_changes
            deletions['tags'] = tag_deletions
            total_count += tag_count
            has_more = has_more or tag_has_more

        server_time = datetime.utcnow().isoformat() + "Z"

        return {
            'changes': changes,
            'deletions': deletions,
            'metadata': {
                'serverTime': server_time,
                'hasMore': has_more,
                'changeCount': total_count,
                'oldestChange': SyncService._get_oldest_timestamp(changes),
                'newestChange': SyncService._get_newest_timestamp(changes)
            },
            'syncedAt': server_time
        }

    @staticmethod
    def _pull_tasks(user_id, client_id, sync_time, limit):
        """Pull task changes since sync_time."""
        query = db.session.query(Task).options(
            joinedload(Task.tags)
        ).filter(Task.user_id == user_id)

        # Exclude changes made by the requesting client
        query = query.filter(
            or_(Task.client_id != client_id, Task.client_id.is_(None))
        )

        # Filter by sync time
        if sync_time:
            query = query.filter(Task.updated_at > sync_time)

        # Order by updated_at to get oldest first
        query = query.order_by(Task.updated_at.asc())

        # Get one more than limit to check hasMore
        tasks = query.limit(limit + 1).all()

        has_more = len(tasks) > limit
        tasks = tasks[:limit]

        changes = []
        deletions = []

        for task in tasks:
            task_data = task.to_dict()
            if task.is_deleted:
                deletions.append({
                    'entityType': 'task',
                    'entityId': str(task.id),
                    'deletedAt': task.deleted_at.isoformat() + "Z" if task.deleted_at else None
                })
            else:
                changes.append({
                    'type': 'update' if sync_time else 'create',
                    'entity': 'task',
                    'data': task_data,
                    'changedBy': task.client_id,
                    'timestamp': task.updated_at.isoformat() + "Z" if task.updated_at else None
                })

        return changes, deletions, len(tasks), has_more

    @staticmethod
    def _pull_tags(user_id, client_id, sync_time, limit):
        """Pull tag changes since sync_time."""
        query = db.session.query(Tag).filter(Tag.user_id == user_id)

        # Exclude changes made by the requesting client
        query = query.filter(
            or_(Tag.client_id != client_id, Tag.client_id.is_(None))
        )

        # Filter by sync time
        if sync_time:
            query = query.filter(Tag.updated_at > sync_time)

        # Order by updated_at
        query = query.order_by(Tag.updated_at.asc())

        # Get one more than limit to check hasMore
        tags = query.limit(limit + 1).all()

        has_more = len(tags) > limit
        tags = tags[:limit]

        changes = []
        deletions = []

        for tag in tags:
            tag_data = tag.to_dict()
            if tag.is_deleted:
                deletions.append({
                    'entityType': 'tag',
                    'entityId': str(tag.id),
                    'deletedAt': tag.deleted_at.isoformat() + "Z" if tag.deleted_at else None
                })
            else:
                changes.append({
                    'type': 'update' if sync_time else 'create',
                    'entity': 'tag',
                    'data': tag_data,
                    'changedBy': tag.client_id,
                    'timestamp': tag.updated_at.isoformat() + "Z" if tag.updated_at else None
                })

        return changes, deletions, len(tags), has_more

    # -------------------------------------------------------------------------
    # Status Check
    # -------------------------------------------------------------------------

    @staticmethod
    def get_sync_status(user_id, client_id, last_synced_at=None):
        """
        Get sync status and pending changes count.

        Args:
            user_id: User to check status for
            client_id: Client device identifier
            last_synced_at: ISO timestamp of last sync

        Returns:
            dict with lastSyncedAt, pendingChanges, syncHealth, needsSync
        """
        if isinstance(user_id, str):
            user_id = uuid.UUID(user_id)

        # Parse last_synced_at
        sync_time = None
        if last_synced_at:
            try:
                if isinstance(last_synced_at, str):
                    sync_time = validate_iso_timestamp(last_synced_at)
                else:
                    sync_time = last_synced_at
            except ValueError:
                pass

        # Count pending task changes
        task_query = db.session.query(func.count(Task.id)).filter(
            Task.user_id == user_id,
            or_(Task.client_id != client_id, Task.client_id.is_(None))
        )
        if sync_time:
            task_query = task_query.filter(Task.updated_at > sync_time)
        pending_tasks = task_query.scalar() or 0

        # Count pending tag changes
        tag_query = db.session.query(func.count(Tag.id)).filter(
            Tag.user_id == user_id,
            or_(Tag.client_id != client_id, Tag.client_id.is_(None))
        )
        if sync_time:
            tag_query = tag_query.filter(Tag.updated_at > sync_time)
        pending_tags = tag_query.scalar() or 0

        total_pending = pending_tasks + pending_tags

        # Determine sync health
        sync_health = 'healthy'
        if sync_time:
            time_since_sync = datetime.utcnow() - sync_time.replace(tzinfo=None)
            if time_since_sync > timedelta(days=7) or total_pending > 1000:
                sync_health = 'stale'
            elif time_since_sync > timedelta(days=1) or total_pending > 100:
                sync_health = 'behind'

        needs_sync = total_pending > 0

        server_time = datetime.utcnow().isoformat() + "Z"

        return {
            'lastSyncedAt': last_synced_at,
            'serverTime': server_time,
            'pendingChanges': {
                'tasks': pending_tasks,
                'tags': pending_tags,
                'total': total_pending
            },
            'clientInfo': {
                'clientId': client_id,
                'lastSeen': server_time
            },
            'syncHealth': sync_health,
            'needsSync': needs_sync
        }

    # -------------------------------------------------------------------------
    # Conflict Resolution
    # -------------------------------------------------------------------------

    @staticmethod
    def resolve_conflict(user_id, client_id, entity_type, entity_id, resolution,
                         local_version=None, merged_data=None, server_version=None):
        """
        Resolve a sync conflict.

        Args:
            user_id: User resolving the conflict
            client_id: Client device identifier
            entity_type: 'task' or 'tag'
            entity_id: Entity UUID
            resolution: 'use-local', 'use-remote', or 'merge'
            local_version: Client's version data (for use-local and merge)
            merged_data: Merged data (for merge resolution)
            server_version: Expected server version number

        Returns:
            dict with success, entity, newVersion
        """
        if isinstance(user_id, str):
            user_id = uuid.UUID(user_id)

        # Validate inputs
        field_errors = {}
        try:
            entity_type = validate_entity_type(entity_type)
        except ValueError as e:
            field_errors['entityType'] = str(e)

        try:
            entity_id = validate_uuid(entity_id, 'entityId')
        except ValueError as e:
            field_errors['entityId'] = str(e)

        try:
            resolution = validate_resolution_strategy(resolution)
        except ValueError as e:
            field_errors['resolution'] = str(e)

        try:
            client_id = validate_client_id(client_id)
        except ValueError as e:
            field_errors['clientId'] = str(e)

        if field_errors:
            raise SyncValidationError(field_errors)

        # Validate resolution-specific requirements
        if resolution == 'use-local' and not local_version:
            raise SyncValidationError({'localVersion': 'Local version data is required for use-local resolution'})

        if resolution == 'merge' and not merged_data:
            raise SyncValidationError({'mergedData': 'Merged data is required for merge resolution'})

        # Process resolution based on entity type
        if entity_type == 'task':
            return SyncService._resolve_task_conflict(
                user_id, client_id, entity_id, resolution, local_version, merged_data
            )
        else:
            return SyncService._resolve_tag_conflict(
                user_id, client_id, entity_id, resolution, local_version, merged_data
            )

    @staticmethod
    def _resolve_task_conflict(user_id, client_id, entity_id, resolution, local_version, merged_data):
        """Resolve a task conflict."""
        task = TaskService._get_task_or_404(entity_id)
        TaskService._check_ownership(task, user_id)

        if resolution == 'use-remote':
            # Keep server version - no changes needed
            return {
                'success': True,
                'entity': task.to_dict(),
                'version': task.version,
                'message': 'Kept server version'
            }

        elif resolution == 'use-local':
            # Apply local version
            data_to_apply = local_version
            # print(f"local version is: {local_version}")
            result = TaskService.update_task(
                user_id, entity_id, data_to_apply,
                task.version,  # Use current server version to avoid conflict
                client_id, partial=True
            )
            return {
                'success': True,
                'entity': result['task'],
                'version': result['task']['version'],
                'message': 'Applied local version'
            }

        else:  # merge
            # Apply merged data
            # print(f"merged data: {merged_data}")
            result = TaskService.update_task(
                user_id, entity_id, merged_data,
                task.version,  # Use current server version
                client_id, partial=True
            )
            return {
                'success': True,
                'entity': result['task'],
                'version': result['task']['version'],
                'message': 'Applied merged version'
            }

    @staticmethod
    def _resolve_tag_conflict(user_id, client_id, entity_id, resolution, local_version, merged_data):
        """Resolve a tag conflict."""
        tag = SyncService._get_tag_or_404(entity_id, user_id)

        if resolution == 'use-remote':
            # Keep server version
            return {
                'success': True,
                'entity': tag.to_dict(),
                'version': tag.version,
                'message': 'Kept server version'
            }

        elif resolution == 'use-local':
            data_to_apply = local_version
        else:  # merge
            data_to_apply = merged_data

        # Apply the data
        if 'name' in data_to_apply:
            try:
                name = validate_tag_name(data_to_apply['name'])
                # Check for duplicate
                existing = db.session.query(Tag).filter(
                    Tag.user_id == user_id,
                    Tag.name == name,
                    Tag.id != tag.id,
                    Tag.is_deleted == False
                ).first()
                if existing:
                    raise SyncServiceError(f"Tag with name '{name}' already exists", code="DUPLICATE")
                tag.name = name
            except ValueError as e:
                raise SyncValidationError({'name': str(e)})

        if 'color' in data_to_apply:
            try:
                tag.color = validate_tag_color(data_to_apply['color'])
            except ValueError as e:
                raise SyncValidationError({'color': str(e)})

        tag.client_id = client_id
        tag.increment_version()
        db.session.commit()

        return {
            'success': True,
            'entity': tag.to_dict(),
            'version': tag.version,
            'message': f'Applied {"local" if resolution == "use-local" else "merged"} version'
        }

    # -------------------------------------------------------------------------
    # Full Sync
    # -------------------------------------------------------------------------

    @staticmethod
    def full_sync(user_id, client_id, last_synced_at=None, push_operations=None,
                  pull_entity_types=None, pull_limit=100):
        """
        Perform full bidirectional sync (push + pull in single request).

        Args:
            user_id: User performing the sync
            client_id: Client device identifier
            last_synced_at: ISO timestamp of last sync
            push_operations: List of operations to push
            pull_entity_types: Entity types to pull
            pull_limit: Max items to pull

        Returns:
            dict with push results, pull results, and syncedAt
        """
        if isinstance(user_id, str):
            user_id = uuid.UUID(user_id)

        push_result = None
        pull_result = None

        # Execute push first
        if push_operations:
            push_result = SyncService.push_changes(user_id, client_id, push_operations)

        # Then execute pull
        pull_result = SyncService.pull_changes(
            user_id, client_id, last_synced_at, pull_entity_types, pull_limit
        )

        server_time = datetime.utcnow().isoformat() + "Z"

        return {
            'push': push_result or {
                'accepted': [],
                'rejected': [],
                'conflicts': [],
                'summary': {'total': 0, 'accepted': 0, 'rejected': 0, 'conflicts': 0}
            },
            'pull': pull_result,
            'syncCompleted': True,
            'serverTime': server_time,
            'syncedAt': server_time
        }

    # -------------------------------------------------------------------------
    # Helper Methods
    # -------------------------------------------------------------------------

    @staticmethod
    def _get_tag_or_404(tag_id, user_id):
        """Get tag by ID or raise error."""
        if isinstance(tag_id, str):
            try:
                tag_id = uuid.UUID(tag_id)
            except ValueError:
                raise SyncEntityNotFoundError('tag', tag_id)

        if isinstance(user_id, str):
            user_id = uuid.UUID(user_id)

        tag = db.session.query(Tag).filter(
            Tag.id == tag_id,
            Tag.user_id == user_id
        ).first()

        if not tag:
            raise SyncEntityNotFoundError('tag', str(tag_id))

        return tag

    @staticmethod
    def _get_cached_operation(user_id, operation_id):
        """Check if operation was already processed (idempotency)."""
        return db.session.query(SyncOperation).filter(
            SyncOperation.user_id == user_id,
            SyncOperation.operation_id == operation_id
        ).first()

    @staticmethod
    def _cache_operation(user_id, operation_id, entity_type, entity_id, operation_type, result):
        """Cache processed operation for idempotency."""
        try:
            sync_op = SyncOperation(
                user_id=user_id,
                operation_id=operation_id,
                entity_type=entity_type,
                entity_id=uuid.UUID(entity_id) if entity_id else None,
                operation_type=operation_type,
                result=json.dumps(result.get('data', {}))
            )
            db.session.add(sync_op)
            db.session.commit()
        except Exception:
            # Don't fail the operation if caching fails
            db.session.rollback()

    @staticmethod
    def _replay_operation(cached_op):
        """Replay a cached operation result."""
        try:
            cached_data = json.loads(cached_op.result) if cached_op.result else {}
        except json.JSONDecodeError:
            cached_data = {}

        return {
            'accepted': True,
            'entityId': str(cached_op.entity_id) if cached_op.entity_id else None,
            'operationId': cached_op.operation_id,
            'data': cached_data,
            'replayed': True
        }

    @staticmethod
    def _detect_conflict_fields(server_version, client_version):
        """Detect which fields are in conflict."""
        conflict_fields = []
        if isinstance(server_version, dict) and isinstance(client_version, dict):
            for key in client_version:
                if key in server_version and server_version.get(key) != client_version.get(key):
                    conflict_fields.append(key)
        return conflict_fields

    @staticmethod
    def _get_oldest_timestamp(changes):
        """Get the oldest timestamp from changes."""
        timestamps = []
        for entity_changes in changes.values():
            for change in entity_changes:
                if change.get('timestamp'):
                    timestamps.append(change['timestamp'])
        return min(timestamps) if timestamps else None

    @staticmethod
    def _get_newest_timestamp(changes):
        """Get the newest timestamp from changes."""
        timestamps = []
        for entity_changes in changes.values():
            for change in entity_changes:
                if change.get('timestamp'):
                    timestamps.append(change['timestamp'])
        return max(timestamps) if timestamps else None
