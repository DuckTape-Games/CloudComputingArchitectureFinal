import pytest
from services.store import MemoryStore
from routes import create_app


@pytest.fixture
def store():
    data = MemoryStore()
    data.users.update({
        "c1": {"name": "Casey One", "email": "one@example.test", "role": "contractor"},
        "c2": {"name": "Casey Two", "email": "two@example.test", "role": "contractor"},
        "admin": {"name": "Alex Admin", "email": "admin@example.test", "role": "administrator"},
    })
    data.task_rows.update({
        "t1": {"title": "Network survey", "description": "Survey office network", "contractor_uid": "c1", "status": "Open"},
        "t2": {"title": "Inventory review", "description": "Review equipment inventory", "contractor_uid": "c2", "status": "Open"},
    })
    return data


@pytest.fixture
def app(store):
    def authenticate(email, password):
        if password != "correct-password":
            raise ValueError("invalid")
        identities = {"one@example.test": "c1", "two@example.test": "c2", "admin@example.test": "admin"}
        if email not in identities:
            raise ValueError("invalid")
        return {"uid": identities[email], "email": email}

    app = create_app({"TESTING": True, "SECRET_KEY": "test-secret", "SESSION_COOKIE_SECURE": False}, store, authenticate)
    return app


@pytest.fixture
def client(app):
    return app.test_client()


def login(client, email="one@example.test", password="correct-password"):
    with client.session_transaction() as session:
        session["csrf_token"] = "csrf-test"
    return client.post("/login", data={"csrf_token": "csrf-test", "email": email, "password": password}, follow_redirects=False)
