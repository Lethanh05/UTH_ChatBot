"""Authenticated application endpoints calling the existing Portal logic directly."""

from datetime import date

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from server.database import db
from server.security import authenticate_portal, decrypt
from server.services import portal_client

router = APIRouter(prefix="/api/portal", tags=["Portal"])


def clean_profile_text(value):
    if not isinstance(value, str):
        return None
    text = value.strip()
    return None if not text or text.lower() in ("chưa cập nhật", "chua cap nhat") else text


def portal_request(function, *args, **kwargs):
    try:
        return function(*args, **kwargs)
    except HTTPException as error:
        raise HTTPException(error.status_code, {"success": False, "message": error.detail}) from None


@router.post("/authenticate")
def verify_portal(student: dict = Depends(authenticate_portal)):
    current = db.one(
        "SELECT mssv, password, display_name, faculty, portal_verified FROM students WHERE id = %s", (student["id"],),
    )
    if current is None:
        raise HTTPException(404, {"message": "Không tìm thấy user"})
    login_mssv = current["mssv"] or student["mssv"]
    payload = portal_request(
        portal_client.auth_and_get_info,
        portal_client.LoginRequest(username=login_mssv, password=decrypt(current["password"])),
    )
    if payload.get("status") != "success":
        raise HTTPException(401, {"success": False, "message": "Sai mật khẩu Portal UTH hoặc có lỗi từ Portal"})
    profile = payload.get("student") or {}
    mssv = str(profile.get("mssv") or payload.get("mssv") or login_mssv).strip()
    name = clean_profile_text(profile.get("display_name") or payload.get("ho_ten"))
    faculty = clean_profile_text(profile.get("faculty") or payload.get("nganh"))
    display_name = name or current["display_name"] or f"Sinh viên {mssv}"
    final_faculty = faculty or current["faculty"] or None
    db.execute("UPDATE students SET mssv = %s, display_name = %s, faculty = %s, portal_verified = 1 WHERE id = %s",
               (mssv, display_name, final_faculty, student["id"]))
    updated = db.one("SELECT mssv, display_name, faculty, portal_verified FROM students WHERE id = %s", (student["id"],))
    fetched = bool(name or faculty or payload.get("profile_fetched"))
    return {
        "success": True,
        "message": "Xác thực Portal thành công!" if fetched else "Xác thực thành công nhưng chưa lấy đủ hồ sơ, đã giữ dữ liệu hiện có.",
        "verified": bool(updated["portal_verified"]), "mssv": updated["mssv"],
        "ho_ten": updated["display_name"], "nganh": updated["faculty"], "student": updated,
        "profileFetched": fetched, "sourceEndpoint": payload.get("source_endpoint") or None,
        "dashboardJson": payload.get("dashboard_json") or None,
    }


class ScheduleBody(BaseModel):
    date: str = ""


@router.post("/schedule")
def schedule(body: ScheduleBody, student: dict = Depends(authenticate_portal)):
    if not body.date:
        raise HTTPException(400, {"message": "Thiếu ngày cần xem"})
    try:
        valid_date = date.fromisoformat(body.date).isoformat() == body.date
    except ValueError:
        valid_date = False
    if not valid_date:
        raise HTTPException(400, {"message": "Ngày không hợp lệ. Dùng định dạng YYYY-MM-DD."})
    current = db.one("SELECT password, portal_verified FROM students WHERE id = %s", (student["id"],))
    if current is None:
        raise HTTPException(404, {"success": False, "message": "Không tìm thấy user"})
    if not int(current.get("portal_verified") or 0):
        raise HTTPException(403, {"success": False, "message": "Bạn chưa xác thực Portal. Vui lòng xác thực trước khi xem lịch học."})
    payload = portal_request(
        portal_client.get_schedule,
        portal_client.LoginRequest(username=student["mssv"], password=decrypt(current["password"])),
        date=body.date, scope="day",
    )
    rows = payload.get("schedule")
    return {"success": True, "date": payload.get("date") or body.date,
            "schedule": rows if isinstance(rows, list) else []}
