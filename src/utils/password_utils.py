import bcrypt 
from flask import current_app 

def hash_password(password):
    """
    Docstring for hash_password
    
    :param password: Description
    """

    log_rounds = current_app.config.get("BCRPYT_LOG_ROUNDS", 12)
    salt = bcrypt.gensalt(rounds=log_rounds)
    hashed = bcrypt.hashpw(password.encode("utf-8"), salt)
    return hashed.decode('utf-8')

def verify_password(password, password_hash):
    """
    Docstring for verify_password
    
    :param password: Description
    :param password_hash: Description
    """
    return bcrypt.checkpw(
        password.encode("utf-8"),
        password_hash.encode("utf-8")
    )