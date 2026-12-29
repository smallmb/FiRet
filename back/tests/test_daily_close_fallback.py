from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from unittest import TestCase
from unittest.mock import patch

from app.entrypoints.api.market_routes import _database_payload
from app.modules.quotes.delayed_snapshot_repository import _daily_close_rows
from app.modules.quotes.trading_calendar import SHANGHAI, session_close_at
from app.modules.quotes.delayed_snapshot import source_window, validated_row


class _QueryResult:
    def __init__(self, rows):
        self._rows = rows

    def mappings(self):
        return self

    def all(self):
        return self._rows


class _Session:
    def __init__(self, rows):
        self._rows = rows

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False

    def execute(self, _statement):
        return _QueryResult(self._rows)


class _SessionFactory:
    def __init__(self, rows):
        self._rows = rows

    def __call__(self):
        return _Session(self._rows)


class DailyCloseFallbackTests(TestCase):
    def test_post_close_capture_preserves_source_time_and_rejects_preclose(self):
        """允许收盘补采，仍拒绝收盘前及未来的来源时间。"""
        now = datetime(2026, 12, 28, 15, 25, tzinfo=SHANGHAI)
        close = session_close_at("SSE:600519", "2026-12-28")
        row = dict(symbol="SSE:600519", price=10, previous_close=9, change=1,
                   change_percent=11, volume=10, turnover=100, as_of=close.isoformat())
        self.assertTrue(source_window("SSE:600519", now))
        self.assertFalse(source_window("SSE:600519", close + timedelta(minutes=14)))
        self.assertTrue(source_window("SSE:600519", close - timedelta(hours=1)))
        self.assertEqual(validated_row(row, now.date(), close, now, "test", "test", closing=True)["as_of"],
                         close.isoformat())
        for stamp in (close - timedelta(seconds=1), now + timedelta(seconds=1)):
            self.assertIsNone(validated_row(dict(row, as_of=stamp.isoformat()), now.date(), close,
                                            now, "test", "test", closing=True))

    def test_preserves_daily_bar_provenance_and_computes_change_from_previous_close(self):
        now = datetime(2026, 12, 3, 0, 0, tzinfo=timezone.utc)
        fetched_at = now - timedelta(hours=1)
        source = {
            "symbol": "SSE:600519",
            "open": Decimal("10.5"),
            "high": Decimal("12.5"),
            "low": Decimal("10.1"),
            "close": Decimal("12"),
            "previous_close": Decimal("10"),
            "volume": Decimal("1000"),
            "turnover": Decimal("12000"),
            "currency": "CNY",
            "volume_unit": "share",
            "provider": "Tencent",
            "source_api": "daily_history",
            "fetched_at": fetched_at,
        }
        factory = _SessionFactory([source])
        universe = [{"symbol": "SSE:600519", "name": "贵州茅台", "market": "SSE"}]

        with patch("app.modules.quotes.delayed_snapshot_repository.get_session_factory", return_value=factory):
            rows = _daily_close_rows(universe, "CN", date(2026, 12, 2), now, set())

        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["change"], 2)
        self.assertAlmostEqual(rows[0]["change_percent"], 20)
        self.assertEqual(rows[0]["as_of"], session_close_at("SSE:600519", "2026-12-02").isoformat())
        self.assertEqual(rows[0]["fetched_at"], fetched_at)
        self.assertEqual(rows[0]["source_api"], "daily_history")

    def test_does_not_query_when_the_close_cohort_already_has_every_symbol(self):
        factory = _SessionFactory([])
        universe = [{"symbol": "SSE:600519", "name": "贵州茅台", "market": "SSE"}]

        with patch("app.modules.quotes.delayed_snapshot_repository.get_session_factory", return_value=factory) as get_factory:
            rows = _daily_close_rows(universe, "CN", date(2026, 12, 2), datetime.now(timezone.utc), {"SSE:600519"})

        self.assertEqual(rows, [])
        get_factory.assert_not_called()

    def test_api_payload_accepts_mixed_datetime_and_iso_timestamps(self):
        fetched_at = datetime(2026, 12, 3, 0, 0, tzinfo=timezone.utc)
        payload = _database_payload([
            {"fetched_at": fetched_at, "as_of": "2026-12-02T15:00:00+08:00"},
            {"fetched_at": fetched_at.isoformat(), "as_of": "2026-12-02T15:00:00+08:00"},
        ], {})

        self.assertEqual(payload["fetched_at"], fetched_at.isoformat())
