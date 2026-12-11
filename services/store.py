"""Firestore access, with a small in-memory adapter used only by tests."""
from __future__ import annotations

import os
from datetime import datetime, timezone
from typing import Any
from uuid import uuid4


class FirestoreStore:
    def __init__(self) -> None:
        import firebase_admin
        from firebase_admin import firestore

        if not firebase_admin._apps:
            options = {"projectId": os.environ.get("FIREBASE_PROJECT_ID") or os.environ.get("GOOGLE_CLOUD_PROJECT")}
            firebase_admin.initialize_app(options=options)
        self.db = firestore.client()
        self.firestore = firestore

    def user(self, uid: str) -> dict[str, Any] | None:
        snap = self.db.collection("users").document(uid).get()
        return snap.to_dict() if snap.exists else None

    def create_user_profile(self, uid: str, data: dict[str, Any]) -> None:
        self.db.collection("users").document(uid).set(data)

    def contractors(self) -> list[dict[str, Any]]:
        return [dict(s.to_dict(), uid=s.id) for s in self.db.collection("users").where("role", "==", "contractor").stream()]

    def tasks(self, contractor_uid: str | None = None) -> list[dict[str, Any]]:
        query = self.db.collection("tasks")
        rows = [dict(s.to_dict(), id=s.id) for s in query.stream()]
        if contractor_uid:
            from validation import task_contractor_uids
            rows = [row for row in rows if contractor_uid in task_contractor_uids(row)]
        return rows

    def task(self, task_id: str) -> dict[str, Any] | None:
        snap = self.db.collection("tasks").document(task_id).get()
        return dict(snap.to_dict(), id=snap.id) if snap.exists else None

    def entries(self, contractor_uid: str | None = None) -> list[dict[str, Any]]:
        query = self.db.collection("time_entries")
        if contractor_uid:
            query = query.where("contractor_uid", "==", contractor_uid)
        rows = [dict(s.to_dict(), id=s.id) for s in query.stream()]
        return sorted(rows, key=lambda row: row.get("date_worked", ""), reverse=True)

    def entry(self, entry_id: str) -> dict[str, Any] | None:
        snap = self.db.collection("time_entries").document(entry_id).get()
        return dict(snap.to_dict(), id=snap.id) if snap.exists else None

    def save_entry(self, data: dict[str, Any], entry_id: str | None = None) -> str:
        is_new = entry_id is None
        entry_id = entry_id or uuid4().hex
        ref = self.db.collection("time_entries").document(entry_id)
        now = datetime.now(timezone.utc)
        if is_new:
            data["created_at"] = now
        data["updated_at"] = now
        ref.set(data, merge=True)
        return entry_id

    def delete_entry(self, entry_id: str) -> None:
        self.db.collection("time_entries").document(entry_id).delete()

    def create_task(self, data: dict[str, Any]) -> str:
        data["created_at"] = datetime.now(timezone.utc)
        return self.db.collection("tasks").add(data)[1].id

    def update_task_status(self, task_id: str, status: str) -> None:
        self.db.collection("tasks").document(task_id).update({"status": status, "updated_at": datetime.now(timezone.utc)})

    def update_task_contractors(self, task_id: str, contractor_uids: list[str]) -> None:
        self.db.collection("tasks").document(task_id).update({"contractor_uids": contractor_uids, "updated_at": datetime.now(timezone.utc)})


class MemoryStore:
    """Deterministic test adapter; never used by deployed configuration."""
    def __init__(self) -> None:
        self.users: dict[str, dict[str, Any]] = {}
        self.task_rows: dict[str, dict[str, Any]] = {}
        self.entry_rows: dict[str, dict[str, Any]] = {}

    def user(self, uid): return self.users.get(uid)
    def create_user_profile(self, uid, data): self.users[uid] = dict(data)
    def contractors(self): return [dict(v, uid=k) for k, v in self.users.items() if v.get("role") == "contractor"]
    def tasks(self, contractor_uid=None):
        from validation import task_contractor_uids
        return [dict(v, id=k) for k, v in self.task_rows.items() if not contractor_uid or contractor_uid in task_contractor_uids(v)]
    def task(self, task_id):
        row = self.task_rows.get(task_id)
        return dict(row, id=task_id) if row else None
    def entries(self, contractor_uid=None):
        rows = [dict(v, id=k) for k, v in self.entry_rows.items() if not contractor_uid or v.get("contractor_uid") == contractor_uid]
        return sorted(rows, key=lambda row: row.get("date_worked", ""), reverse=True)
    def entry(self, entry_id):
        row = self.entry_rows.get(entry_id)
        return dict(row, id=entry_id) if row else None
    def save_entry(self, data, entry_id=None):
        entry_id = entry_id or uuid4().hex
        prior = self.entry_rows.get(entry_id, {})
        now = datetime.now(timezone.utc)
        data = dict(data)
        data.setdefault("created_at", prior.get("created_at", now))
        data["updated_at"] = now
        self.entry_rows[entry_id] = data
        return entry_id
    def delete_entry(self, entry_id): self.entry_rows.pop(entry_id, None)
    def create_task(self, data):
        task_id = uuid4().hex
        self.task_rows[task_id] = dict(data)
        return task_id
    def update_task_contractors(self, task_id, contractor_uids):
        if task_id in self.task_rows:
            self.task_rows[task_id]["contractor_uids"] = list(contractor_uids)
            self.task_rows[task_id].pop("contractor_uid", None)
    def update_task_status(self, task_id, status):
        if task_id in self.task_rows:
            self.task_rows[task_id]["status"] = status
            self.task_rows[task_id]["updated_at"] = datetime.now(timezone.utc)
