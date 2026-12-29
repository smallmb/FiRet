"""Source failover, close-only data semantics and timestamped snapshots."""
from datetime import date, datetime, timezone
import unittest
import pandas as pd
from akshare_worker import _first_frame
from app.integrations.akshare.tencent_hk import parse_timeline
from app.integrations.akshare.intraday import normalize_minutes
from app.integrations.akshare.timestamped_quotes import parse_tencent_quotes
from app.collectors.news.collector import normalize_direct
from app.collectors.stock.eod import closing_snapshots

def frame(day):
    return pd.DataFrame([{"date":day,"open":10,"high":11,"low":9,"close":10.5}])

class SourceRecoveryTests(unittest.TestCase):
    def test_reject_multiple_sources(self):
        """拒绝在同一批次配置多个来源。"""
        with self.assertRaises(RuntimeError):
            _first_frame(None, [("old", lambda: frame("2026-11-23")), ("new", lambda: frame("2026-11-24"))])

    def test_stale_only_is_preserved_as_partial_not_invented(self):
        f,p=_first_frame(None,[("old",lambda:frame("2026-11-23"))],
                         start="20261120",end="20261124")
        self.assertEqual(p,"old")
        self.assertEqual(f.iloc[0]["date"],"2026-11-23")

    def test_timeline_keeps_missing_ohlc_and_gap_quantity(self):
        source={"date":"20261124","data":["0930 10 100 1000","0931 11 150 1550","0933 12 200 2150"]}
        rows=normalize_minutes(parse_timeline(source),"HKEX","TencentTimeline")
        self.assertEqual(rows[1]["volume"],50)
        self.assertEqual(rows[1]["turnover"],550)
        self.assertIsNone(rows[2]["volume"])
        self.assertIsNone(rows[0]["high"])
        self.assertIsNone(rows[0]["low"])
        self.assertIsNone(rows[0]["open"])
        self.assertIsNone(parse_timeline(source,index=True)[0]["volume"])

    def test_hk_quote_units_and_explicit_time(self):
        fields=["0"]*48
        for i,v in {1:"Tencent",3:"341.6",4:"344",5:"352",6:"29393105",30:"2026/11/24 16:08:15",31:"-2.4",32:"-.7",33:"353",34:"340",37:"10123426303.24"}.items():
            fields[i]=v
        row=parse_tencent_quotes('v_hk00700="'+"~".join(fields)+'"')[0]
        self.assertEqual(row["symbol"],"HKEX:00700")
        self.assertEqual(row["volume"],29393105)
        self.assertEqual(row["turnover"],10123426303.24)
        self.assertEqual(row["as_of"],"2026-11-24T16:08:15+08:00")

    def test_direct_news_requires_link_and_actual_time(self):
        good={"标题":"headline","摘要":"summary","发布时间":"2026-11-24 17:01:00","链接":"https://example.org/a"}
        rows=normalize_direct([good,good,dict(good,链接=None),dict(good,发布时间=None)])
        self.assertEqual(len(rows),1)
        self.assertEqual(rows[0]["published_at"].hour,9)

    def test_closing_snapshot_excludes_preclose_and_young(self):
        day=date(2026,11,24)
        now=datetime(2026,11,24,8,25,tzinfo=timezone.utc)
        rows=[dict(symbol="HKEX:00700",as_of=t) for t in
              ("2026-11-24T15:59:00+08:00","2026-11-24T16:08:00+08:00","2026-11-24T16:15:00+08:00")]
        self.assertEqual(closing_snapshots(rows,day,now),[rows[1]])
