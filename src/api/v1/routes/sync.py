"""
Sync API Routes

Provides endpoints for offline-first synchronization:
- POST /sync/push - Upload local changes
- POST /sync/pull - Download remote changes
- GET /sync/status - Check sync status
- POST /sync/resolve - Resolve conflicts
- POST /sync/full - Combined push + pull
"""
from flask import request, jsonify

from src.services.sync_service import (
    SyncService,
    SyncServiceError,
    SyncValidationError,
    SyncConflictError,
    SyncEntityNotFoundError
)

from src.utils.responses import (
    success_response,
    error_response,
    validation_error_response
)

from src.api.middleware.auth import token_required


def register_routes(bp):
    """Register sync routes on the blueprint."""

    @bp.route("/sync/push", methods=["POST"])
    @token_required
    def sync_push(current_user):
        """
        Upload local changes to server.

        Request Body:
        {
            "clientId": "device-identifier",
            "operations": [
                {
                    "id": "operation-uuid",
                    "type": "create|update|delete",
                    "entity": "task|tag",
                    "entityId": "uuid",  // for update/delete
                    "tempId": "temp-id", // for create
                    "payload": { ... },
                    "version": 1         // for update/delete
                }
            ]
        }
        """
        user_id = current_user['sub']
        data = request.get_json()

        if not data:
            return error_response(
                "INVALID_REQUEST",
                "Request body is required",
                status_code=400
            )

        client_id = data.get('clientId')
        operations = data.get('operations', [])

        try:
            result = SyncService.push_changes(
                user_id=user_id,
                client_id=client_id,
                operations=operations
            )
            return success_response(result)

        except SyncValidationError as e:
            return validation_error_response(e.field_errors)

        except SyncServiceError as e:
            if e.code == "PAYLOAD_TOO_LARGE":
                return error_response(e.code, e.message, status_code=413)
            return error_response(e.code, e.message, status_code=400)

        except Exception as e:
            return error_response(
                "INTERNAL_ERROR",
                "An unexpected error occurred",
                status_code=500
            )

    @bp.route("/sync/pull", methods=["POST"])
    @token_required
    def sync_pull(current_user):
        """
        Download changes from server since last sync.

        Request Body:
        {
            "clientId": "device-identifier",
            "lastSyncedAt": "2024-01-20T10:00:00Z",
            "entities": ["task", "tag"],  // optional filter
            "limit": 100                   // optional, default 100
        }
        """
        user_id = current_user['sub']
        data = request.get_json()

        if not data:
            return error_response(
                "INVALID_REQUEST",
                "Request body is required",
                status_code=400
            )

        client_id = data.get('clientId')
        last_synced_at = data.get('lastSyncedAt')
        entity_types = data.get('entities') or data.get('entityTypes')
        limit = data.get('limit', 100)

        try:
            result = SyncService.pull_changes(
                user_id=user_id,
                client_id=client_id,
                last_synced_at=last_synced_at,
                entity_types=entity_types,
                limit=limit
            )
            return success_response(result)

        except SyncValidationError as e:
            return validation_error_response(e.field_errors)

        except SyncServiceError as e:
            return error_response(e.code, e.message, status_code=400)

        except Exception as e:
            return error_response(
                "INTERNAL_ERROR",
                "An unexpected error occurred",
                status_code=500
            )

    @bp.route("/sync/status", methods=["GET"])
    @token_required
    def sync_status(current_user):
        """
        Check sync status and pending changes count.

        Query Parameters:
        - clientId: Client device identifier (required)
        - lastSyncedAt: ISO timestamp of last sync (optional)
        """
        user_id = current_user['sub']

        client_id = request.args.get('clientId')
        last_synced_at = request.args.get('lastSyncedAt')

        if not client_id:
            return error_response(
                "VALIDATION_ERROR",
                "clientId query parameter is required",
                status_code=400
            )

        try:
            result = SyncService.get_sync_status(
                user_id=user_id,
                client_id=client_id,
                last_synced_at=last_synced_at
            )
            return success_response(result)

        except SyncValidationError as e:
            return validation_error_response(e.field_errors)

        except SyncServiceError as e:
            return error_response(e.code, e.message, status_code=400)

        except Exception as e:
            return error_response(
                "INTERNAL_ERROR",
                "An unexpected error occurred",
                status_code=500
            )

    @bp.route("/sync/resolve", methods=["POST"])
    @token_required
    def sync_resolve(current_user):
        """
        Submit conflict resolution decision.

        Request Body:
        {
            "clientId": "device-identifier",
            "entityType": "task|tag",
            "entityId": "uuid",
            "resolution": "use-local|use-remote|merge",
            "localVersion": { ... },  // required for use-local
            "mergedData": { ... },    // required for merge
            "serverVersion": 3        // expected server version
        }
        """
        user_id = current_user['sub']
        data = request.get_json()

        if not data:
            return error_response(
                "INVALID_REQUEST",
                "Request body is required",
                status_code=400
            )

        client_id = data.get('clientId')
        entity_type = data.get('entityType')
        entity_id = data.get('entityId')
        resolution = data.get('resolution')
        local_version = data.get('localVersion')
        merged_data = data.get('mergedData')
        server_version = data.get('serverVersion')

        try:
            result = SyncService.resolve_conflict(
                user_id=user_id,
                client_id=client_id,
                entity_type=entity_type,
                entity_id=entity_id,
                resolution=resolution,
                local_version=local_version,
                merged_data=merged_data,
                server_version=server_version
            )
            return success_response(result)

        except SyncValidationError as e:
            return validation_error_response(e.field_errors)

        except SyncEntityNotFoundError as e:
            return error_response(
                "NOT_FOUND",
                e.message,
                status_code=404
            )

        except SyncConflictError as e:
            return error_response(
                e.code,
                e.message,
                details={
                    'entityType': e.entity_type,
                    'entityId': e.entity_id,
                    'serverVersion': e.server_version,
                    'clientVersion': e.client_version
                },
                status_code=409
            )

        except SyncServiceError as e:
            return error_response(e.code, e.message, status_code=400)

        except Exception as e:
            return error_response(
                "INTERNAL_ERROR",
                "An unexpected error occurred",
                status_code=500
            )

    @bp.route("/sync/full", methods=["POST"])
    @token_required
    def sync_full(current_user):
        """
        Perform full bidirectional sync (push + pull in single request).

        Request Body:
        {
            "clientId": "device-identifier",
            "lastSyncedAt": "2024-01-20T10:00:00Z",
            "push": {
                "operations": [ ... ]
            },
            "pull": {
                "entities": ["task", "tag"],
                "limit": 100
            }
        }
        """
        user_id = current_user['sub']
        data = request.get_json()

        if not data:
            return error_response(
                "INVALID_REQUEST",
                "Request body is required",
                status_code=400
            )

        client_id = data.get('clientId')
        last_synced_at = data.get('lastSyncedAt')

        # Get push operations
        push_data = data.get('push', {})
        push_operations = push_data.get('operations', [])

        # Get pull config
        pull_data = data.get('pull', {})
        pull_entity_types = pull_data.get('entities') or pull_data.get('entityTypes')
        pull_limit = pull_data.get('limit', 100)

        try:
            result = SyncService.full_sync(
                user_id=user_id,
                client_id=client_id,
                last_synced_at=last_synced_at,
                push_operations=push_operations,
                pull_entity_types=pull_entity_types,
                pull_limit=pull_limit
            )
            return success_response(result)

        except SyncValidationError as e:
            return validation_error_response(e.field_errors)

        except SyncServiceError as e:
            if e.code == "PAYLOAD_TOO_LARGE":
                return error_response(e.code, e.message, status_code=413)
            return error_response(e.code, e.message, status_code=400)

        except Exception as e:
            return error_response(
                "INTERNAL_ERROR",
                "An unexpected error occurred",
                status_code=500
            )
