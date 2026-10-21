from datetime import datetime, timedelta, timezone

import bcrypt
import jwt

from server.config import settings
from server.database import db
from server.security import decrypt
from tests.conftest import login


def test_login_create_reuse_and_wrong_password(client):
    assert client.post("/api/auth/login", json={}).status_code == 400
    first = client.post("/api/auth/login", json={"mssv": "student", "password": "mật khẩu"})
    assert first.status_code == 200
    student = first.json()["student"]
    assert set(student) == {"id", "mssv", "display_name", "portal_verified"}
    stored = db.one("SELECT * FROM students WHERE id = %s", (student["id"],))
    assert decrypt(stored["password"]) == "mật khẩu"
    second = client.post("/api/auth/login", json={"mssv": "student", "password": "mật khẩu"})
    assert second.json()["student"]["id"] == student["id"]
    assert client.post("/api/auth/login", json={"mssv": "student", "password": "wrong"}).status_code == 401
    decoded = jwt.decode(second.json()["token"], settings.jwt_secret, algorithms=["HS256"])
    assert decoded["exp"] - decoded["iat"] == 86400


def test_legacy_account_password_is_preserved(client):
    stored_hash = bcrypt.hashpw(b"old-password", bcrypt.gensalt()).decode()
    db.execute("INSERT INTO students (mssv, password, display_name) VALUES (%s, %s, %s)",
               ("legacy", stored_hash, "Sinh viên cũ"))
    login(client, "legacy", "old-password")
    stored = db.one("SELECT password FROM students WHERE mssv = %s", ("legacy",))
    assert decrypt(stored["password"]) == "old-password"


def test_auth_status_and_cors_contract(client):
    missing = client.get("/api/conversations")
    assert missing.status_code == 401 and missing.json()["success"] is False
    invalid = client.get("/api/conversations", headers={"Authorization": "Bearer invalid"})
    assert invalid.status_code == 403
    expired = jwt.encode({"id": 1, "exp": datetime.now(timezone.utc) - timedelta(seconds=1)},
                         settings.jwt_secret, algorithm="HS256")
    assert client.get("/api/conversations", headers={"Authorization": f"Bearer {expired}"}).status_code == 403
    allowed = client.options("/api/conversations", headers={"Origin": "http://localhost:5173",
                             "Access-Control-Request-Method": "POST", "Access-Control-Request-Headers": "authorization,content-type"})
    assert allowed.status_code == 200
    assert allowed.headers["access-control-allow-origin"] == "http://localhost:5173"
    denied = client.options("/api/conversations", headers={"Origin": "https://example.com",
                            "Access-Control-Request-Method": "GET"})
    assert denied.status_code == 400
    assert client.get("/api/health").json()["status"] == "OK"


def test_conversation_lifecycle_ownership_and_cascade(client):
    owner = login(client, "owner")
    outsider = login(client, "outsider")
    assert client.get("/api/conversations", headers=owner).json()["conversations"] == []
    created = client.post("/api/conversations", headers=owner)
    assert created.status_code == 201
    conversation = created.json()["conversation"]
    path = f"/api/conversations/{conversation['id']}"
    detail = client.get(path, headers=owner).json()
    assert detail["messages"][0]["role"] == "bot"
    assert "Chào" in detail["messages"][0]["text"]
    for method, suffix, body in (("GET", "", None), ("DELETE", "", None),
                                 ("PATCH", "/title", {"title": "no"}), ("PATCH", "/pin", {"isPinned": True})):
        assert client.request(method, path + suffix, headers=outsider, json=body).status_code == 404
    assert client.patch(path + "/title", headers=owner, json={"title": "  "}).status_code == 400
    renamed = client.patch(path + "/title", headers=owner, json={"title": "Môn học " * 40})
    assert len(renamed.json()["conversation"]["title"]) == 120
    assert client.patch(path + "/pin", headers=owner, json={"isPinned": True}).json()["conversation"]["is_pinned"] == 1
    assert client.get("/api/conversations", headers=owner).json()["conversations"][0]["message_count"] == 1
    assert client.patch(path + "/pin", headers=owner, json={"isPinned": False}).json()["conversation"]["pinned_at"] is None
    assert client.delete(path, headers=owner).json()["success"] is True
    assert client.get(path, headers=owner).status_code == 404
    assert db.one("SELECT COUNT(*) AS count FROM messages WHERE conversation_id = %s", (conversation["id"],))["count"] == 0


def test_sql_values_do_not_change_query_structure(client):
    mssv = "x' OR '1'='1"
    login(client, mssv)
    assert db.one("SELECT COUNT(*) AS count FROM students WHERE mssv = %s", (mssv,))["count"] == 1
