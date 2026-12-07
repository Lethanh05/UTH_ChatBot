import unittest
from unittest.mock import MagicMock, Mock, patch

from server.services import portal_client


class PortalScheduleStatusTests(unittest.TestCase):
    def get_schedule_from_response(self, response):
        session = MagicMock()
        session.__enter__.return_value = session
        session.get.return_value = response

        with patch.object(portal_client, "get_portal_token", return_value=("test-token", "test")):
            with patch.object(portal_client.requests, "Session", return_value=session):
                return portal_client.get_schedule(
                    portal_client.LoginRequest(username="student", password="password"),
                    date="2027-01-03",
                )

    def test_json_status_values_and_missing_status(self):
        cases = (
            (True, "Tạm ngưng"),
            (False, "Bình thường"),
            (" true ", "Tạm ngưng"),
            (" FALSE ", "Bình thường"),
            (None, "Chưa rõ trạng thái"),
            ("unknown", "Chưa rõ trạng thái"),
            (0, "Chưa rõ trạng thái"),
        )
        entries = [
            {
                "ngayBatDauHoc": "03/01/2027",
                "tenMonHoc": f"Subject {index}",
                "tuGio": "07:00",
                "denGio": "09:00",
                "tenPhong": "A101",
                **({"isTamNgung": value} if value is not None else {}),
            }
            for index, (value, _) in enumerate(cases)
        ]
        entries[4]["isTamNgung"] = None

        response = Mock(status_code=200, text="")
        response.json.return_value = {"body": entries}
        result = self.get_schedule_from_response(response)

        self.assertEqual(len(result["schedule"]), len(cases))
        self.assertEqual(
            [entry["trang_thai"] for entry in result["schedule"]],
            [expected for _, expected in cases],
        )
        self.assertEqual(result["scope"], "day")

    def test_xml_string_statuses_and_missing_status(self):
        xml = """\
        <response>
          <body>
            <item>
              <ngayBatDauHoc>03/01/2027</ngayBatDauHoc>
              <tenMonHoc>Paused</tenMonHoc>
              <tuGio>07:00</tuGio>
              <denGio>09:00</denGio>
              <tenPhong>A101</tenPhong>
              <isTamNgung> TRUE </isTamNgung>
            </item>
            <item>
              <ngayBatDauHoc>03/01/2027</ngayBatDauHoc>
              <tenMonHoc>Normal</tenMonHoc>
              <tuGio>09:00</tuGio>
              <denGio>11:00</denGio>
              <tenPhong>A102</tenPhong>
              <isTamNgung>false</isTamNgung>
            </item>
            <item>
              <ngayBatDauHoc>03/01/2027</ngayBatDauHoc>
              <tenMonHoc>Unknown</tenMonHoc>
              <tuGio>11:00</tuGio>
              <denGio>13:00</denGio>
              <tenPhong>A103</tenPhong>
            </item>
          </body>
        </response>
        """
        response = Mock(status_code=200, text=xml)
        response.json.side_effect = ValueError("Not JSON")

        result = self.get_schedule_from_response(response)

        self.assertEqual(
            [entry["trang_thai"] for entry in result["schedule"]],
            ["Tạm ngưng", "Bình thường", "Chưa rõ trạng thái"],
        )
        self.assertEqual(len(result["schedule"]), 3)


if __name__ == "__main__":
    unittest.main()
