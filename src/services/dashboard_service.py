from datetime import datetime, date, timedelta
from sqlalchemy import func

from src.database import db
from src.models.task import Task, TASK_STATUSES, TASK_PRIORITIES


class DashboardService:

    @staticmethod
    def get_summary(user_id):
        """
        Get task summary statistics for a user.

        :param user_id: UUID of the authenticated user
        :return: Dictionary with task counts by status, priority, due dates, and completion rate
        """
        base_filter = [
            Task.user_id == user_id,
            Task.is_deleted == False
        ]

        # Counts by status
        status_rows = (
            db.session.query(Task.status, func.count(Task.id))
            .filter(*base_filter)
            .group_by(Task.status)
            .all()
        )
        tasks_by_status = {s: 0 for s in TASK_STATUSES}
        for status, count in status_rows:
            tasks_by_status[status] = count

        # Counts by priority
        priority_rows = (
            db.session.query(Task.priority, func.count(Task.id))
            .filter(*base_filter)
            .group_by(Task.priority)
            .all()
        )
        tasks_by_priority = {p: 0 for p in TASK_PRIORITIES}
        for priority, count in priority_rows:
            tasks_by_priority[priority] = count

        total_tasks = sum(tasks_by_status.values())
        done_count = tasks_by_status.get("done", 0)

        # Due date calculations
        today = date.today()
        end_of_week = today + timedelta(days=(6 - today.weekday()))

        overdue = (
            db.session.query(func.count(Task.id))
            .filter(
                *base_filter,
                Task.due_date < today,
                Task.status != "done"
            )
            .scalar()
        )

        due_today = (
            db.session.query(func.count(Task.id))
            .filter(*base_filter, Task.due_date == today)
            .scalar()
        )

        due_this_week = (
            db.session.query(func.count(Task.id))
            .filter(
                *base_filter,
                Task.due_date >= today,
                Task.due_date <= end_of_week
            )
            .scalar()
        )

        completion_rate = round((done_count / total_tasks) * 100, 1) if total_tasks > 0 else 0.0

        return {
            "tasksByStatus": tasks_by_status,
            "tasksByPriority": tasks_by_priority,
            "overdue": overdue,
            "dueToday": due_today,
            "dueThisWeek": due_this_week,
            "totalTasks": total_tasks,
            "completionRate": completion_rate
        }
