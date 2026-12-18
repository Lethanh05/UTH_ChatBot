import hmac
import os
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path
from time import time
from uuid import UUID, uuid5

from dotenv import load_dotenv
from fastapi import FastAPI, Header, HTTPException
from pydantic import BaseModel, SecretStr, Field
import requests


BASE_URL = "https://portal-publicapp.ut.edu.vn/api/v1"
LOGIN_URL = f"{BASE_URL}/user/login"
REQUEST_TIMEOUT_SECONDS = 15
USER_AGENT = "okhttp/4.12.0"
CAPTCHA = "eweqweqweqweq"   
OTP_REQUIRED = "UTH yêu cầu xác thực OTP..."
CHALLENGE = "Portal yêu cầu xác minh bảo mật..."
UNAVAILABLE = "Không thể kết nối đến dịch vụ đăng nhập Portal..."
LIMITED = "Portal đang giới hạn yêu cầu..."
INVALID = "Sai thông tin đăng nhập Portal."
UNEXPECTED = "Portal chưa cấp phiên đăng nhập có thể sử dụng."
DEVICE_NAMESPACE = UUID("63df41e2-3003-4f4b-b464-43046afb672e")


def _request(method, path, *, headers=None, **kwargs):
    with requests.Session() as session:
        session.trust_env = False
        for attempt in range(2):
            try:
                request_method = getattr(session, method.lower(), session.request)
                return request_method(
                    path if path.startswith(("http://", "https://")) else f"{BASE_URL}/{path}",
                    headers={"Accept": "application/json", **(headers or {})},
                    allow_redirects=False,
                    timeout=REQUEST_TIMEOUT_SECONDS,
                    **kwargs,
                )
            except requests.RequestException:
                if attempt:
                    raise


def is_challenge(response):
    return response.headers.get("cf-mitigated", "").lower() == "challenge"


def is_json(response):
    ct = response.headers.get("content-type", "").lower()
    return "json" in ct


def retry_delay(value):
    try:
        return max(1, int(value))
    except (TypeError, ValueError):
        try:
            return max(1, int(parsedate_to_datetime(value).timestamp() - time.time()))
        except (TypeError, ValueError, OverflowError):
            return 300


def portal_login(chat_id, user, password):
    device_id = uuid5(DEVICE_NAMESPACE, f"{chat_id}:{user.casefold()}")
    try:
        response = _request(
            "POST",
            LOGIN_URL,
            headers={"User-Agent": USER_AGENT},
            params={"g-recaptcha-response": CAPTCHA},
            json={
                "username": user,
                "password": password,
                "deviceId": str(device_id),
                "deviceModel": "2412DPC0AG",
                "deviceName": "onyx",
                "deviceVersion": "15",
                "platform": "Android",
                "versionApp": "2.0.26",
                "lang": "vi",
                "lat": 0.0,
                "long": 0.0,
                "fcmToken": "",
            },
        )
    except requests.RequestException:
        return None, UNAVAILABLE, None
    if response is None or response.status_code >= 500:
        return None, UNAVAILABLE, None
    if response.status_code == 429:
        return None, LIMITED, response.headers.get("Retry-After")

    # FIX 2: phân biệt 403 JSON (server logic) vs 403 HTML (challenge)
    if response.status_code == 403:
        if is_challenge(response):
            return None, CHALLENGE, None
        # 403 JSON — có thể thiếu field payload
        try:
            data = response.json()
            msg = data.get("message", "") if isinstance(data, dict) else ""
        except ValueError:
            msg = ""
        print(f"[login] 403 JSON: {msg}")
        return None, f"403: {msg or 'payload không hợp lệ'}", None

    # FIX 3: kiểm tra content-type trước khi parse JSON
    if not is_json(response):
        print(f"[login] Non-JSON response: content-type={response.headers.get('content-type')}, "
              f"body={response.text[:200]}")
        return None, UNEXPECTED, None

    try:
        data = response.json()
    except ValueError:
        return None, UNEXPECTED, None
    if not isinstance(data, dict):
        return None, UNEXPECTED, None

    status = data.get("status")
    if status == 429:
        return None, LIMITED, response.headers.get("Retry-After")

    if response.status_code == 200 and data.get("success") is True:
        token = data.get("token")
        if not token:
            return None, OTP_REQUIRED, None
        if status in (None, 200) and isinstance(token, str):
            return token, "Thành công", None

    message = str(data.get("message") or "").casefold()
    if response.status_code in (200, 400, 401) and any(
        t in message for t in ("sai thông tin đăng nhập", "sai mật khẩu", "invalid credentials")
    ):
        return None, INVALID, None
    return None, UNEXPECTED, None


def schedule(token, date, *, daily):
    path = "lichhoc/ngay" if daily else "lichhoc/tuan"
    return _request(
        "GET", path,
        params={"date": date},
        headers={"Authorization": f"Bearer {token}"},
    )


def monthly_schedule(token, month_start):
    return _request(
        "GET", "lichhoc/thang",
        params={"date": month_start},
        headers={"Authorization": f"Bearer {token}"},
    )


load_dotenv(Path(__file__).resolve().parent / ".env")
PORTAL_ADAPTER_KEY = os.getenv("PORTAL_ADAPTER_KEY", "")

app = FastAPI(title="UTH Android Portal Adapter")


@app.get("/api/health")
def health():
    return {"status": "OK", "service": "uth-android-portal-adapter"}


class AndroidDevice(BaseModel):
    deviceId: str = Field(min_length=1, max_length=256)
    deviceModel: str = Field(min_length=1, max_length=128)
    deviceName: str = Field(min_length=1, max_length=128)
    deviceVersion: str = Field(min_length=1, max_length=64)
    versionApp: str = Field(min_length=1, max_length=64)
    platform: str = Field(default="Android", min_length=1, max_length=32)
    lang: str = Field(default="vi", min_length=1, max_length=16)
    lat: float = Field(default=0.0, ge=-90, le=90)
    long: float = Field(default=0.0, ge=-180, le=180)
    fcmToken: str = Field(default="", max_length=4096)


class LoginRequest(BaseModel):
    username: str = Field(min_length=1, max_length=128)
    password: SecretStr = Field(min_length=1)
    chat_id: str | None = Field(default=None, min_length=1, max_length=256)
    device: AndroidDevice | None = None
    captcha_response: SecretStr | None = Field(default=None, min_length=1)


def _portal_token(username: str, password: str, chat_id: str | None) -> str:
    token, message, retry_after = portal_login(chat_id or username, username, password)
    if token:
        return token
    if message == UNAVAILABLE:
        raise HTTPException(status_code=503, detail="Không thể kết nối Portal.") from None
    if message == LIMITED:
        headers = {"Retry-After": str(retry_after)} if retry_after else None
        raise HTTPException(
            status_code=429,
            detail="Portal đang giới hạn yêu cầu.",
            headers=headers,
        ) from None
    if message == CHALLENGE or message.startswith("403:"):
        raise HTTPException(
            status_code=403,
            detail="Portal từ chối yêu cầu hoặc yêu cầu xác minh.",
        ) from None
    if message in (INVALID, OTP_REQUIRED):
        raise HTTPException(status_code=401, detail=message) from None
    raise HTTPException(status_code=502, detail=UNEXPECTED) from None


@app.post("/api/login")
def login(req: LoginRequest):
    _portal_token(req.username, req.password.get_secret_value(), req.chat_id)
    return {"authenticated": True}


def verify_adapter_key(supplied_key: str | None) -> bool:
    return bool(PORTAL_ADAPTER_KEY and supplied_key and
                hmac.compare_digest(PORTAL_ADAPTER_KEY, supplied_key))


@app.post("/internal/portal/verify")
def verify_portal_for_backend(
    req: LoginRequest,
    x_portal_adapter_key: str | None = Header(default=None),
):
    if not verify_adapter_key(x_portal_adapter_key):
        raise HTTPException(status_code=401, detail="Invalid adapter credentials")

    token = _portal_token(req.username, req.password.get_secret_value(), req.chat_id)
    return {
        "mssv": req.username,
        "token": token,
        "expires_at": (datetime.now(timezone.utc) + timedelta(minutes=30)).isoformat(),
        "display_name": None,
        "faculty": None,
    }
