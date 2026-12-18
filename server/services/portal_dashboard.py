"""Read the documented UTH Android dashboard with an existing Android session."""

import math

import httpx
from fastapi import HTTPException

ANDROID_API = "https://portal-publicapp.ut.edu.vn/api/v1/user/"


def _invalid_data():
    return HTTPException(502, {"success": False, "code": "academic_summary_invalid",
                               "message": "Portal trả tổng quan học tập thiếu hoặc sai định dạng."})


def _get_body(client, endpoint):
    denied = HTTPException(403, {
        "success": False, "code": "portal_read_denied",
        "stage": "profile" if endpoint == "getSummaryProfile" else "dashboard",
        "message": "Portal từ chối truy cập dữ liệu học tập.",
    })
    try:
        response = client.get(ANDROID_API + endpoint)
    except httpx.RequestError:
        raise HTTPException(503, "Không thể kết nối Portal UTH.") from None
    if response.status_code == 401:
        raise HTTPException(401, "Phiên Portal đã hết hạn.")
    if response.status_code == 403:
        raise denied
    if response.status_code != 200:
        raise HTTPException(503, "Portal UTH chưa cung cấp được tổng quan học tập.")
    try:
        payload = response.json()
    except ValueError:
        raise _invalid_data() from None
    if not isinstance(payload, dict):
        raise _invalid_data()
    status, success, body = payload.get("status"), payload.get("success"), payload.get("body")
    if str(status) == "403":
        raise denied
    if str(status) == "401":
        raise HTTPException(401, "Phiên Portal đã hết hạn.")
    if (status not in (200, None) or (success is not None and success is not True)
            or (status is None and success is not True) or not isinstance(body, dict)):
        raise _invalid_data()
    return body


def _number(value):
    if value is None:
        return None
    if type(value) not in (int, float) or not 0 <= value <= 1_000_000 or not math.isfinite(value):
        raise _invalid_data()
    return value


def _verified_profile(client, mssv):
    profile = _get_body(client, "getSummaryProfile")
    portal_mssv = profile.get("maSinhVien")
    if not isinstance(portal_mssv, str) or portal_mssv.strip() != mssv:
        raise HTTPException(409, {"success": False, "code": "portal_identity_mismatch",
                                  "message": "Tài khoản Portal chưa khớp với tài khoản app."})
    return profile


def get_profile(token, mssv):
    headers = {"Authorization": f"Bearer {token}", "Accept": "application/json"}
    with httpx.Client(headers=headers, timeout=8.0, trust_env=False, follow_redirects=False) as client:
        profile = _verified_profile(client, mssv)
    result = {}
    for field, key in (("hoTen", "display_name"), ("nganh", "faculty")):
        value = profile.get(field)
        if isinstance(value, str) and value.strip():
            result[key] = value.strip()[:100]
    if not result:
        raise _invalid_data()
    return result


def get_summary(token: str, mssv: str):
    headers = {"Authorization": f"Bearer {token}", "Accept": "application/json"}
    with httpx.Client(headers=headers, timeout=8.0, trust_env=False, follow_redirects=False) as client:
        _verified_profile(client, mssv)
        dashboard = _get_body(client, "getDashboardConfig")

    gpa = _number(dashboard.get("gpa"))
    progress = dashboard.get("studyProgress")
    if progress is not None and not isinstance(progress, dict):
        raise _invalid_data()
    current = _number(progress.get("current")) if progress is not None else None
    total = _number(progress.get("total")) if progress is not None else None
    if gpa is None and current is None and total is None:
        raise _invalid_data()
    return {"gpa": gpa, "studyProgress": {"current": current, "total": total}}
