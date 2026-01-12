from flask import request 

def get_client_ip():
    """
    Docstring for get_client_ip
    """

    if request.headers.get("X-Forwarded-For"):
        return request.headers["X-Forwarded-For"].split(",")[0].strip()
    
    if request.headers.get("X-Real-IP"):
        return request.headers["X-Real-IP"]
    
    return request.remote_addr or "0.0.0.0"

def get_user_agent():
    """
    Docstring for get_user_agent
    """
    user_agent = request.headers.get("User-Agent", "")
    return user_agent[:255] if user_agent else None 
