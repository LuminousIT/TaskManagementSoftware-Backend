import uuid 
from datetime import datetime 
from sqlalchemy import String, DateTime, Boolean 
from sqlalchemy.dialects.postgresql import UUID 
from sqlalchemy.orm import Mapped, mapped_column, relationship 
from typing import Optional 

from src.database import db 

class LoginAttempt(db.Model):
    """Login attempt tracking model"""

    __tablename__ = "login_attempts"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4
    )

    email: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
        index=True 
    )

    ip_address: Mapped[str] = mapped_column(
        String(45),
        nullable=False,
        index=True 
    )

    attempted_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=datetime.utcnow,
        index=True 
    )

    success: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False 
    )

    def __repr__(self):
        status = "success" if self.success else "failed"
        return f"<LoginAttempt {self.email} from {self.ip_address} - {status}>"