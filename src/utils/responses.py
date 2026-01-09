from datetime import datetime 
from flask import jsonify 

def success_response(data=None, message=None, status_code=200):
    """
    Docstring for success_response
    
    :param data: Description
    :param message: Description
    :param status_code: Description
    """
    response = {}

    if data is not None:
        response.update(data)

    if message:
        response["message"] = message 

    return jsonify(response), status_code 

def error_response(error_code, message, details=None, status_code=400):
    """
    Docstring for error_response
    
    :param error_code: Description
    :param message: Description
    :param details: Description
    :param status_code: Description
    """

    response = {
        "error": error_code ,
        "message": message, 
        "timestamp": datetime.utcnow().isoformat() + "Z"
    }

    if details:
        response["details"] = details 

    return jsonify(response), status_code 

def validation_error_response(field_errors):
    """
    Docstring for validation_error_response
    
    :param field_errors: Description
    """

    return error_response(
        error_code="VALIDATION_ERROR",
        message="Invalid Input data",
        details={"fields": field_errors},
        status_code=400
    )

def paginated_response(items, page, limit, total, additional_data=None):
    """
    Docstring for paginated_response
    
    :param items: Description
    :param page: Description
    :param limit: Description
    :param total: Description
    :param additional_data: Description
    """

    total_pages = (total + limit - 1) // limit 
    
    response = {
        "items": items,
        "pagination": {
            "page": page,
            "limit": limit,
            "total": total,
            "totalPages": total_pages,
            "hasMore": page < total_pages
        }
    }

    if additional_data:
        response.update(additional_data)

    return jsonify(response), 200