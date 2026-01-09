import os 
import logging 
from flask import Flask, jsonify 
from flask_cors import CORS 

from src.config import get_config

from src.api.v1 import api_v1_bp

def create_app():
    """
    Docstring for create_app
    Returns configured Flask application instance
    """
    app = Flask(__name__)

    config = get_config()
    app.config.from_object(config)

    setup_logging(app)

    setup_cors(app)

    app.logger.info(f"Application started in {os.getenv("ENV", "development")} mode")
    app.logger.info(f"API version: {app.config["API_VERSION"]}")

    return app 

    
def setup_logging(app):
    """
    Docstring for setup_logging
    configure application logging

    :param app: app
    
    """
    log_level = getattr(logging, app.config["LOG_LEVEL"])

    console_handler = logging.StreamHandler()
    console_handler.setLevel(log_level)

    formatter = logging.Formatter(
        '[%(asctime)s] %(levelname)s in %(module)s: %(message)s'
    )
    console_handler.setFormatter(formatter)

    app.logger.addHandler(console_handler)
    app.logger.setLevel(log_level) 

    if app.config.get("LOG_FILE"):
        try:
            os.makedirs(os.path.dirname(app.config["LOG_FILE"]), exist_ok=True)
            file_handler = logging.FileHandler(app.config["LOG_FILE"])
            file_handler.setLevel(log_level)
            file_handler.setFormatter(formatter)
            app.logger.addHandler(file_handler)
        except Exception as e:
            app.logger.warning(f"Could not setip file logging: {e}")

        

def setup_cors(app):
    """
    Docstring for setup_cors
    configure cors
    :param app: Description
    """

    CORS(
        app,
        resources={r"/api/*": {
            "origins": app.config["CORS_ORIGINS"],
            "methods":  ["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
            "allow_headers": ["Content-Type", "Authorization"],
            "expose_headers": ["Content-Type", "Authorization"],
            "supports_credentials": app.config["CORS_SUPPORTS_CREDENTIALS"],
            "max_age": 3600
        }}
    )
    app.logger.info(f"CORS enabled for origins: {app.config["CORS_ORIGINS"]}")

def register_blueprints(app):
    """
    Docstring for register_blueprints
    register all application bluepribts (routes info)
    :param app: Description
    """

    app.register_blueprint(api_v1_bp, url_prefix="/api/v1")

    @app.route("/")
    def index():
        return jsonify({
            "message": "Task Management System API",
            "version": app.config["API_VERSION"],
            "docs": "/api/v1/health",
            "status": "running"
        })
    
    app.logger.info("Blueprints registerd successfully")