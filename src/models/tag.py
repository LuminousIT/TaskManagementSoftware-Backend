import uuid 
from sqlalchemy.orm import Mapped, mapped_column, relationship 
from sqlalchemy import String, Text, DateTime, Date, Boolean, Integer, ForeignKey, CheckConstraint, UniqueConstraint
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

    user: Mapped['User'] = relationship('User', back_populates='tags')
    tasks: Mapped[list['Task']] = relationship(
        'Task',
        secondary='task_tags',
        back_populates='tags'
    )

    __table_args__ = (
        UniqueConstraint('user_id', 'name', name='uq_tags_user_name'),
    )

    def to_dict(self):
        """
        Docstring for to_dict
        
        :param self: Description
        """
        return {
            'id': str(self.id),
            'userId': str(self.user_id),
            'name': self.name,
            'color': self.color,
            "createdAt": self.created_at.isoformat() if self.created_at else None,
            "updatedAt": self.updated_at.isoformat() if self.updated_at else None
        }
    
    def __repr__(self):
        return f"<Tag {self.name}>"