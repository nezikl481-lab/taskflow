from datetime import date, timedelta

from app.security import hash_password, verify_password
from tests.conftest import register


def test_password_hashing():
    h = hash_password("secret123")
    assert h != "secret123" and h.startswith("pbkdf2_sha256$")
    assert verify_password("secret123", h)
    assert not verify_password("wrong", h)
    assert hash_password("secret123") != h  # different salt every time


def test_register_and_login(client):
    register(client, email="kasia@example.com")
    dup = client.post("/api/auth/register", json={"email": "KASIA@example.com", "name": "K", "password": "x" * 8})
    assert dup.status_code in (409, 422)

    ok = client.post("/api/auth/login", json={"email": "kasia@example.com", "password": "secret123"})
    assert ok.status_code == 200
    me = client.get("/api/auth/me", headers={"Authorization": f"Bearer {ok.json()['token']}"})
    assert me.json()["email"] == "kasia@example.com"

    bad = client.post("/api/auth/login", json={"email": "kasia@example.com", "password": "nope-nope"})
    assert bad.status_code == 401


def test_short_password_rejected(client):
    r = client.post("/api/auth/register", json={"email": "a@example.com", "name": "Al", "password": "123"})
    assert r.status_code == 422


def test_tasks_need_login(client):
    assert client.get("/api/tasks").status_code == 401
    assert client.get("/api/tasks", headers={"Authorization": "Bearer fake"}).status_code == 401


def test_logout_invalidates_token(client, auth):
    assert client.post("/api/auth/logout", headers=auth).status_code == 204
    assert client.get("/api/tasks", headers=auth).status_code == 401


def test_crud(client, auth):
    r = client.post("/api/tasks", json={"title": "Buy milk", "priority": "high"}, headers=auth)
    assert r.status_code == 201
    task = r.json()
    assert task["status"] == "todo"

    r = client.patch(f"/api/tasks/{task['id']}", json={"status": "done"}, headers=auth)
    assert r.json()["status"] == "done" and r.json()["completed_at"]
    assert r.json()["title"] == "Buy milk"  # PATCH keeps fields that were not sent

    r = client.patch(f"/api/tasks/{task['id']}", json={"status": "todo"}, headers=auth)
    assert r.json()["completed_at"] is None

    assert client.delete(f"/api/tasks/{task['id']}", headers=auth).status_code == 204
    assert client.get(f"/api/tasks/{task['id']}", headers=auth).status_code == 404


def test_users_see_only_their_tasks(client, auth):
    other = register(client)
    tid = client.post("/api/tasks", json={"title": "Secret"}, headers=auth).json()["id"]
    assert client.get(f"/api/tasks/{tid}", headers=other).status_code == 404
    assert client.patch(f"/api/tasks/{tid}", json={"title": "hacked"}, headers=other).status_code == 404
    assert client.get("/api/tasks", headers=other).json() == []


def test_filters_sort_and_overdue(client, auth):
    yesterday = (date.today() - timedelta(days=1)).isoformat()
    soon = (date.today() + timedelta(days=3)).isoformat()
    client.post("/api/tasks", json={"title": "Late report", "due_date": yesterday, "priority": "low"}, headers=auth)
    client.post("/api/tasks", json={"title": "Plan trip", "due_date": soon, "priority": "high"}, headers=auth)
    client.post("/api/tasks", json={"title": "No deadline", "status": "in_progress"}, headers=auth)

    by_due = [t["title"] for t in client.get("/api/tasks", params={"sort": "due"}, headers=auth).json()]
    assert by_due == ["Late report", "Plan trip", "No deadline"]

    by_priority = client.get("/api/tasks", params={"sort": "priority"}, headers=auth).json()
    assert by_priority[0]["priority"] == "high"

    late = [t for t in client.get("/api/tasks", headers=auth).json() if t["overdue"]]
    assert [t["title"] for t in late] == ["Late report"]

    found = client.get("/api/tasks", params={"q": "trip"}, headers=auth).json()
    assert [t["title"] for t in found] == ["Plan trip"]

    in_progress = client.get("/api/tasks", params={"status": "in_progress"}, headers=auth).json()
    assert [t["title"] for t in in_progress] == ["No deadline"]

    stats = client.get("/api/tasks/stats", headers=auth).json()
    assert stats == {"total": 3, "todo": 2, "in_progress": 1, "done": 0, "overdue": 1, "done_last_7_days": 0}


def test_demo_account_exists(client):
    r = client.post("/api/auth/login", json={"email": "demo@taskflow.dev", "password": "demo1234"})
    assert r.status_code == 200
    tasks = client.get("/api/tasks", headers={"Authorization": f"Bearer {r.json()['token']}"}).json()
    assert len(tasks) >= 5
