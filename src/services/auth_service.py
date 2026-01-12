import uuid 
from datetime import datetime, timedelta 
from flask import current_app 

from src.database import db 
from src.models import User, RefreshToken, LoginAttempt 
from src.utils.password_utils import hash_password, verify_password 
from src.utils.jwt_utils import (
    generate_access_token,
    generate_refresh_token,
    verify_refresh_token
)
from src.utils.validators import validate_email, validate_password, validate_required_string

class AuthServiceError(Exception):
    """Base exception for auth service errors"""
    def __init__(self, message, code="AUTH_ERROR"):
        self.message = message 
        self.code = code 
        super().__init__(message) 

class ValidationError(AuthServiceError):
    """Validation error with field details"""
    def __init__(self, field_errors):
        self.field_errors = field_errors 
        super().__init__("Validation failed", code="VALIDATION_ERROR")

class RateLimitError(AuthServiceError):
    """Rate Limit exceeded"""
    def __init__(self, retry_after=None):
        self.retry_after = retry_after
        super().__init__("Too many login attempts", code="RATE_LIMIT_EXCEEDED")

class AuthService:
    """Auth service handling all auth ops"""

    @staticmethod 
    def register(email, password, name, ip_address=None, user_agent=None):
        """
        Docstring for register
        
        :param email: Description
        :param password: Description
        :param name: Description
        :param ip_address: Description
        :param user_agent: Description
        """

        field_errors = {}

        try:
            email = validate_email(email)
        except ValueError as e:
            field_errors["email"] = str(e)

        try:
            validate_password(password)
        except ValueError as e:
            field_errors["password"] = str(e)

        try:
            name = validate_required_string(name, "Name", min_length=1, max_length=100)
        except ValueError as e:
            field_errors['name'] = str(e)

        if field_errors:
            raise ValidationError(field_errors)
        
        existing_user = db.session.query(User).filter_by(email=email).first()
        if existing_user:
            raise AuthServiceError("Email already registered", code="EMAIL_EXISTS")
        
        user = User(
            email=email,
            password_hash=hash_password(password),
            name=name
        )
        db.session.add(user)
        db.session.flush()

        access_token, access_expires = generate_access_token(
            str(user.id), user.email,  user.name 
        )

        token_id = str(uuid.uuid4())
        family_id = str(uuid.uuid4())

        refresh_token_str, refresh_expires = generate_refresh_token(
            str(user.id), token_id, family_id
        )

        refresh_token = RefreshToken(
            user_id=user.id,
            token_id=token_id,
            token_family=family_id,
            expires_at=datetime.utcnow() + timedelta(seconds=refresh_expires),
            ip_address=ip_address,
            user_agent=user_agent
        )

        db.session.add(refresh_token)
        db.session.commit()

        return {
            "user": user.to_dict(),
            "access_token": access_token,
            "access_expires_in": access_expires,
            "refresh_token": refresh_token_str,
            "refresh_expires_in": refresh_expires
        }
    
    @staticmethod 
    def login(email, password, remember_me=False, ip_address=None, user_agent=None):
        """
        Docstring for login
        
        :param email: Description
        :param password: Description
        :param remember_me: Description
        :param ip_address: Description
        :param user_agent: Description
        """

        try: 
            email = validate_email(email)
        except ValueError as e:
            raise AuthServiceError("Invalid Credentials", code="INVALID_CREDENTIALS")
        
        if AuthService._is_rate_limited(email, ip_address):
            raise RateLimitError(retry_after=900)
        
        user = db.session.query(User).filter_by(email=email).first()

        if not user or not verify_password(password, user.password_hash):
            AuthService._log_login_attempt(email, ip_address, success=False)
            raise AuthServiceError("Invalid Credentials", code="INVALID_CREDENTIALS")
        
        AuthService._log_login_attempt(email, ip_address, success=True)

        access_token, access_expires = generate_access_token(
            str(user.id), user.email, user.name 
        )

        token_id = str(uuid.uuid4())
        family_id = str(uuid.uuid4())
        refresh_token_str, refresh_expires = generate_refresh_token(
            str(user.id), token_id, family_id, remember_me=remember_me
        )

        refresh_token = RefreshToken(
            user_id=user.id,
            token_id=token_id,
            token_family=family_id,
            expires_at=datetime.utcnow() + timedelta(seconds=refresh_expires),
            ip_address=ip_address,
            user_agent=user_agent
        )
        db.session.add(refresh_token)
        db.session.commit()

        return {
            "user": user.to_dict(),
            "access_token": access_token,
            "access_expires_in": access_expires,
            "refresh_token": refresh_token_str,
            "refresh_expires_in": refresh_expires
        }
    
    @staticmethod 
    def logout(token_id):
        """
        Docstring for logout
        
        :param token_id: Description
        """
        token = db.session.query(RefreshToken).filter_by(token_id=token_id).first()

        if token:
            token.revoke()
            db.session.commit()
            return True 
        
        return False 
    
    @staticmethod 
    def logout_all(user_id):
        """
        Docstring for logout_all
        
        :param user_id: Description
        """
        now = datetime.utcnow()

        count = db.session.query(RefreshToken).filter(
            RefreshToken.user_id == user_id,
            RefreshToken.revoked_at.is_(None)
        ).update({'revoked_at': now})

        db.session.commit()
        return count
    
    @staticmethod
    def refresh_access_token(refresh_token_str, ip_address=None, user_agent=None):
        """
        Docstring for refresh_access_token
        
        :param refresh_token_str: Description
        :param ip_address: Description
        :param user_agent: Description
        """
        try:
            payload = verify_refresh_token(refresh_token_str)
        except Exception:
            raise AuthServiceError("Invalid refresh token", code="INVALID_TOKEN")
        
        token_id = payload.get("jti")
        family_id = payload.get("family")
        user_id = payload.get("sub")

        stored_token = db.session.query(RefreshToken).filter_by(token_id=token_id).first()

        if not stored_token:
            raise AuthServiceError("Token not found", code="TOKEN_NOT_FOUND")
        
        if stored_token.is_used():
            AuthService._revoke_token_family(family_id)
            raise AuthServiceError(
                "Token resuse detected - all sessions revoked",
                code="TOKEN_REUSE_DETECTED"
            )
        
        if not stored_token.is_valid():
            raise AuthServiceError("Token is invalid or expired", code="TOKEN_EXPIRED")
        
        stored_token.mark_used()

        user = db.session.query(User).filter_by(id=stored_token.user_id).first()

        if not user:
            raise AuthServiceError("User not found", code="USER_NOT_FOUND")
        
        access_token, access_expires = generate_access_token(
            str(user.id), user.email, user.name 
        )

        new_token_id = str(uuid.uuid4())
        new_refresh_token_str, refresh_expires = generate_refresh_token(
            str(user.id), new_token_id, family_id
        )

        new_refresh_token = RefreshToken(
            user_id=user.id,
            token_id=new_token_id,
            token_family=family_id,
            expires_at=datetime.utcnow() + timedelta(seconds=refresh_expires),
            ip_address=ip_address,
            user_agent=user_agent
        )

        db.session.add(new_refresh_token)
        db.session.commit()

        return {
            "user": user.to_dict(),
            "access_token": access_token,
            "access_expires_in":access_expires,
            "refresh_token": new_refresh_token_str,
            "refresh_expires_in": refresh_expires
        }

    @staticmethod 
    def get_user_by_id(user_id):
        """
        Docstring for get_user_by_id
        
        :param user_id: Description
        """
        if isinstance(user_id, str):
            try:
                user_id = uuid.UUID(user_id)
            except ValueError:
                return None 
            
        return db.session.query(User).filter_by(id=user_id).first()


    @staticmethod
    def _is_rate_limited(email, ip_address):
        """
        Docstring for _is_rate_limited
        
        :param email: Description
        :param ip_address: Description
        """
        if not current_app.config.get("RATE_LIMIT_ENABLED", True):
            return False 
        
        max_attempts = current_app.config.get("LOGIN_MAX_ATTEMPTS", 5)
        window_seconds = current_app.config.get("LOGIN_WINDOW_SECONDS", 900)

        cutoff = datetime.utcnow() - timedelta(seconds=window_seconds)

        failed_count = db.session.query(LoginAttempt).filter(
            LoginAttempt.email == email,
            LoginAttempt.attempted_at >= cutoff,
            LoginAttempt.success == False 
        ).count()

        return failed_count >= max_attempts
    
    @staticmethod 
    def _log_login_attempt(email, ip_address, success):
        attempt = LoginAttempt(
            email=email,
            ip_address= ip_address or '0.0.0.0',
            success=success
        )

        db.session.add(attempt)

    @staticmethod 
    def _revoke_token_family(family_id):
        """
        Docstring for _revoke_token_family
        
        :param family_id: Description
        """
        now = datetime.utcnow()
        db.session.query(RefreshToken).filter(
            RefreshToken.token_family == family_id,
            RefreshToken.revoked_at.is_(None)
        ).update({'revoked_at': now})

        db.session.commit()
        current_app.logger.warning(f"Token family revoked due to reuse: {family_id}")


