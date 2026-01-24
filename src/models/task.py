import uuid 
from sqlalchemy.orm import Mapped, mapped_column, relationship 
from sqlalchemy import String, Text, DateTime, Date, Boolean, Integer, ForeignKey, CheckConstraint, Index
from sqlalchemy.dialects.postgresql import UUID 
from typing import Optional, TYPE_CHECKING

from datetime import datetime, date

from src.database import db

if TYPE_CHECKING:
    from src.models.user import User
    from src.models.tag import Tag 

TASK_STATUSES = ('todo', 'in-progress', 'done')
TASK_PRIORITIES = ("low", 'medium', 'high', 'urgent')

PRIORITY_ORDER = {"low": 1, "medium": 2, "high": 3, "urgent": 4}

STATUS_ORDER = {"todo": 1, "in-progress": 2, "done": 3}

class Task(db.Model):
    __tablename__ = "tasks"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4
    )

    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey('users.id', ondelete="CASCADE"),
        nullable=False,
        index=True 
    )

    title: Mapped[str] = mapped_column(
        String(255),
        nullable=False 
    )

    description: Mapped[str] = mapped_column(
        Text,
        nullable=False
    )

    status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default='todo'
    )

    priority: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default='medium'
    )

    due_date: Mapped[Optional[date]] = mapped_column(
        Date,
        nullable=True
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

    is_deleted: Mapped[bool] = mapped_column(
        Boolean, 
        nullable=False,
        default=False
    )

    deleted_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True
    )


    version: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=1
    )

    last_synced_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True
    )

    client_id: Mapped[str] = mapped_column(
        String(100),
        nullable=False
    )

    #relationships 
    user: Mapped['User'] = relationship('User', back_populates='tasks')
    tags: Mapped[list['Tag']] = relationship(
        'Tag',
        secondary='task_tags',
        back_populates='tasks'
    )

    __table_args__ = (
        CheckConstraint(
            "status IN ('todo', 'in-progress', 'done')",
            name='valid_status'
        ),
        CheckConstraint(
            "priority IN ('low', 'medium', 'high', 'urgent')",
            name="valid_priority"
        ),
        CheckConstraint(
            "LENGTH(TRIM(title)) > 0",
            name="title_not_empty"
        ),
        Index('idx_tasks_user_active', 'user_id', 'is_deleted', postgresql_where=(~is_deleted)),
        Index('idx_tasks_status', 'status', postgresql_where=(~is_deleted)),
        Index('idx_tasks_priority', 'priority', postgresql_where=(~is_deleted)),
        Index('idx_tasks_due_date', 'due_date', postgresql_where=(~is_deleted)),
        Index('idx_tasks_created', 'created_at'),
        Index('idx_tasks_updated', 'updated_at'),
        Index('idx_tasks_user_status', 'user_id', 'status', 'updated_at'),
        Index('idx_tasks_user_sync', 'user_id', 'updated_at', 'is_deleted'),
    )

    def to_dict(self, include_tags=True):
        """
        Docstring for to_dict
        
        :param self: Description
        :param include_tags: Description
        """
        data = {
            "id": str(self.id),
            "userId": str(self.user_id),
            "title": self.title,
            "description": self.description,
            "status": self.status,
            "priority": self.priority,
            "dueDate": self.due_date.isoformat() if self.due_date else None,
            "createdAt": self.created_at.isoformat() if self.created_at else None,
            "updatedAt": self.updated_at.isoformat() if self.updated_at else None,
            "isDeleted": self.is_deleted,
            "deletedAt": self.deleted_at.isoformat() if self.deleted_at else None,
            "version": self.version,
            "lastSyncedAt": self.last_synced_at.isoformat() if self.last_synced_at else None,
            "clientId": self.client_id
        }

        if include_tags:
            data['tags'] = [tag.to_dict() for tag in self.tags]

        return data 
    
    def increment_version(self):
        self.version += 1

    def soft_delete(self):
        self.is_deleted = True 
        self.deleted_at = datetime.utcnow()
        self.increment_version()

    def restore(self):
        self.is_deleted = False 
        self.deleted_at = None 
        self.increment_version()

    def __repr__(self):
        return f'<Task {self.title[:30]}...>' if len(self.title) > 30 else f'<Task {self.title}>'