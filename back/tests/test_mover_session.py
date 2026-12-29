import unittest
from datetime import datetime, timezone
from app.api.market_routes import _mover_session_rows


class MoverSessionTests(unittest.TestCase):
    def test_stale_undated_and_preclose_quotes_are_excluded(self):
        now = datetime(2026, 11, 24, 9, 16, tzinfo=timezone.utc)
        rows = [{"as_of": stamp} for stamp in (
            "2026-11-23T15:00:00+08:00", None, "2026-11-24",
            "2026-11-24T14:59:00+08:00", "2026-11-24T15:00:00+08:00",
            "2026-11-24T17:10:00+08:00")]
        day, selected = _mover_session_rows(rows, "CN", now)
        self.assertEqual(day.isoformat(), "2026-11-24")
        self.assertEqual(selected, [rows[4]])

    def test_before_close_plus_delay_uses_previous_session(self):
        now = datetime(2026, 11, 24, 7, 10, tzinfo=timezone.utc)
        rows = [{"as_of": "2026-11-23T15:00:00+08:00"},
                {"as_of": "2026-11-24T15:00:00+08:00"}]
        day, selected = _mover_session_rows(rows, "CN", now)
        self.assertEqual(day.isoformat(), "2026-11-23")
        self.assertEqual(selected, rows[:1])
