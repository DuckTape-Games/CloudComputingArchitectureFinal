"""Server-side form validation shared by HTML routes and APIs."""
from datetime import date


class ValidationError(ValueError):
    pass


def parse_time_entry(data: dict) -> dict:
    task_id = str(data.get("task_id", "")).strip()
    date_worked = str(data.get("date_worked", "")).strip()
    description = str(data.get("description", "")).strip()
    try:
        hours = float(data.get("hours", ""))
    except (TypeError, ValueError):
        raise ValidationError("Hours must be a number.")
    if not task_id:
        raise ValidationError("Choose a task.")
    if not 0 < hours <= 24:
        raise ValidationError("Hours must be greater than 0 and no more than 24.")
    try:
        date.fromisoformat(date_worked)
    except ValueError:
        raise ValidationError("Enter a valid date worked.")
    if len(description) < 3 or len(description) > 500:
        raise ValidationError("Description must be 3 to 500 characters.")
    return {"task_id": task_id, "hours": round(hours, 2), "date_worked": date_worked, "description": description}


def parse_task(data: dict) -> dict:
    title = str(data.get("title", "")).strip()
    contractor_uid = str(data.get("contractor_uid", "")).strip()
    description = str(data.get("description", "")).strip()
    if not title or len(title) > 100:
        raise ValidationError("Task title is required and must be under 100 characters.")
    if not contractor_uid:
        raise ValidationError("Select a contractor.")
    if len(description) > 500:
        raise ValidationError("Task description must be under 500 characters.")
    return {"title": title, "description": description, "contractor_uid": contractor_uid, "status": "Open"}
