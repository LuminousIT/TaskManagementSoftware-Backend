from flask import Blueprint
from src.api.v1.routes import health, auth, tasks, tags, sync, dashboard

api_v1_bp = Blueprint("api_v1", __name__)

health.register_routes(api_v1_bp)
auth.register_routes(api_v1_bp)
tasks.register_routes(api_v1_bp)
tags.register_routes(api_v1_bp)
sync.register_routes(api_v1_bp)
dashboard.register_routes(api_v1_bp)