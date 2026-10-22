from datetime import datetime, timezone

import httpx
from fastapi import HTTPException

from server.database import db
from server.services import chatbot, portal_client
from tests.conftest import login


def conversation(client, headers):
    result = client.post("/api/conversations", headers=headers)
    assert result.status_code == 201
    return f"/api/conversations/{result.json()['conversation']['id']}"


def test_portal_verification_updates_profile_and_preserves_contract(client, monkeypatch):
    headers = login(client)
    seen = []
    def authenticate(request):
        seen.append(request)
        return {"status": "success", "student": {"mssv": "test-student", "display_name": "Nguyễn Văn A", "faculty": "CNTT"},
                "source_endpoint": "profile", "dashboard_json": {"body": {"name": "Nguyễn Văn A"}}}
    monkeypatch.setattr(portal_client, "auth_and_get_info", authenticate)
    assert client.post("/api/portal/authenticate").status_code == 401
    response = client.post("/api/portal/authenticate", headers=headers)
    assert response.status_code == 200
    payload = response.json()
    assert payload["verified"] is True and payload["profileFetched"] is True
    assert payload["student"]["faculty"] == "CNTT"
    assert seen[0].username == "test-student" and seen[0].password == "test-password"
    assert db.one("SELECT portal_verified FROM students WHERE mssv = %s", ("test-student",))["portal_verified"] == 1
    assert "password" not in str(payload)


def test_portal_partial_profile_and_upstream_errors(client, monkeypatch):
    headers = login(client)
    monkeypatch.setattr(portal_client, "auth_and_get_info", lambda request: {"status": "success", "student": {}})
    payload = client.post("/api/portal/authenticate", headers=headers).json()
    assert payload["verified"] is True and payload["profileFetched"] is False
    assert payload["ho_ten"] == "Sinh viên test-student"
    def failure(request):
        raise HTTPException(401, "Sai MSSV hoặc mật khẩu portal.")
    monkeypatch.setattr(portal_client, "auth_and_get_info", failure)
    response = client.post("/api/portal/authenticate", headers=headers)
    assert response.status_code == 401
    assert response.json() == {"success": False, "message": "Sai MSSV hoặc mật khẩu portal."}


def test_portal_schedule_requires_verification_and_preserves_date(client, monkeypatch):
    headers = login(client)
    assert client.post("/api/portal/schedule", headers=headers, json={}).status_code == 400
    body = {"date": "2026-10-22"}
    assert client.post("/api/portal/schedule", headers=headers, json=body).status_code == 403
    db.execute("UPDATE students SET portal_verified = 1 WHERE mssv = %s", ("test-student",))
    def schedule(request, date, scope):
        assert request.username == "test-student" and date == body["date"] and scope == "day"
        return {"date": "22/10/2026", "schedule": [{"ten_mon": "Toán"}]}
    monkeypatch.setattr(portal_client, "get_schedule", schedule)
    result = client.post("/api/portal/schedule", headers=headers, json=body)
    assert result.json() == {"success": True, "date": "22/10/2026", "schedule": [{"ten_mon": "Toán"}]}


def test_messages_save_user_bot_title_and_schedule_table(client, monkeypatch):
    headers = login(client)
    path = conversation(client, headers)
    assert client.post(path + "/messages", headers=headers, json={"text": " "}).status_code == 400
    own = client.post(path + "/messages", headers=headers, json={"text": "Mình là ai?"})
    assert own.status_code == 201 and "test-student" in own.json()["botMessage"]["text"]
    assert client.get(path, headers=headers).json()["conversation"]["title"] == "Mình là ai?"
    blocked = client.post(path + "/messages", headers=headers, json={"text": "Lịch học tuần này"})
    assert "xác thực" in blocked.json()["botMessage"]["text"]
    db.execute("UPDATE students SET portal_verified = 1 WHERE mssv = %s", ("test-student",))
    calls = []
    def schedule(request, date, scope):
        calls.append((date, scope))
        return {"date": "21/10/2026", "schedule": [{"ngay_hoc": "21/10/2026", "ten_mon": "Toán",
                "phong_hoc": "A1", "thoi_gian": "07:00 - 09:00"}]}
    monkeypatch.setattr(portal_client, "get_schedule", schedule)
    response = client.post(path + "/messages", headers=headers, json={"text": "Lịch học tuần này"})
    table = response.json()["botMessage"]
    assert table["type"] == "TABLE"
    assert table["data"] == [{"date": "21/10/2026", "subject": "Toán", "room": "A1", "time": "07:00 - 09:00"}]
    saved = client.get(path, headers=headers).json()["messages"]
    assert saved[-1]["data"] == table["data"]
    assert len(saved) == 7
    assert client.get(path, headers=headers).json()["conversation"]["title"] == "Mình là ai?"
    assert calls[0][1] == "week"
    client.post(path + "/messages", headers=headers, json={"text": "Lịch học ngày mai"})
    # A language port must preserve today's existing behavior, not introduce date features.
    assert calls[-1] == (datetime.now(timezone.utc).date().isoformat(), "day")
    other = login(client, "another-student")
    assert client.post(path + "/messages", headers=other, json={"text": "Mình là ai?"}).status_code == 404


def test_ai_prompt_remains_single_turn_and_omits_credentials(client, monkeypatch):
    headers = login(client)
    path = conversation(client, headers)
    prompts = []
    def generate(prompt):
        prompts.append(prompt)
        return "Mình có thể hỗ trợ bạn."
    monkeypatch.setattr(chatbot, "generate_with_gemini_fallback", generate)
    for question in ("Câu hỏi đầu tiên", "Câu hỏi thứ hai"):
        response = client.post(path + "/messages", headers=headers, json={"text": question})
        assert response.status_code == 201
        assert response.json()["botMessage"]["text"] == "Mình có thể hỗ trợ bạn."
    assert "Câu hỏi đầu tiên" not in prompts[-1]
    assert "test-password" not in prompts[-1]


def test_ai_unconfigured_and_portal_failure_return_saved_text(client, monkeypatch):
    headers = login(client)
    path = conversation(client, headers)
    result = client.post(path + "/messages", headers=headers, json={"text": "Xin chào"})
    assert "GEMINI_API_KEY" in result.json()["botMessage"]["text"]
    db.execute("UPDATE students SET portal_verified = 1 WHERE mssv = %s", ("test-student",))
    def unavailable(*args, **kwargs):
        raise HTTPException(503, "Portal unavailable")
    monkeypatch.setattr(portal_client, "get_schedule", unavailable)
    response = client.post(path + "/messages", headers=headers, json={"text": "lịch học"})
    assert response.status_code == 201 and response.json()["botMessage"]["type"] == "TEXT"
    assert "Không thể lấy lịch học" in response.json()["botMessage"]["text"]


def test_gemini_rest_request_preserves_models_and_retry(monkeypatch):
    monkeypatch.setattr(chatbot, "settings", type("Config", (), {"gemini_api_key": "test-key"})())
    original_client = httpx.Client
    requests = []
    sleeps = []
    def respond(request):
        requests.append(request)
        if len(requests) == 1:
            return httpx.Response(503, json={"error": {"message": "busy"}})
        return httpx.Response(200, json={"candidates": [{"content": {"parts": [{"text": "Xin "}, {"text": "chào"}]}}]})
    monkeypatch.setattr(chatbot.httpx, "Client", lambda **kwargs: original_client(transport=httpx.MockTransport(respond), **kwargs))
    monkeypatch.setattr(chatbot.time, "sleep", sleeps.append)
    assert chatbot.generate_with_gemini_fallback("Question") == "Xin chào"
    assert chatbot.GEMINI_MODELS[0] in str(requests[0].url)
    assert chatbot.GEMINI_MODELS[1] in str(requests[1].url)
    assert requests[0].headers["x-goog-api-key"] == "test-key"
    assert b'"role":"user"' in requests[0].content
    assert sleeps == [1.2]


def test_existing_portal_schedule_mapping_without_live_requests(monkeypatch):
    monkeypatch.setattr(portal_client, "get_portal_token", lambda user, password: ("token", "cache"))
    class Response:
        status_code = 200
        def json(self):
            return {"body": [
                {"ngayBatDauHoc": "21/10/2026", "tenMonHoc": "Toán", "tuGio": "07:00", "denGio": "09:00", "tenPhong": "A1"},
                {"ngayBatDauHoc": "22/10/2026", "tenMonHoc": "Lý", "tuGio": "09:00", "denGio": "11:00", "tenPhong": "B1"},
            ]}
    class Session:
        def __enter__(self):
            return self
        def __exit__(self, *args):
            pass
        def get(self, *args, **kwargs):
            return Response()
    monkeypatch.setattr(portal_client.requests, "Session", Session)
    request = portal_client.LoginRequest(username="student", password="password")
    day = portal_client.get_schedule(request, "2026-10-21", "day")
    week = portal_client.get_schedule(request, "2026-10-21", "week")
    assert len(day["schedule"]) == 1 and len(week["schedule"]) == 2
    assert day["schedule"][0]["phong_hoc"] == "A1"


def test_portal_login_accepts_xml_token_without_logging_response_secret(monkeypatch, capsys):
    secret_token = "portal-token-must-not-appear-in-logs"
    response_xml = (
        "<Response><success>true</success><status>200</status>"
        "<message>Đăng nhập thành công</message><token>" + secret_token + "</token></Response>"
    )

    class Response:
        status_code = 200
        text = response_xml
        def json(self):
            raise ValueError("Portal returned XML")

    class Session:
        def __enter__(self):
            return self
        def __exit__(self, *args):
            pass
        def post(self, *args, **kwargs):
            return Response()

    monkeypatch.setattr(portal_client, "build_proxy_candidates", lambda **kwargs: [None])
    monkeypatch.setattr(portal_client.requests, "Session", Session)
    portal_client.SESSION_STORE.pop("xml-student", None)
    token, reason = portal_client.get_portal_token("xml-student", "test-password")
    assert token == secret_token and reason == "success"
    assert secret_token not in capsys.readouterr().out
    portal_client.SESSION_STORE.pop("xml-student", None)


def test_xml_empty_schedule_is_distinguished_from_malformed_portal_data(monkeypatch):
    monkeypatch.setattr(portal_client, "get_portal_token", lambda user, password: ("token", "cache"))

    class Response:
        status_code = 200
        def __init__(self, text):
            self.text = text
        def json(self):
            raise ValueError("Portal returned XML")

    class Session:
        body_xml = "<Response><success>true</success><body /></Response>"
        def __enter__(self):
            return self
        def __exit__(self, *args):
            pass
        def get(self, *args, **kwargs):
            return Response(self.body_xml)

    monkeypatch.setattr(portal_client.requests, "Session", Session)
    request = portal_client.LoginRequest(username="xml-student", password="test-password")
    empty = portal_client.get_schedule(request, "2026-10-22", "week")
    assert empty["schedule"] == []
    monkeypatch.setattr(Session, "body_xml", """
        <Response><success>true</success><body><item><ngayBatDauHoc>22/10/2026</ngayBatDauHoc>
        <tenMonHoc>Kiểm thử</tenMonHoc><tuGio>07:00</tuGio><denGio>09:00</denGio>
        <tenPhong>A1</tenPhong></item></body></Response>
    """)
    one_row = portal_client.get_schedule(request, "2026-10-22", "week")
    assert len(one_row["schedule"]) == 1 and one_row["schedule"][0]["ten_mon"] == "Kiểm thử"
    monkeypatch.setattr(Session, "body_xml", "<Response><success>false</success><body /></Response>")
    try:
        portal_client.get_schedule(request, "2026-10-22", "week")
    except HTTPException as error:
        assert error.status_code == 502
        assert "không lấy được" in error.detail
    else:
        raise AssertionError("Portal success=false must not be reported as an empty schedule")
    monkeypatch.setattr(Session, "body_xml", "<Response><success>true</success><message>ok</message></Response>")
    try:
        portal_client.get_schedule(request, "2026-10-22", "week")
    except HTTPException as error:
        assert error.status_code == 502
        assert "thiếu" in error.detail
    else:
        raise AssertionError("A Portal response without a schedule body must not look like an empty schedule")


def test_chatbot_explicitly_reports_empty_schedule_and_portal_errors(monkeypatch):
    student = {"mssv": "xml-student", "portal_verified": 1, "decryptedPassword": "test-password"}
    monkeypatch.setattr(portal_client, "get_schedule", lambda *args, **kwargs: {"date": "22/10/2026", "schedule": []})
    empty_message = chatbot.generate_bot_response("Lịch học tuần này", student)["text"]
    assert "không tìm thấy lịch học" in empty_message

    def unavailable(*args, **kwargs):
        raise HTTPException(503, "Portal unavailable")
    monkeypatch.setattr(portal_client, "get_schedule", unavailable)
    error_message = chatbot.generate_bot_response("Lịch học tuần này", student)["text"]
    assert "Portal hoặc kết nối" in error_message


def test_bootstrap_adds_legacy_columns_without_losing_accounts(client):
    login(client, "legacy-schema")
    db.execute("ALTER TABLE students DROP COLUMN portal_verified")
    db.execute("ALTER TABLE conversations DROP COLUMN is_pinned, DROP COLUMN pinned_at")
    db.initialize()
    assert db.one("SELECT portal_verified FROM students WHERE mssv = %s", ("legacy-schema",))["portal_verified"] == 0
    assert db.one("SHOW COLUMNS FROM conversations LIKE %s", ("pinned_at",)) is not None
