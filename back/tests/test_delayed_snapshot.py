from datetime import datetime,timedelta,timezone
from unittest import TestCase
from unittest.mock import patch
from contextlib import nullcontext
from sqlalchemy import text
from app.collectors.stock.delayed_snapshot import validated_row
from app.repositories.delayed_snapshot_repository import latest_published,market_rows
from app.core.database import get_engine
from app.models.delayed_snapshot import snapshot

class DelayedSnapshotTests(TestCase):
    def test_reject_invalid_or_future_source_time(self):
        now=datetime(2026,11,25,6,0,tzinfo=timezone.utc)
        row=dict(symbol="SSE:600519",price=10,previous_close=9,change=1,change_percent=11,volume=10,turnover=100,as_of="2026-11-25T14:00:00+08:00")
        self.assertIsNotNone(validated_row(row,now.date(),now-timedelta(hours=4),now,"test","test"))
        for stamp in ("2026-11-25","2026-11-25T14:00:01+08:00","2026-11-24T14:00:00+08:00","2026-11-25T13:40:00+08:00"):
            self.assertIsNone(validated_row(dict(row,as_of=stamp),now.date(),now-timedelta(hours=4),now,"test","test"))
    def test_actual_sql_publish_boundary(self):
        now=datetime.now(timezone.utc);day=now.date()
        with get_engine().connect() as conn,conn.begin():
            conn.execute(text("CREATE TEMP TABLE fact_market_delayed_snapshot (LIKE public.fact_market_delayed_snapshot INCLUDING ALL) ON COMMIT DROP"))
            for minutes in (16,14):
                finish=now-timedelta(minutes=minutes)
                conn.execute(snapshot.insert().values(market="CN",trade_date=day,started_at=finish-timedelta(seconds=2),
                   finished_at=finish,publish_at=finish+timedelta(minutes=15),source_min_at=finish,source_max_at=finish,
                   universe_count=1,requested_count=1,row_count=1,payload=[{"test":minutes}]))
            with patch("app.repositories.delayed_snapshot_repository.get_engine") as engine:
                engine.return_value.connect.side_effect=lambda:nullcontext(conn)
                self.assertEqual(latest_published("CN",day,now)["payload"],[{"test":16}])
                self.assertIsNone(latest_published("CN",day,now-timedelta(minutes=2)))
    def test_before_release_uses_certified_close(self):
        now=datetime(2026,11,25,6,0,tzinfo=timezone.utc)
        row={"as_of":"2026-11-24T15:00:00+08:00"}
        with patch("app.repositories.delayed_snapshot_repository.latest_published",return_value=None):
            day,rows,meta=market_rows([row],"CN",now)
        self.assertEqual(day.isoformat(),"2026-11-24")
        self.assertEqual(rows,[row])
        self.assertTrue(meta["snapshot_stale"])

    def test_normalization_preserves_previous_close(self):
        from app.api.market_routes import _quote_records
        rows=_quote_records([dict(code="sh600519",price=10,previous_close=9)],"CN")
        self.assertEqual(rows[0]["previous_close"],9)
