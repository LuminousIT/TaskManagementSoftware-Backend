import os 
from flask import jsonify, current_app 
from datetime import datetime 

def register_routes(bp):
    """
    Docstring for register_routes
    Register health check routes 

    :param bp: Description
    """

    @bp.route("/health", methods=["GET"])
    def health_check():
        """
        Docstring for health_check
        Health check endpoints. Returns API status and version

        Returns:
            200: API is healthy
        """

        return jsonify({
            "status": "healthy",
            "version": current_app.config["API_VERSION"],
            "timestamp": datetime.utcnow().isoformat() + "Z",
            "environment": os.getenv("ENV", "unknown")
        }), 200 