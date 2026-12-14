import io
from datetime import date, timedelta

from app import streaks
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


# ---------- habits ----------
def test_streak_maths():
    today = date(2026, 12, 8)
    days = {today - timedelta(days=i) for i in (1, 2, 3, 5, 6, 7, 8, 9)}
    assert streaks.current_streak(days, today) == 3  # today not done yet: streak ends yesterday
    assert streaks.current_streak(days | {today}, today) == 4
    assert streaks.best_streak(days) == 5  # days 5..9
    assert streaks.last_n({today}, today, 3) == [False, False, True]


def test_habit_flow(client, auth):
    h = client.post("/api/habits", json={"name": "Read", "emoji": "📚", "color": "#ff0000"}, headers=auth).json()
    today = date.today()
    for i in (0, 1, 2):
        r = client.post(
            f"/api/habits/{h['id']}/toggle", params={"day": (today - timedelta(days=i)).isoformat()}, headers=auth
        )
    body = r.json()
    assert body["current_streak"] == 3 and body["done_today"] and body["total"] == 3
    # toggling again removes the check
    body = client.post(f"/api/habits/{h['id']}/toggle", headers=auth).json()
    assert not body["done_today"] and body["current_streak"] == 2
    hist = client.get(f"/api/habits/{h['id']}/history", headers=auth).json()
    assert len(hist["days"]) == 2


def test_habit_rules(client, auth):
    h = client.post("/api/habits", json={"name": "Run"}, headers=auth).json()
    future = (date.today() + timedelta(days=1)).isoformat()
    assert client.post(f"/api/habits/{h['id']}/toggle", params={"day": future}, headers=auth).status_code == 422
    assert client.post("/api/habits", json={"name": "X", "color": "red"}, headers=auth).status_code == 422
    other = register(client)
    assert client.post(f"/api/habits/{h['id']}/toggle", headers=other).status_code == 404


def test_demo_has_habits(client):
    t = client.post("/api/auth/login", json={"email": "demo@taskflow.dev", "password": "demo1234"}).json()["token"]
    habits = client.get("/api/habits", headers={"Authorization": f"Bearer {t}"}).json()
    assert len(habits) == 5 and max(h["best_streak"] for h in habits) >= 6


# ---------- account / privacy ----------
def _png(size=(600, 400)):
    from PIL import Image

    buf = io.BytesIO()
    img = Image.new("RGB", size, (200, 30, 30))
    exif = Image.Exif()
    exif[0x010F] = "SecretCam"  # camera make, stands in for GPS data
    img.save(buf, "JPEG", exif=exif)
    return buf.getvalue()


def test_avatar_upload_resizes_and_strips_exif(client, auth):
    from PIL import Image

    r = client.post("/api/account/avatar", files={"file": ("me.jpg", _png(), "image/jpeg")}, headers=auth)
    assert r.status_code == 200 and r.json()["avatar_version"] == 1
    img_bytes = client.get("/api/account/avatar", headers=auth).content
    img = Image.open(io.BytesIO(img_bytes))
    assert img.size == (256, 256)
    assert not dict(img.getexif())  # metadata removed


def test_avatar_rejects_non_images(client, auth):
    r = client.post("/api/account/avatar", files={"file": ("x.png", b"not an image", "image/png")}, headers=auth)
    assert r.status_code == 422
    r = client.post("/api/account/avatar", files={"file": ("x.txt", b"hello", "text/plain")}, headers=auth)
    assert r.status_code == 415


def test_export_and_delete_account(client):
    headers = register(client, email="gone@example.com")
    client.post("/api/tasks", json={"title": "Secret task"}, headers=headers)
    exported = client.get("/api/account/export", headers=headers)
    assert exported.status_code == 200 and "Secret task" in exported.text
    assert client.request("DELETE", "/api/account", json={"password": "wrong"}, headers=headers).status_code == 403
    assert client.request("DELETE", "/api/account", json={"password": "secret123"}, headers=headers).status_code == 204
    assert client.get("/api/tasks", headers=headers).status_code == 401
    assert (
        client.post("/api/auth/login", json={"email": "gone@example.com", "password": "secret123"}).status_code == 401
    )


def test_password_change_logs_out_everywhere(client):
    headers = register(client, email="pw@example.com")
    r = client.post(
        "/api/account/password", json={"current_password": "secret123", "new_password": "newsecret99"}, headers=headers
    )
    assert r.status_code == 204
    assert client.get("/api/tasks", headers=headers).status_code == 401
    assert (
        client.post("/api/auth/login", json={"email": "pw@example.com", "password": "newsecret99"}).status_code == 200
    )


def test_login_brute_force_is_blocked(client):
    from app.routers import auth as auth_router

    auth_router.failed.clear()
    register(client, email="bf@example.com")
    codes = [
        client.post("/api/auth/login", json={"email": "bf@example.com", "password": "nope-nope"}).status_code
        for _ in range(6)
    ]
    assert codes[:5] == [401] * 5 and codes[5] == 429
    auth_router.failed.clear()


def test_demo_account_is_protected(client):
    tok = client.post("/api/auth/login", json={"email": "demo@taskflow.dev", "password": "demo1234"}).json()["token"]
    h = {"Authorization": f"Bearer {tok}"}
    assert (
        client.post("/api/account/avatar", files={"file": ("a.jpg", _png(), "image/jpeg")}, headers=h).status_code
        == 403
    )
    assert (
        client.post(
            "/api/account/password", json={"current_password": "demo1234", "new_password": "hacked123"}, headers=h
        ).status_code
        == 403
    )
    assert client.request("DELETE", "/api/account", json={"password": "demo1234"}, headers=h).status_code == 403
