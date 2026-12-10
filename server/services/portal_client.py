"""Read schedules using an already authorized Portal session."""

import xml.etree.ElementTree as ET
from datetime import datetime

import httpx
from fastapi import HTTPException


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


def _schedule_entries(value):
    if value is None or value == "":
        return []
    if isinstance(value, list):
        return value
    if isinstance(value, dict):
        schedule_fields = {"ngaybatdauhoc", "tenmonhoc", "tugio", "dengio", "tenphong"}
        if schedule_fields.intersection(str(key).casefold() for key in value):
            return [value]
        for key, child in value.items():
            if str(key).casefold() in {"item", "items", "lichhoc", "lichhocs", "schedule", "data"}:
                return _schedule_entries(child)
    raise ValueError("Unexpected Portal schedule format")


def get_schedule(token: str, date: str, scope: str = "day"):
    scope_value = (scope or "day").strip().lower()
    if scope_value not in ("day", "week"):
        scope_value = "day"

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
    if response.status_code != 200:
        raise HTTPException(
            status_code=503,
            detail=f"Portal không thể cung cấp lịch học lúc này (HTTP {response.status_code}).",
        )

    try:
        payload = parse_portal_response(response)
    except (ET.ParseError, ValueError, TypeError):
        raise HTTPException(status_code=502, detail="Portal trả dữ liệu lịch học không đọc được.")

    portal_success = _find_portal_field(payload, "success")
    if portal_success is not None and str(portal_success).casefold() in {"false", "0", "no"}:
        raise HTTPException(status_code=502, detail="Portal báo không lấy được dữ liệu lịch học.")

    raw_data = _find_portal_field(payload, "body")
    if raw_data is None:
        raise HTTPException(status_code=502, detail="Portal trả dữ liệu nhưng thiếu phần lịch học.")
    try:
        raw_data = _schedule_entries(raw_data)
        target_date_str = datetime.strptime(date, "%Y-%m-%d").strftime("%d/%m/%Y")
    except ValueError:
        raise HTTPException(status_code=502, detail="Portal trả dữ liệu lịch học sai định dạng.") from None

    clean_schedule = []
    for c in raw_data:
        if not isinstance(c, dict):
            raise HTTPException(status_code=502, detail="Portal trả một mục lịch học sai định dạng.")
        class_date = c.get("ngayBatDauHoc")
        if scope_value == "week" or class_date == target_date_str:
            clean_schedule.append({
                "ngay_hoc": class_date or target_date_str,
                "ten_mon": c.get("tenMonHoc"),
                "thoi_gian": f"{c.get('tuGio')} - {c.get('denGio')}",
                "phong_hoc": c.get("tenPhong"),
                "trang_thai": "Tạm ngưng" if c.get("isTamNgung") else "Bình thường"
            })

    def to_sort_key(item):
        date_value = item.get("ngay_hoc") or target_date_str
        time_value = item.get("thoi_gian") or ""
        start_time = time_value.split("-")[0].strip()
        try:
            parsed_date = datetime.strptime(date_value, "%d/%m/%Y")
        except Exception:
            parsed_date = datetime.strptime(target_date_str, "%d/%m/%Y")
        return (parsed_date, start_time)

    clean_schedule.sort(key=to_sort_key)

    return {"date": target_date_str, "scope": scope_value, "schedule": clean_schedule}
