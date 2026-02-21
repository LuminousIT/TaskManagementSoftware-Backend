from src.api.middleware.auth import token_required
from src.services.dashboard_service import DashboardService
from src.utils.responses import success_response, error_response


def register_routes(bp):

    @bp.route("/dashboard", methods=["GET"])
    @token_required
    def get_dashboard(current_user):
        """
        Get task summary statistics for the authenticated user.

        Returns counts by status, priority, overdue/due-today/due-this-week,
        total tasks, and completion rate.
        """
        user_id = current_user['sub']

        try:
            result = DashboardService.get_summary(user_id)
            return success_response(result)
        except Exception as e:
            return error_response(
                "INTERNAL_ERROR",
                "An unexpected error occurred",
                status_code=500
            )
