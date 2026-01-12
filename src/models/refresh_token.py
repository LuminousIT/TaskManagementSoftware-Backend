import uuid 
from datetime import datetime 
from sqlalchemy import String, DateTime, ForeignKey 
from sqlalchemy.dialects.postgresql import UUID 
from sqlalchemy.orm import Mapped, mapped_column, relationship 
from typing import Optional 

from src.database import db 

class RefreshToken(db.Model):
    """Refresh token tracking model"""
    __tablename__ = "refresh_tokens"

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

    token_id: Mapped[str] = mapped_column(
        String(100),
        unique=True,
        nullable=False,
        index=True 
    )

    token_family: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
        index=True
    )

    issued_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=datetime.utcnow
    )

    expires_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        index=True
    )

    revoked_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True
    )

    used_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True 
    )

    ip_address:Mapped[Optional[str]] = mapped_column(
        String(45),
        nullable=True 
    )

    user_agent: Mapped[Optional[str]] = mapped_column(
        String(500),
        nullable=True 
    )

    user = relationship('User', back_populates="refresh_tokens")

    def is_valid(self):
        """Check if token is still valid"""
        now = datetime.utcnow()
        return (
            self.revoked_at is None and self.used_at is None and self.expires_at > now
        )
    
    def is_used(self):
        """check if token has been used rotation"""
        return self.used_at is not None 
    
    def is_revoked(self):
        """
        Docstring for is_revoked
        
        :param self: Description
        """
        return self.revoked_at is not None 
    
    def is_expired(self):
        return datetime.utcnow() > self.expires_at 
    
    def revoke(self):
        self.revoked_at = datetime.utcnow()

    def mark_used(self):
        self.used_at = datetime.utcnow()

    def __repr__(self):
        return f"<RefreshToken {self.token_id} for user {self.user_id}>"