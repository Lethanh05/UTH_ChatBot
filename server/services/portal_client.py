"""Read schedules using an already authorized Portal session."""

import xml.etree.ElementTree as ET
from datetime import datetime, time, timedelta

import httpx
from fastapi import HTTPException

from server.services.schedule_dates import parse_iso_date, period_for_date


def _xml_element_value(element):
    children = list(element)
    if not children:
        return (element.text or "").strip()

    value = {}
    for child in children:
        key = child.tag.rsplit("}", 1)[-1]
        child_value = _xml_element_value(child)
        if key in value:
            if not isinstance(value[key], list):
                value[key] = [value[key]]
            value[key].append(child_value)
        else:
            value[key] = child_value
    return value


def _find_portal_field(value, field_name):
    """Find a field in JSON or XML Portal payloads, ignoring XML tag casing."""
    if isinstance(value, dict):
        for key, child in value.items():
            if str(key).casefold() == field_name.casefold():
                return child
        for child in value.values():
            found = _find_portal_field(child, field_name)
            if found is not None:
                return found
    elif isinstance(value, list):
        for child in value:
            found = _find_portal_field(child, field_name)
            if found is not None:
                return found
    return None


def parse_portal_response(response):
    """Parse the Portal's JSON or XML schedule responses."""
    try:
        payload = response.json()
        if isinstance(payload, (dict, list)):
            return payload
    except (ValueError, TypeError, AttributeError):
        pass

    root = ET.fromstring(response.text or "")
    return _xml_element_value(root)


def _is_schedule_entry(value):
    fields = {"ngaybatdauhoc", "tenmonhoc", "tugio", "dengio", "tenphong"}
    return isinstance(value, dict) and any(str(key).casefold() in fields for key in value)


def _schedule_entries(value):
    if value is None or value == "":
        return []
    if isinstance(value, list):
        return value
    if isinstance(value, dict):
        if _is_schedule_entry(value):
            return [value]
        for key, child in value.items():
            if str(key).casefold() in {"item", "items", "lichhoc", "lichhocs", "schedule", "data"}:
                return _schedule_entries(child)
    raise ValueError("Unexpected Portal schedule format")


def _schedule_status(value):
    if value is True:
        return "Tạm ngưng"
    if value is False:
        return "Bình thường"
    if isinstance(value, str):
        normalized = value.strip().casefold()
        if normalized == "true":
            return "Tạm ngưng"
        if normalized == "false":
            return "Bình thường"
    return "Chưa rõ trạng thái"


def _source_date(value):
    if not isinstance(value, str):
        return None
    value = value.strip()
    try:
        return parse_iso_date(value)
    except ValueError:
        try:
            return datetime.strptime(value.replace("-", "/").replace(".", "/"), "%d/%m/%Y").date()
        except ValueError:
            return None


def _time_key(value):
    try:
        hours, minutes, *_ = value.split(":")
        return time(int(hours), int(minutes))
    except (AttributeError, ValueError):
        return time.max


def _text(value):
    return (value.strip() or None) if isinstance(value, str) else None


def get_schedule(token: str, date: str, scope: str = "day"):
    scope_value = (scope or "day").strip().lower()
    if scope_value not in ("day", "week"):
        scope_value = "day"
    try:
        target = parse_iso_date(date)
        period = period_for_date(target, scope_value)
    except (ValueError, OverflowError):
        raise HTTPException(400, "Ngày không hợp lệ. Dùng định dạng YYYY-MM-DD.") from None

    url = "https://portal.ut.edu.vn/api/v1/lichhoc/lichTuan"
    headers = {
        "authorization": f"Bearer {token}",
        "Referer": "https://portal.ut.edu.vn/calendar",
        "accept": "application/json, text/plain, */*"
    }

    try:
        response = httpx.get(url, params={"date": date}, headers=headers, timeout=15.0, trust_env=False)
    except httpx.RequestError:
        raise HTTPException(503, "Không thể kết nối Portal.") from None

    if response.status_code == 401:
        raise HTTPException(401, "Phiên Portal đã hết hạn.")
    if response.status_code == 403:
        raise HTTPException(403, "Portal từ chối truy cập lịch học.")
    if response.status_code != 200:
        raise HTTPException(
            status_code=503,
            detail=f"Portal không thể cung cấp lịch học lúc này (HTTP {response.status_code}).",
        )

    try:
        payload = parse_portal_response(response)
    except (ET.ParseError, ValueError, TypeError):
        raise HTTPException(status_code=502, detail="Portal trả dữ liệu lịch học không đọc được.")

    if isinstance(payload, dict) and str(payload.get("status")) in ("401", "403"):
        raise HTTPException(int(payload["status"]), "Portal từ chối truy cập lịch học.")
    portal_success = _find_portal_field(payload, "success")
    if portal_success is not None and str(portal_success).casefold() in {"false", "0", "no"}:
        raise HTTPException(status_code=502, detail="Portal báo không lấy được dữ liệu lịch học.")

    raw_data = _find_portal_field(payload, "body")
    if raw_data is None:
        raise HTTPException(status_code=502, detail="Portal trả dữ liệu nhưng thiếu phần lịch học.")
    try:
        raw_data = _schedule_entries(raw_data)
    except ValueError:
        raise HTTPException(status_code=502, detail="Portal trả dữ liệu lịch học sai định dạng.") from None

    clean_schedule = []
    week_start = target - timedelta(days=target.weekday())
    has_week_rows = False
    for c in raw_data:
        if not _is_schedule_entry(c):
            raise HTTPException(status_code=502, detail="Portal trả một mục lịch học sai định dạng.")
        row = {key.casefold(): value for key, value in c.items()}
        class_date = _source_date(row.get("ngaybatdauhoc"))
        if class_date is None and scope_value == "day":
            raise HTTPException(502, "Portal chưa cung cấp đủ ngày của các buổi học để lọc lịch theo ngày.")
        if class_date is not None:
            has_week_rows |= 0 <= (class_date - week_start).days < 7
            if not period.start <= class_date <= period.end:
                continue
        start_time, end_time = _text(row.get("tugio")), _text(row.get("dengio"))
        clean_schedule.append((class_date or datetime.max.date(), _time_key(start_time), {
            "ngay_hoc": class_date.strftime("%d/%m/%Y") if class_date else None,
            "ten_mon": _text(row.get("tenmonhoc")),
            "thoi_gian": " - ".join(filter(None, (start_time, end_time))) or None,
            "phong_hoc": _text(row.get("tenphong")),
            "trang_thai": _schedule_status(row.get("istamngung")),
        }))

    if raw_data and not clean_schedule and not has_week_rows:
        raise HTTPException(502, "Portal trả các buổi học ngoài tuần cần tra cứu.")
    clean_schedule.sort(key=lambda item: item[:2])
    return {"date": target.strftime("%d/%m/%Y"), "scope": scope_value,
            "schedule": [row for _, _, row in clean_schedule]}
