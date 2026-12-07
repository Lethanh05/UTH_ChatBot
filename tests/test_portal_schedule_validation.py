import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from server.app import create_app
from server.routes import portal as portal_routes
from server.security import authenticate_portal
from server.services import portal_client


class PortalScheduleValidationTests(unittest.TestCase):
    def setUp(self):
        self.app = create_app()
        self.app.dependency_overrides[authenticate_portal] = lambda: {
            "id": 1,
            "mssv": "student",
        }

    def post_schedule(self, payload):
        database_result = {"password": "encrypted-password", "portal_verified": 1}
        schedule_result = {
            "date": "29/02/2028",
            "scope": "day",
            "schedule": [{"ten_mon": "Test subject"}],
        }
        with (
            patch.object(portal_routes.db, "initialize"),
            patch.object(portal_routes.db, "close"),
            patch.object(portal_routes.db, "one", return_value=database_result) as db_one,
            patch.object(portal_routes, "decrypt", return_value="portal-password"),
            patch.object(portal_client, "get_schedule", return_value=schedule_result) as get_schedule,
        ):
            with TestClient(self.app) as client:
                response = client.post("/api/portal/schedule", json=payload)
        return response, db_one, get_schedule

    def test_missing_or_empty_date_keeps_existing_error(self):
        for payload in ({}, {"date": ""}):
            with self.subTest(payload=payload):
                response, db_one, get_schedule = self.post_schedule(payload)

                self.assertEqual(response.status_code, 400)
                self.assertEqual(response.json(), {"message": "Thiếu ngày cần xem"})
                db_one.assert_not_called()
                get_schedule.assert_not_called()

    def test_invalid_date_formats_are_rejected_before_portal_lookup(self):
        invalid_dates = (
            "2026-02-30",
            "29/02/2028",
            "2028-2-9",
            " 2028-02-29 ",
        )
        for value in invalid_dates:
            with self.subTest(date=value):
                response, db_one, get_schedule = self.post_schedule({"date": value})

                self.assertEqual(response.status_code, 400)
                self.assertEqual(
                    response.json(),
                    {"message": "Ngày không hợp lệ. Dùng định dạng YYYY-MM-DD."},
                )
                db_one.assert_not_called()
                get_schedule.assert_not_called()

    def test_valid_date_is_forwarded_unchanged_with_day_scope(self):
        response, _, get_schedule = self.post_schedule({"date": "2028-02-29"})

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.json(),
            {
                "success": True,
                "date": "29/02/2028",
                "schedule": [{"ten_mon": "Test subject"}],
            },
        )
        _, kwargs = get_schedule.call_args
        self.assertEqual(kwargs, {"date": "2028-02-29", "scope": "day"})


if __name__ == "__main__":
    unittest.main()
