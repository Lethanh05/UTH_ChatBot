import unittest
from datetime import date

from server.services.schedule_dates import resolve_schedule_period


class ResolveSchedulePeriodTests(unittest.TestCase):
    def test_day_terms(self):
        cases = (
            ("today", date(2026, 12, 31), date(2026, 12, 31)),
            ("tomorrow", date(2026, 12, 31), date(2027, 1, 1)),
            ("yesterday", date(2027, 1, 1), date(2026, 12, 31)),
        )

        for term, today, expected in cases:
            with self.subTest(term=term):
                self.assertEqual(resolve_schedule_period(term, today=today), ("day", expected, expected))

    def test_week_terms_cross_year_boundary(self):
        today = date(2027, 1, 3)
        cases = (
            ("", date(2026, 12, 28), date(2027, 1, 3)),
            ("this_week", date(2026, 12, 28), date(2027, 1, 3)),
            ("next_week", date(2027, 1, 4), date(2027, 1, 10)),
            ("last_week", date(2026, 12, 21), date(2026, 12, 27)),
        )

        for term, start, end in cases:
            with self.subTest(term=term):
                self.assertEqual(resolve_schedule_period(term, today=today), ("week", start, end))

    def test_date_formats_resolve_to_the_same_day(self):
        expected = ("day", date(2027, 1, 3), date(2027, 1, 3))

        self.assertEqual(resolve_schedule_period("2027-01-03", today=date(2027, 1, 1)), expected)
        self.assertEqual(resolve_schedule_period("03/01/2027", today=date(2027, 1, 1)), expected)

    def test_invalid_calendar_date_raises_value_error(self):
        with self.assertRaises(ValueError):
            resolve_schedule_period("31/02/2027", today=date(2027, 1, 1))

    def test_unsupported_term_or_date_format_raises_value_error(self):
        for term in ("next month", "2027-1-03", "3/01/2027"):
            with self.subTest(term=term):
                with self.assertRaises(ValueError):
                    resolve_schedule_period(term, today=date(2027, 1, 1))


if __name__ == "__main__":
    unittest.main()
