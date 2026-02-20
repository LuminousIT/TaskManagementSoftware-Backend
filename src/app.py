import os 
import logging 
from flask import Flask, jsonify 
from flask_cors import CORS 
import click 
from datetime import datetime, timedelta 
from flask_migrate import Migrate 

from src.config import get_config
from src.database import db, init_db

from src.api.v1 import api_v1_bp
from src.api.middleware.error_handlers import register_error_handlers

from src.models import User, RefreshToken,LoginAttempt
from src.utils.password_utils import hash_password

migrate = Migrate()

def create_app():
    """
    Docstring for create_app
    Returns configured Flask application instance
    """
    app = Flask(__name__)

    config = get_config()
    app.config.from_object(config)

    setup_logging(app)

    init_db(app)
    migrate.init_app(app, db)

    setup_cors(app)

    register_blueprints(app)

    register_error_handlers(app)

    register_cli_commands(app)

    app.logger.info(f"Application started in {os.getenv("ENV", "development")} mode")
    app.logger.info(f"API version: {app.config["API_VERSION"]}")
    app.logger.info(f"Database: {app.config['SQLALCHEMY_DATABASE_URI'].split('@')[-1] if '@' in app.config['SQLALCHEMY_DATABASE_URI'] else app.config['SQLALCHEMY_DATABASE_URI'] }")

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
            # "origins": app.config["CORS_ORIGINS"],
            "origins": "*",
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


def register_cli_commands(app):
    @app.cli.command("init-db")
    def init_db_command():
        """create all database tables"""
        db.create_all()
        click.echo("Database tables created")

    @app.cli.command("drop-db")
    @click.option("--yes", is_flag=True, help="Skip confirmation prompt")
    def drop_db_command(yes):
        """Drop all database tables"""
        if not yes:
            if not click.confirm("Are you sure you want to drop all tables?"):
                click.echo("Aborted.")
                return 
        db.drop_all()
        click.echo("Database tables dropped")

    @app.cli.command("seed-db")
    def seed_db_command():
        email = "test@example.com"
        existing = db.session.query(User).filter_by(email=email).first()
        if existing:
            click.echo(f"Test user already exists: {email}")
            return 
        
        user = User(
            email=email,
            password_hash=hash_password("password123"),
            name="Test User"
        )
        db.session.add(user)
        db.session.commit()
        click.echo(f"Created test user: {email} / password123")

    @app.cli.command("cleanup-tokens")
    def cleanup_tokens_command():
        cutoff = datetime.utcnow() - timedelta(days=7)
        deleted = db.session.query(RefreshToken).filter(
            RefreshToken.expires_at < cutoff
        ).delete()
        db.session.commit()
        click.echo(f"Deleted {deleted} expired tokens")

    @app.cli.command("cleanup-login-attempts")
    def cleanup_login_attempts_command():
        cutoff = datetime.utcnow() - timedelta(hours=24)
        deleted = db.session.query(LoginAttempt).filter(
            LoginAttempt.attempted_at < cutoff
        ).delete()
        db.session.commit()
        click.echo(f"Deleted {deleted} old login attempts")