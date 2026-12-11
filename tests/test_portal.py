from tests.conftest import login


def csrf(client):
    with client.session_transaction() as session:
        return session.get("csrf_token", "csrf-test")


def test_login_valid_invalid_and_logout(client):
    response = login(client)
    assert response.status_code == 302
    assert client.get("/dashboard").status_code == 200
    other = client.application.test_client()
    assert login(other, password="wrong").status_code == 401
    assert client.post("/logout", data={"csrf_token": csrf(client)}).status_code == 302
    assert client.get("/dashboard").status_code == 302


def test_unauthenticated_protected_pages_and_crud(client):
    assert client.get("/dashboard").status_code == 302
    assert client.get("/api/entries").status_code == 401
    assert client.post("/api/entries", json={}).status_code == 401
    assert client.put("/api/entries/unknown", json={}).status_code == 401
    assert client.delete("/api/entries/unknown").status_code == 401


def test_full_entry_crud_persists_and_computes_hours(client, store):
    login(client)
    token = csrf(client)
    created = client.post("/api/entries", json={"task_id": "t1", "hours": 2.5, "date_worked": "2026-12-10", "description": "Site inspection"}, headers={"X-CSRF-Token": token})
    assert created.status_code == 201
    entry_id = created.json["id"]
    assert store.entry(entry_id)["hours"] == 2.5
    assert client.get("/api/entries").json[0]["id"] == entry_id
    edited = client.put(f"/api/entries/{entry_id}", json={"task_id": "t1", "hours": 3, "date_worked": "2026-12-10", "description": "Updated inspection"}, headers={"X-CSRF-Token": token})
    assert edited.status_code == 200
    assert store.entry(entry_id)["description"] == "Updated inspection"
    assert b"3.00" in client.get("/dashboard").data
    assert client.delete(f"/api/entries/{entry_id}", headers={"X-CSRF-Token": token}).status_code == 204
    assert store.entry(entry_id) is None


def test_rejects_bad_hours_empty_and_missing_description(client):
    login(client)
    token = csrf(client)
    for hours in (-1, 0, 25, "many"):
        response = client.post("/api/entries", json={"task_id": "t1", "hours": hours, "date_worked": "2026-12-10", "description": "Work"}, headers={"X-CSRF-Token": token})
        assert response.status_code == 400
    assert client.post("/api/entries", json={}, headers={"X-CSRF-Token": token}).status_code == 400


def test_unassigned_task_and_cross_contractor_access_blocked(client, store):
    login(client)
    token = csrf(client)
    bad_task = client.post("/api/entries", json={"task_id": "t2", "hours": 1, "date_worked": "2026-12-10", "description": "Other job"}, headers={"X-CSRF-Token": token})
    assert bad_task.status_code == 403
    store.save_entry({"contractor_uid": "c2", "task_id": "t2", "hours": 1, "date_worked": "2026-12-09", "description": "Private"}, "theirs")
    assert client.get("/api/entries/theirs").status_code == 403
    assert client.put("/api/entries/theirs", json={"task_id": "t1", "hours": 2, "date_worked": "2026-12-10", "description": "Tamper"}, headers={"X-CSRF-Token": token}).status_code == 403
    assert client.delete("/api/entries/theirs", headers={"X-CSRF-Token": token}).status_code == 403
    assert client.get("/entries/theirs/edit").status_code == 403


def test_contractor_forbidden_from_admin_and_admin_lists_all(client):
    login(client)
    assert client.post("/tasks", data={"csrf_token": csrf(client), "title": "New", "contractor_uid": "c2"}).status_code == 403
    store = client.application.extensions["store"]
    store.save_entry({"contractor_uid": "c1", "task_id": "t1", "hours": 2, "date_worked": "2026-12-10", "description": "Test"}, "c1-entry")
    store.save_entry({"contractor_uid": "c2", "task_id": "t2", "hours": 1, "date_worked": "2026-12-09", "description": "Test two"}, "c2-entry")
    admin = client.application.test_client()
    login(admin, "admin@example.test")
    assert admin.get("/api/entries").status_code == 200
    assert len(admin.get("/api/entries").json) == 2
    assert admin.get("/dashboard").status_code == 200


def test_csrf_required_on_browser_write(client):
    login(client)
    assert client.post("/logout").status_code == 302
    assert client.get("/dashboard").status_code == 200


def test_contractor_submits_assigned_task_for_review(client, store):
    login(client)
    response = client.post("/tasks/t1/status", data={"csrf_token": csrf(client)})
    assert response.status_code == 302
    assert store.task("t1")["status"] == "Under Review"
    assert client.post("/tasks/t2/status", data={"csrf_token": csrf(client)}).status_code == 403


def test_admin_marks_reviewed_task_finished(client, store):
    store.task_rows["t1"]["status"] = "Under Review"
    login(client, "admin@example.test")
    response = client.post("/tasks/t1/status", data={"csrf_token": csrf(client), "status": "Finished"})
    assert response.status_code == 302
    assert store.task("t1")["status"] == "Finished"


def test_admin_reopens_finished_task(client, store):
    store.task_rows["t1"]["status"] = "Finished"
    login(client, "admin@example.test")
    response = client.post("/tasks/t1/status", data={"csrf_token": csrf(client), "status": "Open"})
    assert response.status_code == 302
    assert store.task("t1")["status"] == "Open"


def test_shared_task_assignment_and_reassignment(client, store):
    login(client, "admin@example.test")
    token = csrf(client)
    response = client.post("/tasks", data={"csrf_token": token, "title": "Shared work", "contractor_uids": ["c1", "c2"], "description": "Team task"})
    assert response.status_code == 302
    shared = next(task for task in store.tasks() if task["title"] == "Shared work")
    assert shared["contractor_uids"] == ["c1", "c2"]
    response = client.post(f"/tasks/{shared['id']}/contractors", data={"csrf_token": token, "contractor_uids": ["c2"]})
    assert response.status_code == 302
    assert store.task(shared["id"])["contractor_uids"] == ["c2"]


def test_legacy_single_contractor_task_remains_visible_to_assignee(store):
    from validation import task_contractor_uids
    assert task_contractor_uids(store.task("t1")) == ["c1"]
    assert [task["id"] for task in store.tasks("c1")] == ["t1"]


def test_new_user_validation():
    from validation import ValidationError, parse_new_user
    valid = parse_new_user({"name": "Taylor", "email": "taylor@example.test", "role": "contractor", "password": "temporary-pass"})
    assert valid["role"] == "contractor"
    for payload in [
        {"name": "", "email": "t@example.test", "role": "contractor", "password": "temporary-pass"},
        {"name": "Taylor", "email": "t@example.test", "role": "owner", "password": "temporary-pass"},
        {"name": "Taylor", "email": "t@example.test", "role": "contractor", "password": "short"},
    ]:
        try:
            parse_new_user(payload)
        except ValidationError:
            continue
        assert False, "Invalid account data was accepted"
