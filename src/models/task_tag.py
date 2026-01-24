import uuid 
from sqlalchemy.orm import Mapped, mapped_column, relationship 
from sqlalchemy import String, Text, DateTime, Date, Boolean, Integer, ForeignKey, CheckConstraint, UniqueConstraint
from sqlalchemy.dialects.postgresql import UUID 
from typing import Optional, TYPE_CHECKING

from datetime import datetime, date

from src.database import db

if TYPE_CHECKING:
    from src.models.user import User


class TaskTag(db.Model):
    """
    Docstring for TaskTag
    """

    __tablename__ = "task_tags"

    task_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey('tasks.id', ondelete="CASCADE"),
        primary_key=True
    )

    tag_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey('tags.id', ondelete="CASCADE"),
        primary_key=True 
    )

    def __repr__(self):
        return f"<TaskTag task={self.task_id} tag={self.tag_id}>"