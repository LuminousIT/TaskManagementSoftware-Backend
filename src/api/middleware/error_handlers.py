from flask import jsonify 
from datetime import datetime 
from werkzeug.exceptions import HTTPException 

def register_error_handlers(app):
    """
    Register global error handlers with flask app
    """

    @app.errorhandler(400)
    def bad_request(error):
        """Handle 400 Bad request"""
        return jsonify({
            "error": "BAD_REQUEST",
            "message": str(error.description) if hasattr(error, "description") else "Bad Request",
            "timestamp": datetime.utcnow().isoformat() + "Z"
        }), 400 
    
    @app.errorhandler(401)
    def unauthorized(error):
        """Handle 401 Unauthorized"""
        return jsonify({
            "error": "UNAUTHORIZED",
            "message": "Authentication required",
            "timestamp": datetime.utcnow().isoformat() + "Z"
        }), 401 
    
    @app.errorhandler(403)
    def forbidden(error):
        """Handle 403 Forbidden"""
        return jsonify({
            "error": "FORBIDDEN",
            "message": "Access denied",
            "timestamp": datetime.utcnow().isoformat() + "Z"
        }), 403


    @app.errorhandler(404)
    def not_found(error):
        """Handle 404 Not Found"""
        return jsonify({
            "error": "NOT_FOUND",
            "message": "Resource not found",
            "timestamp": datetime.utcnow().isoformat() + "Z"
        }), 404


    @app.errorhandler(409)
    def conflict(error):
        """Handle 409 Conflict"""
        return jsonify({
            "error": "CONFLICT",
            "message": str(error.description) if hasattr(error, 'description') else "Resource conflict",
            "timestamp": datetime.utcnow().isoformat() + "Z"
        }), 409


    @app.errorhandler(429)
    def rate_limit_exceeded(error):
        """Handle 429 Too Many Requests"""
        return jsonify({
            "error": "RATE_LIMIT_EXCEEDED",
            "message": "Too many requests. Please try again later.",
            "timestamp": datetime.utcnow().isoformat() + "Z"
        }), 429


    @app.errorhandler(500)
    def internal_error(error):
        """Handle 500 Internal Server Error"""
        app.logger.error(f"Internal error: {error}")
        return jsonify({
            "error": "INTERNAL_ERROR",
            "message": "An internal server error occurred",
            "timestamp": datetime.utcnow().isoformat() + "Z"
        }), 500


    @app.errorhandler(HTTPException)
    def handle_http_exception(error):
        """Handle all other HTTP exceptions"""
        return jsonify({
            "error": error.name.upper().replace(" ", "_"),
            "message": error.description,
            "timestamp": datetime.utcnow().isoformat() + "Z"
        }), error.code


    @app.errorhandler(Exception)
    def handle_unexpected_error(error):
        """Handle unexpected errors"""
        app.logger.error(f"Unexpected error: {error}", exc_info=True)
        return jsonify({
            "error": "INTERNAL_ERROR",
            "message": "An unexpected error occurred",
            "timestamp": datetime.utcnow().isoformat() + "Z"
        }), 500
