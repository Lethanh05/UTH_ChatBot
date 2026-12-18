"""Fresh Portal verification and independent, account-scoped Portal sessions."""

import hmac
import ipaddress
import os
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from enum import StrEnum
from typing import Protocol
from urllib.parse import urlsplit

import httpx
from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from fastapi import HTTPException

from server.config import settings
from server.database import db
from server.services import portal_cache, portal_client, portal_dashboard
from server.services.schedule_dates import parse_iso_date, period_for_date


class VerificationStatus(StrEnum):
    VERIFIED = "verified"
    INVALID_CREDENTIALS = "invalid_credentials"
    UNAVAILABLE = "unavailable"
    IDENTITY_MISMATCH = "identity_mismatch"
    ACCESS_DENIED = "access_denied"


@dataclass(frozen=True)
class VerifiedPortalAccount:
    mssv: str
    token: str = field(repr=False)
    expires_at: datetime
    display_name: str | None = None
    faculty: str | None = None
    source: str | None = None


@dataclass(frozen=True)
class VerificationResult:
    status: VerificationStatus
    account: VerifiedPortalAccount | None = None


class PortalVerifier(Protocol):
    def verify(self, username: str, password: str) -> VerificationResult:
        """Verify these credentials afresh through an authorized Portal connection."""
        ...


class PortalAdapterVerifier:
    def __init__(self, url: str, key: str, *, source: str | None = None):
        self.url = url.rstrip("/") + "/internal/portal/verify"
        self.key = key
        self.source = source

    def verify(self, username: str, password: str) -> VerificationResult:
        with httpx.Client(timeout=20.0, trust_env=False) as client:
            response = client.post(
                self.url,
                headers={"X-Portal-Adapter-Key": self.key},
                json={"username": username, "password": password},
            )

        if response.status_code == 401:
            return VerificationResult(VerificationStatus.INVALID_CREDENTIALS)
        if response.status_code == 409:
            return VerificationResult(VerificationStatus.IDENTITY_MISMATCH)
        if response.status_code == 403:
            return VerificationResult(VerificationStatus.ACCESS_DENIED)
        if response.status_code != 200:
            return VerificationResult(VerificationStatus.UNAVAILABLE)

        payload = response.json()
        if not isinstance(payload, dict):
            raise ValueError("Portal adapter returned an invalid response")
        mssv = payload.get("mssv")
        token = payload.get("token")
        expires_value = payload.get("expires_at")
        if not isinstance(mssv, str) or not isinstance(token, str) or not isinstance(expires_value, str):
            raise ValueError("Portal adapter response is missing account credentials")
        try:
            expires_at = datetime.fromisoformat(expires_value.replace("Z", "+00:00"))
        except ValueError:
            raise ValueError("Portal adapter returned an invalid token expiry") from None

        display_name = payload.get("display_name")
        faculty = payload.get("faculty")
        if display_name is not None and not isinstance(display_name, str):
            display_name = None
        if faculty is not None and not isinstance(faculty, str):
            faculty = None
        account = VerifiedPortalAccount(
            mssv=mssv,
            token=token,
            expires_at=expires_at,
            display_name=display_name,
            faculty=faculty,
            source=self.source,
        )
        return VerificationResult(VerificationStatus.VERIFIED, account)


def get_portal_verifier() -> PortalVerifier | None:
    url = settings.portal_adapter_url
    key = settings.portal_adapter_key
    if not url or not key:
        return None

    parsed = urlsplit(url)
    if parsed.scheme not in {"https", "http"} or not parsed.hostname or parsed.username or parsed.password:
        return None
    if parsed.scheme != "https":
        try:
            if not ipaddress.ip_address(parsed.hostname).is_loopback and parsed.hostname != "localhost":
                return None
        except ValueError:
            if parsed.hostname != "localhost":
                return None
    return PortalAdapterVerifier(url, key, source=settings.portal_adapter_source or None)


def verify_portal_credentials(verifier: PortalVerifier | None, username: str, password: str) -> VerificationResult:
    unavailable = VerificationResult(VerificationStatus.UNAVAILABLE)
    if verifier is None:
        return unavailable
    try:
        result = verifier.verify(username, password)
    except (httpx.RequestError, ConnectionError, TimeoutError, ValueError):
        return unavailable
    if not isinstance(result, VerificationResult):
        return unavailable
    if result.status in (
        VerificationStatus.INVALID_CREDENTIALS,
        VerificationStatus.IDENTITY_MISMATCH,
        VerificationStatus.ACCESS_DENIED,
    ):
        return VerificationResult(result.status)
    account = result.account
    if result.status != VerificationStatus.VERIFIED or not isinstance(account, VerifiedPortalAccount):
        return unavailable
    if not isinstance(account.mssv, str) or not account.mssv:
        return unavailable
    if account.mssv != username:
        return VerificationResult(VerificationStatus.IDENTITY_MISMATCH)
    if (not isinstance(account.token, str) or not 1 <= len(account.token) <= 8192
            or any(not 33 <= ord(character) <= 126 for character in account.token)
            or not isinstance(account.expires_at, datetime) or account.expires_at.utcoffset() is None
            or account.expires_at <= datetime.now(timezone.utc)):
        return unavailable
    return result


def _session_cipher() -> AESGCM:
    key = hmac.digest(settings.encryption_key.encode("utf-8"), b"UTH Chatbot Portal session v1", "sha256")
    return AESGCM(key)


def save_portal_session(student_id: int, account: VerifiedPortalAccount, *, fallback_enabled=False, connection=None) -> None:
    nonce = os.urandom(12)
    sealed = nonce + _session_cipher().encrypt(nonce, account.token.encode("utf-8"), str(student_id).encode("ascii"))
    expires_at = account.expires_at.astimezone(timezone.utc).replace(tzinfo=None)
    db.execute(
        """INSERT INTO student_portal_access
               (student_id, verified_at, fallback_enabled, session_token, session_expires_at, session_source)
           VALUES (%s, UTC_TIMESTAMP(6), %s, %s, %s, %s)
           ON DUPLICATE KEY UPDATE verified_at = UTC_TIMESTAMP(6), fallback_enabled = %s,
                                   session_token = %s, session_expires_at = %s, session_source = %s""",
        (student_id, fallback_enabled, sealed, expires_at, account.source,
         fallback_enabled, sealed, expires_at, account.source), connection=connection,
    )


def update_portal_profile(student_id, account, *, connection):
    def clean(value):
        if not isinstance(value, str):
            return None
        value = value.strip()
        return value[:100] if value and value.casefold() not in ("chưa cập nhật", "chua cap nhat") else None

    name, faculty = clean(account.display_name), clean(account.faculty)
    if name or faculty:
        db.execute(
            """UPDATE students SET display_name = COALESCE(%s, display_name),
                                  faculty = COALESCE(%s, faculty) WHERE id = %s""",
            (name, faculty, student_id), connection=connection,
        )
    return bool(name or faculty)


def _active_portal_session_row(student_id: int):
    row = db.one(
        """SELECT session_token, session_source FROM student_portal_access
           WHERE student_id = %s AND session_expires_at > UTC_TIMESTAMP(6)""",
        (student_id,),
    )
    # A legacy session has no trusted issuer. Reverify before using the Android adapter.
    if row and row["session_source"] is None and settings.portal_adapter_source == "android":
        return None
    return row


def active_portal_session(student_id: int) -> bytes | None:
    row = _active_portal_session_row(student_id)
    return row["session_token"] if row else None


def portal_session_required():
    return HTTPException(403, {"success": False, "code": "portal_session_required",
                               "message": "Vui lòng xác thực Portal trước khi xem lịch học."})


def _read_account_session(student_id: int, allowed_sources: set, unavailable: HTTPException):
    row = _active_portal_session_row(student_id)
    if not row or not row["session_token"]:
        raise unavailable
    if row["session_source"] not in allowed_sources:
        raise HTTPException(409, {"success": False, "code": "portal_source_unavailable",
                                  "message": "Phiên Portal hiện tại không hỗ trợ mục tra cứu này."})
    sealed = row["session_token"]
    try:
        token = _session_cipher().decrypt(sealed[:12], sealed[12:], str(student_id).encode("ascii")).decode("utf-8")
    except (InvalidTag, ValueError, UnicodeError):
        raise unavailable from None
    return sealed, token


def _expire_portal_session(student_id, sealed):
    db.execute(
        """UPDATE student_portal_access SET session_token = NULL, session_expires_at = NULL, session_source = NULL
           WHERE student_id = %s AND session_token = %s""",
        (student_id, sealed),
    )


def get_schedule_for_student(student_id: int, date: str, scope: str, *, fallback=False, refresh=False):
    period = period_for_date(parse_iso_date(date), scope)
    resource = f"web:{scope}:{period.start}"
    ttl = portal_cache.schedule_ttl(period)
    day = period.start if scope == "day" else None
    if fallback:
        return portal_cache.lookup(student_id, resource, ttl, None, day=day)
    unavailable = portal_session_required()
    sealed, token = _read_account_session(student_id, {None, "web"}, unavailable)

    def fetch():
        payload = portal_client.get_schedule(token, date=period.start.isoformat(), scope=scope)
        rows = payload.get("schedule") if isinstance(payload, dict) else None
        if not isinstance(rows, list) or any(not isinstance(row, dict) or not row for row in rows):
            raise HTTPException(502, "Portal trả dữ liệu lịch học thiếu hoặc sai định dạng.")
        return {"schedule": rows, "date": payload.get("date"), "scope": scope}

    try:
        return portal_cache.lookup(student_id, resource, ttl, fetch, refresh=refresh, day=day)
    except HTTPException as error:
        if error.status_code != 401:
            raise
        _expire_portal_session(student_id, sealed)
        raise unavailable from None


def academic_session_required():
    return HTTPException(403, {"success": False, "code": "portal_session_required",
                               "message": "Vui lòng xác thực Portal trước khi xem tổng quan học tập."})


def get_academic_summary(student_id: int, mssv: str, *, fallback=False, refresh=False, progress_only=False):
    ttl = timedelta(days=7 if progress_only else 1)
    return _android_record(student_id, mssv, "android:dashboard", ttl, portal_dashboard.get_summary,
                           fallback=fallback, refresh=refresh)


def get_profile_for_student(student_id, mssv, *, fallback=False, refresh=False):
    return _android_record(student_id, mssv, "android:profile", timedelta(days=180), portal_dashboard.get_profile,
                           fallback=fallback, refresh=refresh)


def _android_record(student_id, mssv, resource, ttl, reader, *, fallback, refresh):
    if fallback:
        return portal_cache.lookup(student_id, resource, ttl, None)
    unavailable = academic_session_required()
    sealed, token = _read_account_session(student_id, {"android"}, unavailable)

    def fetch():
        return {**reader(token, mssv), "source": "uth_android"}

    try:
        return portal_cache.lookup(student_id, resource, ttl, fetch, refresh=refresh)
    except HTTPException as error:
        if error.status_code != 401:
            raise
        _expire_portal_session(student_id, sealed)
        raise unavailable from None
