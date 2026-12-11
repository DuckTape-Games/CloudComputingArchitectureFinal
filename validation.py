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
    contractor_uids = data.getlist("contractor_uids") if hasattr(data, "getlist") else data.get("contractor_uids", [])
    if isinstance(contractor_uids, str):
        contractor_uids = [contractor_uids]
    contractor_uids = list(dict.fromkeys(str(uid).strip() for uid in contractor_uids if str(uid).strip()))
    description = str(data.get("description", "")).strip()
    if not title or len(title) > 100:
        raise ValidationError("Task title is required and must be under 100 characters.")
    if not contractor_uids:
        raise ValidationError("Select at least one contractor.")
    if len(description) > 500:
        raise ValidationError("Task description must be under 500 characters.")
    return {"title": title, "description": description, "contractor_uids": contractor_uids, "status": "Open"}


def task_contractor_uids(task: dict) -> list[str]:
    # Read legacy single-contractor tasks while new writes use contractor_uids.
    assigned = task.get("contractor_uids")
    if assigned is None:
        assigned = [task.get("contractor_uid")] if task.get("contractor_uid") else []
    elif isinstance(assigned, str):
        assigned = [assigned]
    return [uid for uid in assigned if uid]


def parse_new_user(data: dict) -> dict:
    name = str(data.get("name", "")).strip()
    email = str(data.get("email", "")).strip().lower()
    role = str(data.get("role", "")).strip()
    password = str(data.get("password", ""))
    if not name or len(name) > 100:
        raise ValidationError("Name is required and must be under 100 characters.")
    if "@" not in email or len(email) > 254:
        raise ValidationError("Enter a valid email address.")
    if role not in {"contractor", "administrator"}:
        raise ValidationError("Choose contractor or administrator.")
    if len(password) < 8 or len(password) > 128:
        raise ValidationError("Password must be 8 to 128 characters.")
    return {"name": name, "email": email, "role": role, "password": password}
