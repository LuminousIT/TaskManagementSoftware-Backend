import jwt 
from datetime import datetime, timedelta 
from flask import current_app 

def generate_access_token(user_id, email, name):
    """
    Docstring for generate_access_token
    
    :param user_id: Description
    :param email: Description
    :param name: Description
    """
    expiration = current_app.config["JWT_ACCESS_TOKEN_EXPIRES"]
    expires_at = datetime.utcnow() + expiration 
    
    payload = {
        "sub": user_id,
        "email": email,
        "name": name,
        "type": "access",
        "iat": datetime.utcnow(),
        "exp": expires_at
    }

    token = jwt.encode(
        payload,
        current_app.config["JWT_SECRET_KEY"],
        algorithm="HS256"
    )

    return token, int(expiration.total_seconds())

def generate_refresh_token(user_id, token_id, family_id, remember_me=False):
    """
    Docstring for generate_refresh_token
    
    :param user_id: Description
    :param token_id: Description
    :param family_id: Description
    :param remember_me: Description
    """
    if remember_me:
        expiration = current_app.config["JWT_REFRESH_TOKEN_EXPIRES_LONG"]
    else:
        expiration = current_app.config["JWT_REFRESH_TOKEN_EXPIRES"]

    expires_at = datetime.utcnow() + expiration 

    payload = {
        "sub": user_id,
        "jti": token_id,
        "family": family_id,
        "type": "refresh",
        "iat": datetime.utcnow(),
        "exp": expires_at
    }

    token = jwt.encode(
        payload,
        current_app.config["JWT_SECRET_KEY"],
        algorithm="HS256"
    )

    return token, int(expiration.total_seconds())

def decode_token(token):
    """
    Docstring for decode_token
    
    :param token: Description
    """
    return jwt.decode(
        token,
        current_app.config["JWT_SECRET_KEY"],
        algorithms=["HS256"]
    )

def verify_access_token(token):
    """
    Docstring for verify_access_token
    
    :param token: Description
    """
    payload = decode_token(token)

    if payload.get("type") != "access":
        raise jwt.InvalidTokenError("Not an access token")
    
    return payload

def verify_refresh_token(token):
    """
    Docstring for verify_refresh_token
    
    :param token: Description
    """

    payload = decode_token(token)

    if payload.get("type") != "refresh":
        raise jwt.InvalidTokenError("Not a refresh token")
    
    return payload 
