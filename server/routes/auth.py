from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, SecretStr
from pymysql import err

from server.database import db
from server.services import portal_maintenance
from server.security import authenticate, hash_app_password, is_retired_admin, same_app_password
from server.services.app_sessions import (
    FALLBACK_WINDOW, end_session, guest_context, issue_session, read_session, renew_remembered_session, require_guest, utc_now,
)
from server.services.chat_privacy import check_chat_input
from server.services.chatbot import generate_guest_answer
from server.services.guest_chat import (
    clear_guest_messages, complete_guest_transfer, guest_messages, guest_transfer_pending, save_guest_turn,
)
from server.services.password_sync import password_sync_status, prepare_password_sync
from server.services.study import StudyMode
from server.services.portal_access import (
    PortalVerifier, VerificationStatus, active_portal_session, get_portal_verifier,
    save_portal_session, update_portal_profile, verify_portal_credentials,
)

router = APIRouter(prefix="/api/auth", tags=["Authentication"])


class LoginBody(BaseModel):
    mssv: str = ""
    password: SecretStr = SecretStr("")
    remember: bool = False
    legacyPassword: SecretStr | None = None


def find_student(mssv, connection):
    return db.one(
        """SELECT s.id, s.mssv, s.display_name, s.faculty, s.password, s.app_password_hash,
                  p.verified_at, p.fallback_enabled
           FROM students s LEFT JOIN student_portal_access p ON p.student_id = s.id
           WHERE s.mssv = %s FOR UPDATE""",
        (mssv,), connection=connection,
    )


def login_error(status, code, message, *, guest=False):
    return HTTPException(status, {"success": False, "code": code, "message": message, "guestAvailable": guest})


def portal_unavailable():
    return login_error(503, "portal_unavailable", "Portal hiện chưa khả dụng. Bạn có thể dùng phiên khách.", guest=True)


def portal_access_denied():
    return login_error(
        503,
        "portal_access_denied",
        "Portal từ chối yêu cầu xác thực từ adapter. Cần kết nối Portal được cấp quyền.",
        guest=True,
    )


def wrong_password():
    return login_error(401, "invalid_credentials", "MSSV hoặc mật khẩu chưa chính xác.")


def session_payload(student, method, portal_verified):
    profile = {key: student[key] for key in ("id", "mssv", "display_name", "faculty")} if student else None
    if profile is not None:
        profile["portal_verified"] = int(portal_verified)
    return {"success": True, "loginMethod": method, "student": profile}


def login_through_portal(request, response, account, password, remember, legacy_password):
    """An older account needs proof of both identities before its history is linked."""
    with db.transaction() as connection:
        student = find_student(account.mssv, connection)
        if student is None:
            db.execute(
                "INSERT INTO students (mssv, display_name, app_password_hash) VALUES (%s, %s, %s)",
                (account.mssv, f"Sinh viên {account.mssv}", hash_app_password(password)), connection=connection,
            )
            student = find_student(account.mssv, connection)
            matched = True
        else:
            if student["mssv"] != account.mssv or is_retired_admin(student["mssv"]):
                raise login_error(409, "portal_identity_mismatch", "Danh tính Portal chưa khớp với tài khoản app.")
            matched = same_app_password(student, password, connection=connection)
            if student["verified_at"] is None and not matched:
                if not legacy_password:
                    raise login_error(409, "legacy_link_required", "Cần xác minh quyền sở hữu tài khoản app cũ.")
                if not same_app_password(student, legacy_password, connection=connection):
                    raise login_error(401, "legacy_invalid_credentials", "Mật khẩu tài khoản app cũ chưa chính xác.")
        save_portal_session(student["id"], account, fallback_enabled=matched, connection=connection)
        if update_portal_profile(student["id"], account, connection=connection):
            student = find_student(account.mssv, connection)
        token_hash = issue_session(request, response, student["id"], "portal", remember=remember, connection=connection)
        prepare_password_sync(student["id"], token_hash, None if matched else hash_app_password(password), connection=connection)
    return session_payload(student, "portal", True)


def login_during_portal_outage(request, response, mssv, password, remember, *, access_denied=False, maintenance=False):
    unavailable = portal_access_denied() if access_denied else portal_unavailable()
    if maintenance:
        unavailable = portal_maintenance.unavailable()
    with db.transaction() as connection:
        student = find_student(mssv, connection)
        if not student or not student["fallback_enabled"] or student["verified_at"] is None:
            raise unavailable
        deadline = student["verified_at"] + FALLBACK_WINDOW
        if utc_now() >= deadline or is_retired_admin(student["mssv"]):
            raise unavailable
        if not same_app_password(student, password, connection=connection):
            raise login_error(401, "fallback_invalid_credentials", "Mật khẩu app chưa chính xác.", guest=True)
        issue_session(request, response, student["id"], "fallback", remember=remember, deadline=deadline, connection=connection)
    return session_payload(student, "fallback", False)


@router.post("/login")
def login(body: LoginBody, request: Request, response: Response,
          verifier: PortalVerifier | None = Depends(get_portal_verifier)):
    mssv = body.mssv.strip()
    password = body.password.get_secret_value()
    legacy_password = body.legacyPassword.get_secret_value() if body.legacyPassword else ""
    if not mssv or not password or len(mssv) > 20 or len(password) > 1024 or len(legacy_password) > 1024:
        raise login_error(400, "invalid_login_input", "Vui lòng nhập MSSV và mật khẩu hợp lệ.")
    if is_retired_admin(mssv):
        raise wrong_password()

    if portal_maintenance.active():
        return login_during_portal_outage(request, response, mssv, password, body.remember, maintenance=True)
    verification = verify_portal_credentials(verifier, mssv, password)
    if verification.status == VerificationStatus.INVALID_CREDENTIALS:
        raise wrong_password()
    if verification.status == VerificationStatus.IDENTITY_MISMATCH:
        raise login_error(409, "portal_identity_mismatch", "Danh tính Portal chưa khớp với tài khoản app.")
    if verification.account is None:
        return login_during_portal_outage(
            request, response, mssv, password, body.remember,
            access_denied=verification.status == VerificationStatus.ACCESS_DENIED,
        )

    try:
        return login_through_portal(request, response, verification.account, password, body.remember, legacy_password)
    except (err.IntegrityError, err.OperationalError) as error:
        if error.args[0] not in (1062, 1213):
            raise
        return login_through_portal(request, response, verification.account, password, body.remember, legacy_password)


@router.get("/session")
def current_session(request: Request, response: Response):
    response.headers["Cache-Control"] = "no-store"
    session = read_session(request)
    if session["login_method"] == "guest":
        return {**session_payload(None, "guest", False), "guestContext": guest_context(session["token_hash"])}
    if not session["mssv"] or is_retired_admin(session["mssv"]):
        raise login_error(401, "session_expired", "Phiên đã hết hạn. Vui lòng đăng nhập lại.")
    verified = session["portal_confirmed"] and active_portal_session(session["id"]) is not None
    return {**session_payload(session, session["login_method"], verified), **password_sync_status(session),
            "guestConversationPending": guest_transfer_pending(session)}


@router.post("/activity", status_code=204)
def record_activity(request: Request):
    read_session(request, activity=True)


@router.post("/logout", status_code=204)
def logout(request: Request, response: Response):
    end_session(request, response)


@router.post("/refresh", status_code=204)
def refresh(request: Request, response: Response):
    renew_remembered_session(request, response)


@router.post("/guest", status_code=201)
def start_guest_session(request: Request, response: Response):
    with db.transaction() as connection:
        issue_session(request, response, None, "guest", connection=connection)
    return session_payload(None, "guest", False)


class GuestMessage(BaseModel):
    text: str = ""
    language: Literal["vi", "en"] = "vi"
    study_mode: StudyMode = "auto"


@router.post("/guest/messages")
def send_guest_message(body: GuestMessage, request: Request):
    require_guest(read_session(request, activity=True))
    text = body.text.strip()
    if not text or len(text) > 4000:
        raise login_error(400, "invalid_guest_message", "Tin nhắn phải có nội dung và tối đa 4.000 ký tự.")
    check_chat_input(text, body.language)
    # A transferred answer must also fit the account message's UTF-8 TEXT column.
    answer = generate_guest_answer(text, body.language, study_mode=body.study_mode)[:16000]
    message_id = save_guest_turn(request, text, answer)
    return {"success": True, "id": message_id, "text": answer}


@router.get("/guest/messages")
def get_guest_messages(request: Request, response: Response):
    response.headers["Cache-Control"] = "no-store"
    return {"success": True, "messages": guest_messages(request)}


@router.delete("/guest/messages", status_code=204)
def delete_guest_messages(request: Request):
    clear_guest_messages(request)


class GuestTransfer(BaseModel):
    save: bool
    language: Literal["vi", "en"] = "vi"


@router.post("/guest/transfer")
def transfer_guest_messages(body: GuestTransfer, request: Request, student: dict = Depends(authenticate)):
    return {"success": True, "conversationId": complete_guest_transfer(request, student["id"], body.save, body.language)}
