import os
from src.app import create_app
from src.database import db
from dotenv import load_dotenv

load_dotenv()

app = create_app()

def init_database():
    """Initialize database tables if they don't exist"""
    with app.app_context():
        try:
            # Try to query a table to check if database is initialized
            db.session.execute(db.text("SELECT 1 FROM users LIMIT 1"))
            print("✓ Database tables already exist")
        except Exception:
            # Tables don't exist, create them
            print("⚠ Database tables not found, creating...")
            db.create_all()
            print("✓ Database tables created successfully")

if __name__ == "__main__":
    # Initialize database before starting server
    init_database()

    host = os.getenv("HOST", "0.0.0.0")
    port = int(os.getenv("PORT", 5001))
    debug = os.getenv("DEBUG", "True").lower() == "true"

    print(f"\nStarting Flask API server...")
    print(f"Environment: {os.getenv("ENV", "development")}")
    print(f"Server running on http://{host}:{port}")
    print(f"API Base URL: http://{host}:{port}/api/v1")
    print(f"Health Check: http://{host}:{port}/api/v1/health")
    print(f"\nPress CTRL+C to stop the server\n")

    app.run(host=host, port=port, debug=debug)
    