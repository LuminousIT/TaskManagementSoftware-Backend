import uuid 
from datetime import datetime 
from sqlalchemy import String, DateTime 
from sqlalchemy.dialects.postgresql import UUID 
from sqlalchemy.orm import Mapped, mapped_column, relationship 
from typing import Optional 

from src.database import db 

class User(db.Model):
    """User account model"""

    __tablename__ = "users"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4
    )

    email: Mapped[str] = mapped_column(
        String(255),
        unique=True,
        nullable=False,
        index=True
    )

    password_hash: Mapped[str] = mapped_column(
        String(255),
        nullable=False
    )

    name:Mapped[str] = mapped_column(
        String(100),
        nullable=False 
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

    refresh_tokens = relationship(
        'RefreshToken',
        back_populates="user",
        cascade="all, delete-orphan",
        lazy='dynamic'
    )

    tasks = relationship(
        'Task',
        back_populates='user',
        cascade="all, delete-orphan",
        lazy='dynamic'
    )

    tags = relationship(
        'Tag',
        back_populates='user',
        cascade='all, delete-orphan',
        lazy='dynamic'
    )

    def to_dict(self, include_timestamps=True):
        """
        Docstring for to_dict
        
        :param self: Description
        :param include_timestamps: Description
        """
        data = {
            "id": str(self.id),
            "email": self.email,
            "name": self.name 
        }

        if include_timestamps:
            data.update({
                "createdAt": self.created_at.isoformat() if self.created_at else None,
                "updatedAt": self.updated_at.isoformat() if self.updated_at else None 
            })

        return data 
    
    def __repr__(self):
        return f"<User {self.email}>"