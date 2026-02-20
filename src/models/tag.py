import uuid 
from sqlalchemy.orm import Mapped, mapped_column, relationship 
from sqlalchemy import String, Text, DateTime, Date, Boolean, Integer, ForeignKey, CheckConstraint, UniqueConstraint, Index
from sqlalchemy.dialects.postgresql import UUID 
from typing import Optional, TYPE_CHECKING

from datetime import datetime, date

from src.database import db

if TYPE_CHECKING:
    from src.models.user import User

class Tag(db.Model):
    """
    Docstring for Tag
    """
    __tablename__ = 'tags'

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

    name: Mapped[str] = mapped_column(
        String(50),
        nullable=False 
    )

    color: Mapped[str] = mapped_column(
        String(7),
        nullable=False,
        default='#808080'
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=datetime.utcnow
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=datetime.utcnow,
        onupdate=datetime.utcnow
    )

    # Sync fields
    version: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=1
    )

    last_synced_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True
    )

    client_id: Mapped[Optional[str]] = mapped_column(
        String(100),
        nullable=True
    )

    # Soft delete fields
    is_deleted: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False
    )

    deleted_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True
    )

    user: Mapped['User'] = relationship('User', back_populates='tags')
    tasks: Mapped[list['Task']] = relationship(
        'Task',
        secondary='task_tags',
        back_populates='tags'
    )

    __table_args__ = (
        UniqueConstraint('user_id', 'name', name='uq_tags_user_name'),
        Index('idx_tags_updated', 'updated_at'),
        Index('idx_tags_user_sync', 'user_id', 'updated_at', 'is_deleted'),
    )

    def to_dict(self):
        """
        Serialize tag to dictionary with camelCase keys.
        """
        return {
            'id': str(self.id),
            'userId': str(self.user_id),
            'name': self.name,
            'color': self.color,
            'createdAt': self.created_at.isoformat() if self.created_at else None,
            'updatedAt': self.updated_at.isoformat() if self.updated_at else None,
            'version': self.version,
            'lastSyncedAt': self.last_synced_at.isoformat() if self.last_synced_at else None,
            'clientId': self.client_id,
            'isDeleted': self.is_deleted,
            'deletedAt': self.deleted_at.isoformat() if self.deleted_at else None
        }

    def increment_version(self):
        """Increment version for optimistic locking."""
        self.version += 1

    def soft_delete(self):
        """Mark tag as deleted without removing from database."""
        self.is_deleted = True
        self.deleted_at = datetime.utcnow()
        self.increment_version()

    def restore(self):
        """Restore a soft-deleted tag."""
        self.is_deleted = False
        self.deleted_at = None
        self.increment_version()

    def __repr__(self):
        return f"<Tag {self.name}>"