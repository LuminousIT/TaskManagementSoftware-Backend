from flask import Blueprint 
from src.api.v1.routes import health, auth

api_v1_bp = Blueprint("api_v1", __name__) 

health.register_routes(api_v1_bp)
auth.register_routes(api_v1_bp)