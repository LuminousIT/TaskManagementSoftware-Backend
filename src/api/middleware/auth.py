from functools import wraps 
from flask import request, jsonify, current_app 
import jwt 

def token_required(f):
    """
    Docstring for token_required
    
    Usage:
        @bp.route("/protected")
        @token_required
        def protected_route(current_user):
            return jsonify({"user": current_user})
    """
    @wraps(f)
    def decorated_function(*args, **kwargs):
        token = None 

        auth_header = request.headers.get('Authorization')
        if auth_header and auth_header.startswith("Bearer "):
            token = auth_header.split(" ")[1]

        if not token:
            return jsonify({
                "error": "UNAUTHORIZED",
                "message": "Access token is missing"
            }), 401 
        
        try:
            payload = jwt.decode(
                token,
                current_app.config["JWT_SECRET_KEY"],
                algorithms=['HS256']
            )

            if payload.get('type') != "access":
                return jsonify({
                    "error": "INVALID_TOKEN",
                    "message": "Invalid token type"
                }), 401 
            
            current_user = payload 

        except jwt.ExpiredSignatureError:
            return jsonify({
                "error": "TOKEN_EXPIRED",
                "message": "Access token has expired"
            }), 401 
        except jwt.InvalidTokenError:
            return jsonify({
                "error": "INVALID_TOKEN",
                "message": "Invalid access token"
            }), 401 
        
        return f(current_user=current_user, *args, **kwargs)
    
    return decorated_function


def optional_token(f):
    """
    Docstring for optional_token
    
    Decorator that allows but doesnt require authentication 
    Passes None if no valid token
    """
    @wraps(f)
    def decorated_function(*args, **kwargs):
        current_user = None 

        auth_header = request.headers.get("Authorization")
        if auth_header and auth_header.startswith('Bearer '):
            token = auth_header.split(' ')[1]
            try:
                payload = jwt.decode(
                    token,
                    current_app.config['JWT_SECRET_KEY'],
                    algorithms=["HS256"]
                )

                if payload.get("type") == "access":
                    current_user = payload 

            except jwt.InvalidTokenError:
                pass 

        return f(current_user=current_user, *args, **kwargs)
    
    return decorated_function
