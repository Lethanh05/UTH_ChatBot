"""Fresh Portal verification and independent, account-scoped Portal sessions."""

import hmac
import os
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import StrEnum
from typing import Protocol

import httpx
from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from fastapi import HTTPException

from server.config import settings
from server.database import db
from server.services import portal_client


class VerificationStatus(StrEnum):
    VERIFIED = "verified"
    INVALID_CREDENTIALS = "invalid_credentials"
    UNAVAILABLE = "unavailable"
    IDENTITY_MISMATCH = "identity_mismatch"


@dataclass(frozen=True)
class VerifiedPortalAccount:
    mssv: str
    token: str = field(repr=False)
    expires_at: datetime
    display_name: str | None = None
    faculty: str | None = None


@dataclass(frozen=True)
class VerificationResult:
    status: VerificationStatus
    account: VerifiedPortalAccount | None = None


class PortalVerifier(Protocol):
    def verify(self, username: str, password: str) -> VerificationResult:
        """Verify these credentials afresh through an authorized Portal connection."""
        ...


def get_portal_verifier() -> PortalVerifier | None:
    # This deployment has no authorized Portal verification provider.
    return None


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
    if result.status in (VerificationStatus.INVALID_CREDENTIALS, VerificationStatus.IDENTITY_MISMATCH):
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
        """INSERT INTO student_portal_access (student_id, verified_at, fallback_enabled, session_token, session_expires_at)
           VALUES (%s, UTC_TIMESTAMP(6), %s, %s, %s) AS verified
           ON DUPLICATE KEY UPDATE verified_at = verified.verified_at, fallback_enabled = verified.fallback_enabled,
                                   session_token = verified.session_token,
                                   session_expires_at = verified.session_expires_at""",
        (student_id, fallback_enabled, sealed, expires_at), connection=connection,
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


def active_portal_session(student_id: int) -> bytes | None:
    row = db.one(
        """SELECT session_token FROM student_portal_access
           WHERE student_id = %s AND session_expires_at > UTC_TIMESTAMP(6)""",
        (student_id,),
    )
    return row["session_token"] if row else None


def portal_session_required():
    return HTTPException(403, {"success": False, "code": "portal_session_required",
                               "message": "Vui lòng xác thực Portal trước khi xem lịch học."})


def get_schedule_for_student(student_id: int, date: str, scope: str):
    sealed = active_portal_session(student_id)
    if not sealed:
        raise portal_session_required()
    try:
        token = _session_cipher().decrypt(sealed[:12], sealed[12:], str(student_id).encode("ascii")).decode("utf-8")
    except (InvalidTag, ValueError, UnicodeError):
        raise portal_session_required() from None
    try:
        payload = portal_client.get_schedule(token, date=date, scope=scope)
        rows = payload.get("schedule") if isinstance(payload, dict) else None
        if not isinstance(rows, list) or any(not isinstance(row, dict) for row in rows):
            raise HTTPException(502, "Portal trả dữ liệu lịch học thiếu hoặc sai định dạng.")
        return {**payload, "fetchedAt": datetime.now(timezone.utc).isoformat()}
    except HTTPException as error:
        if error.status_code != 401:
            raise
        db.execute(
            """UPDATE student_portal_access SET session_token = NULL, session_expires_at = NULL
               WHERE student_id = %s AND session_token = %s""",
            (student_id, sealed),
        )
        raise portal_session_required() from None
