"""Authenticated Portal verification and schedule endpoints."""

from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, SecretStr

from server.database import db
from server.services import portal_maintenance
from server.security import authenticate, hash_app_password, same_app_password
from server.services.app_sessions import confirm_portal_for_session
from server.services.guest_chat import guest_transfer_pending
from server.services.password_sync import complete_password_sync, prepare_password_sync
from server.services.schedule_dates import parse_iso_date, period_for_date
from server.services.portal_access import (
    PortalVerifier, VerificationStatus, academic_session_required, get_academic_summary,
    get_portal_verifier, get_schedule_for_student,
    portal_session_required, save_portal_session, update_portal_profile, verify_portal_credentials,
)

router = APIRouter(prefix="/api/portal", tags=["Portal"])


class PortalCredentials(BaseModel):
    password: SecretStr = SecretStr("")


def verification_error(status_code, code, message):
    return HTTPException(status_code, {"success": False, "code": code, "message": message})


@router.post("/authenticate")
def verify_portal(
    request: Request,
    response: Response,
    body: PortalCredentials | None = None,
    student: dict = Depends(authenticate),
    verifier: PortalVerifier | None = Depends(get_portal_verifier),
):
    if portal_maintenance.active():
        raise portal_maintenance.unavailable()
    unavailable = verification_error(503, "portal_unavailable", "Xác thực Portal hiện chưa khả dụng.")
    if verifier is None:
        raise unavailable
    password = body.password.get_secret_value() if body else ""
    if not password or len(password) > 1024:
        raise verification_error(400, "portal_password_required", "Vui lòng nhập mật khẩu Portal.")
    result = verify_portal_credentials(verifier, student["mssv"], password)
    if result.status == VerificationStatus.INVALID_CREDENTIALS:
        raise verification_error(401, "portal_invalid_credentials", "Portal không chấp nhận MSSV hoặc mật khẩu.")
    if result.status == VerificationStatus.IDENTITY_MISMATCH:
        raise verification_error(409, "portal_identity_mismatch", "Tài khoản Portal chưa khớp với tài khoản app.")
    if result.status == VerificationStatus.ACCESS_DENIED:
        raise verification_error(
            503, "portal_access_denied",
            "Portal từ chối yêu cầu xác thực từ adapter. Cần kết nối Portal được cấp quyền.",
        )
    account = result.account
    if account is None:
        raise unavailable

    student_id = student["id"]
    with db.transaction() as connection:
        # Lock the account row first so a concurrent account deletion cannot detach the verification.
        current = db.one(
            "SELECT id, mssv, password, app_password_hash FROM students WHERE id = %s FOR UPDATE",
            (student_id,), connection=connection,
        )
        if current is None or current["mssv"] != account.mssv:
            raise verification_error(409, "portal_identity_mismatch", "Tài khoản Portal chưa khớp với tài khoản app.")
        matched = same_app_password(current, password, connection=connection)
        save_portal_session(student_id, account, fallback_enabled=matched, connection=connection)
        fetched = update_portal_profile(student_id, account, connection=connection)
        token_hash = confirm_portal_for_session(request, response, student_id, connection=connection)
        prepare_password_sync(student_id, token_hash, None if matched else hash_app_password(password), connection=connection)
        updated = db.one(
            "SELECT mssv, display_name, faculty FROM students WHERE id = %s", (student_id,), connection=connection,
        )
    return {
        "success": True,
        "message": "Xác thực Portal thành công!" if fetched else "Xác thực thành công nhưng chưa lấy đủ hồ sơ, đã giữ dữ liệu hiện có.",
        "verified": True, "mssv": updated["mssv"],
        "ho_ten": updated["display_name"], "nganh": updated["faculty"],
        "student": {**updated, "portal_verified": 1},
        "profileFetched": fetched,
        "passwordSyncRequired": not matched,
        "passwordSyncPending": not matched,
        "guestConversationPending": guest_transfer_pending({"token_hash": token_hash, "portal_confirmed": True}),
    }


class PasswordSyncDecision(BaseModel):
    confirm: bool


@router.post("/password-sync", status_code=204)
def sync_app_password(body: PasswordSyncDecision, request: Request, response: Response,
                      student: dict = Depends(authenticate)):
    complete_password_sync(request, response, student["id"], body.confirm)


class ScheduleBody(BaseModel):
    date: str = ""
    scope: Literal["day", "week"] = "day"
    refresh: bool = False


@router.get("/academic-summary")
def academic_summary(response: Response, refresh: bool = False, student: dict = Depends(authenticate)):
    fallback = student["login_method"] == "fallback"
    if not student["portal_confirmed"] and not fallback:
        raise academic_session_required()
    summary = get_academic_summary(student["id"], student["mssv"], fallback=fallback, refresh=refresh)
    response.headers["Cache-Control"] = "no-store"
    return {"success": True, **summary}


@router.post("/schedule")
def schedule(body: ScheduleBody, response: Response, student: dict = Depends(authenticate)):
    if not body.date:
        raise HTTPException(400, {"message": "Thiếu ngày cần xem"})
    try:
        period = period_for_date(parse_iso_date(body.date), body.scope)
    except (ValueError, OverflowError):
        raise verification_error(400, "invalid_schedule_date", "Ngày không hợp lệ. Dùng định dạng YYYY-MM-DD.") from None
    fallback = student["login_method"] == "fallback"
    if not student["portal_confirmed"] and not fallback:
        raise portal_session_required()
    payload = get_schedule_for_student(student["id"], date=period.start.isoformat(), scope=period.scope,
                                       fallback=fallback, refresh=body.refresh)
    response.headers["Cache-Control"] = "no-store"
    return {"success": True, "date": payload.get("date") or body.date, **period.api_fields(),
            "cacheState": payload["cacheState"], "fetchedAt": payload["fetchedAt"], "schedule": payload["schedule"]}
