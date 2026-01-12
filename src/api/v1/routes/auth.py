from flask import request, jsonify, current_app, make_response 

from src.services.auth_service import (
    AuthService, 
    AuthServiceError,
    ValidationError,
    RateLimitError
)
from src.utils.responses import success_response, error_response, validation_error_response 
from src.utils.request_utils import get_client_ip, get_user_agent 
from src.utils.jwt_utils import verify_refresh_token
from src.api.middleware.auth import token_required

def register_routes(bp):
    @bp.route("/auth/register", methods=["POST"])
    def register():
        """
        Docstring for register

        -d '{
            "email": "user@example.com",
            "password": "SecurePass123!",
            "name": "John Doe"
        }'
        """
        data = request.get_json()
        if not data:
            return error_response(
                "INVALID_REQUEST",
                "Request body is required",
                status_code=400
            )
        

        try:
            result = AuthService.register(
                email= data.get("email"),
                password=data.get('password'),
                name=data.get("name"),
                ip_address=get_client_ip(),
                user_agent=get_user_agent()
            )

            response = make_response(jsonify({
                "user": result['user'],
                "accessToken":result['access_token'],
                'expiresIn': result['access_expires_in']
            }), 201)

            _set_refresh_token_cookie(
                response,
                result['refresh_token'],
                result['refresh_expires_in']
            )

            return response 
        
        except ValidationError as e:
            return validation_error_response(e.field_errors)
        
        except AuthServiceError as e:
            if e.code == 'EMAIL_EXISTS':
                return error_response(e.code, e.message, status_code=409)
            return error_response(e.code, e.message, status_code=400)

    @bp.route("/auth/login", methods=["POST"]) 
    def login():
        """
        Docstring for login
        """
        data = request.get_json()

        if not data:
            return error_response(
                "INVALID_REQUEST",
                "Request body is required",
                status_code=400
            )
        
        try:
            result = AuthService.login(
                email=data.get("email"),
                password=data.get("password"),
                remember_me=data.get('rememberMe', False),
                ip_address=get_client_ip(),
                user_agent=get_user_agent()
            )

            response = make_response(jsonify({
                "user": result["user"],
                "accessToken": result["access_token"],
                "expiresIn": result["access_expires_in"]
            }), 200)

            _set_refresh_token_cookie(
                response,
                result["refresh_token"],
                result["refresh_expires_in"]
            )

            return response 
        
        except RateLimitError as e:
            response = error_response(
                e.code,
                e.message,
                status_code=429
            )
            resp = make_response(response)
            resp.headers['Retry-After'] = str(e.retry_after or 900)
            return resp 
        
        except AuthServiceError as e:
            if e.code == "INVALID_CREDENTIALS":
                return error_response(e.code, e.message, status_code=401)
            return error_response(e.code, e.message, status_code=400) 
        
    
    @bp.route("/auth/logout", methods=["POST"])
    def logout():
        """
        Docstring for logout
        """
        refresh_token = request.cookies.get("refresh_token")

        if refresh_token:
            try:
                payload = verify_refresh_token(refresh_token)
                token_id = payload.get("jti")
                if token_id:
                    AuthService.logout(token_id)
            except Exception:
                pass

        response = make_response(jsonify({
            "success": True,
            "message": "Logged out successfully"
        }), 200)

        _clear_refresh_token_cookie(response)

        return response 
    
    @bp.route("/auth/me", methods=["GET"])
    @token_required
    def get_current_user(current_user):
        """
        Docstring for get_current_user
        
        :param current_user: Description
        """
        user = AuthService.get_user_by_id(current_user["sub"])

        if not user:
            return error_response(
                "USER_NOT_FOUND",
                "User not found",
                status_code=404
            )
        
        return success_response({"user": user.to_dict()})
    
    @bp.route("/auth/refresh", methods=["POST"])
    def refresh_token():
        """
        Docstring for refresh_token
        """
        refresh_token_str = request.cookies.get("refresh_token")

        if not refresh_token_str:
            return error_response(
                "NO_REFRESH_TOKEN",
                "Refresh token not found",
                status_code=401
            )
        
        try:
            result = AuthService.refresh_access_token(
                refresh_token_str,
                ip_address=get_client_ip(),
                user_agent=get_user_agent()
            )

            response = make_response(jsonify({
                "accessToken": result["access_token"],
                "expiresIn": result["access_expires_in"]
            }), 200)

            _set_refresh_token_cookie(
                response,
                result["refresh_token"],
                result["refresh_expires_in"]
            )

            return response 
        
        except AuthServiceError as e:
            if e.code == "TOKEN_REUSE_DETECTED":
                response = make_response(error_response(
                    e.code,
                    e.message,
                    status_code=403
                ))
                _clear_refresh_token_cookie(response)
                return response 
            return error_response(e.code, e.message, status_code=401)

def _set_refresh_token_cookie(response, token, max_age):
    """
    Docstring for _set_refresh_token_cookie
    
    :param response: Description
    :param token: Description
    :param max_age: Description
    """
    secure = current_app.config.get("ENV") == 'production'
    samesite = "Strict" if secure else "Lax"

    response.set_cookie(
        "refresh_token",
        value=token,
        max_age=max_age,
        httponly=True,
        secure=secure,
        samesite=samesite,
        path="/api/v1/auth"
    )

def _clear_refresh_token_cookie(response):
    """
    Docstring for _clear_refresh_token_cookie
    
    :param response: Description
    """
    response.delete_cookie(
        "refresh_token",
        path="/api/v1/auth"
    )