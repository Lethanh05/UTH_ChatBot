"""Daily Portal outage in Vietnam local time."""

from datetime import datetime

from fastapi import HTTPException

from server.services.schedule_dates import VIETNAM_TIME


def local_now():
    return datetime.now(VIETNAM_TIME)


def active():
    return 1 <= local_now().hour < 4


def unavailable():
    return HTTPException(503, {
        "success": False, "code": "portal_maintenance", "guestAvailable": True,
        "message": "Portal UTH bảo trì từ 01:00 đến 04:00 (giờ Việt Nam). Vui lòng thử lại từ 04:00.",
    })


def notice(language):
    if language == "en":
        return "UTH Portal is under maintenance from 01:00 to 04:00 Vietnam time. Try again from 04:00."
    return "Portal UTH đang bảo trì từ 01:00 đến 04:00 (giờ Việt Nam). Bạn có thể thử lại từ 04:00."
