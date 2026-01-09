import os
from src.app import create_app
from dotenv import load_dotenv

load_dotenv()

app = create_app() 

if __name__ == "__main__":
    host = os.getenv("HOST", "0.0.0.0")
    port = int(os.getenv("PORT", 5001))
    debug = os.getenv("DEBUG", "True").lower() == "true" 

    print(f"Starting Flask API server...")
    print(f"Environment: {os.getenv("ENV", "development")}")
    print(f"Server running on http://{host}:{port}")
    print(f"API Base URL: http://{host}:{port}/api/v1")
    print(f"Health Check: http://{host}:{port}/api/v1/health")

    app.run(host=host, port=port, debug=debug)
    