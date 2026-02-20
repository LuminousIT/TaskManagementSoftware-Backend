import uuid
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy import String, Text, DateTime, ForeignKey, UniqueConstraint, Index
from sqlalchemy.dialects.postgresql import UUID
from typing import Optional

from datetime import datetime

from src.database import db


class SyncOperation(db.Model):
    """
    Tracks processed sync operations for idempotency.

    When a client sends an operation with an operation_id, we check if it's
    already been processed. If so, we return the cached result instead of
    reprocessing it. This prevents duplicate operations from being applied
    when clients retry requests.
    """
    __tablename__ = 'sync_operations'

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4
    )

    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey('users.id', ondelete='CASCADE'),
        nullable=False,
        index=True
    )

    # Client-provided unique operation ID for idempotency
    operation_id: Mapped[str] = mapped_column(
        String(100),
        nullable=False
    )

    # Type of entity: 'task' or 'tag'
    entity_type: Mapped[str] = mapped_column(
        String(20),
        nullable=False
    )

    # The resulting entity ID (server-assigned for creates)
    entity_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        nullable=True
    )

    # Type of operation: 'create', 'update', 'delete'
    operation_type: Mapped[str] = mapped_column(
        String(20),
        nullable=False
    )

    # Cached JSON result for replay on duplicate requests
    result: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True
    )

    # When the operation was processed
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=datetime.utcnow
    )

    __table_args__ = (
        # Ensure operation_id is unique per user
        UniqueConstraint('user_id', 'operation_id', name='uq_sync_operations_user_op'),
        # Index for cleanup queries (delete old operations)
        Index('idx_sync_operations_created', 'created_at'),
    )

    def to_dict(self):
        """Serialize sync operation to dictionary."""
        return {
            'id': str(self.id),
            'userId': str(self.user_id),
            'operationId': self.operation_id,
            'entityType': self.entity_type,
            'entityId': str(self.entity_id) if self.entity_id else None,
            'operationType': self.operation_type,
            'createdAt': self.created_at.isoformat() if self.created_at else None
        }

    def __repr__(self):
        return f"<SyncOperation {self.operation_id} ({self.operation_type} {self.entity_type})>"
