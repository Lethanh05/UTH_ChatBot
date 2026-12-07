import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from server import app as app_module
from server.app import create_app


class ReadinessEndpointTests(unittest.TestCase):
    def request(self, *, result=None, error=None, include_health=False):
        app = create_app()
        db_one = patch.object(app_module.db, "one", return_value=result)
        if error is not None:
            db_one = patch.object(app_module.db, "one", side_effect=error)

        with patch.object(app_module.db, "initialize"), patch.object(app_module.db, "close"), db_one as query:
            with TestClient(app) as client:
                ready_response = client.get("/api/ready")
                health_response = client.get("/api/health") if include_health else None
        return ready_response, health_response, query

    def test_ready_when_database_probe_succeeds(self):
        response, _, query = self.request(result={"ok": 1})

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"status": "READY", "database": "ok"})
        query.assert_called_once_with("SELECT 1 AS ok")

    def test_not_ready_when_probe_returns_no_result(self):
        response, _, _ = self.request(result=None)

        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.json(), {"status": "NOT_READY", "database": "unavailable"})

    def test_not_ready_when_probe_value_is_not_integer_one(self):
        for result in ({"ok": 0}, {"ok": True}, {"other": 1}):
            with self.subTest(result=result):
                response, _, _ = self.request(result=result)

                self.assertEqual(response.status_code, 503)
                self.assertEqual(response.json(), {"status": "NOT_READY", "database": "unavailable"})

    def test_not_ready_when_database_query_raises_and_health_stays_available(self):
        response, health_response, query = self.request(
            error=RuntimeError("private database connection detail"),
            include_health=True,
        )

        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.json(), {"status": "NOT_READY", "database": "unavailable"})
        self.assertNotIn("private database connection detail", response.text)
        self.assertEqual(health_response.status_code, 200)
        self.assertEqual(health_response.json()["status"], "OK")
        query.assert_called_once_with("SELECT 1 AS ok")


if __name__ == "__main__":
    unittest.main()
