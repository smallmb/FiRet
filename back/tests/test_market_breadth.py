"""验证广度公式的平盘口径、历史不足和不同周期收益。"""
import unittest
from datetime import date
from app.jobs.market_breadth import calculate_breadth, months_before


class MarketBreadthTests(unittest.TestCase):
    def test_flat_is_in_declining_group_and_missing_history_is_not_zero(self):
        # 官方市场广度将平盘归入下跌组，历史不足时显示空值。
        rows = [dict(symbol=str(i), price=10, change=change, volume=volume)
                for i, (change, volume) in enumerate(((1, 100), (-1, 200), (0, 300)))]
        result = calculate_breadth(rows, {}, dict(symbol='SSE:000001', name='上证', price=10), date(2026, 11, 11))
        self.assertEqual(result['metrics']['ad_ratio'], 0.5)
        self.assertEqual(result['metrics']['down_volume'], 500)
        self.assertIsNone(result['metrics']['pct_above_sma200'])
        self.assertIsNone(result['chart'][0]['newHigh'])

    def test_sma_and_equal_weight_returns(self):
        # 同一基准区间内，一只跑赢、一只跑输，平均收益差为零。
        rows = [dict(symbol='a', price=12, change=2, volume=100, high=12, low=10),
                dict(symbol='b', price=10, change=0, volume=200, high=10, low=9)]
        stats = dict(history_size=250, count19=19,count49=49,count199=199, history_as_of=date(2026,11,10), history_start=date(2025,1,1),
                     sum19=190, sum49=490, sum199=1990, month_close=10, quarter_close=10,
                     **{f'{side}_{period}': value for side,value in [('high',11),('low',9)] for period in ['week','month','quarter','year']})
        result = calculate_breadth(rows, {'a':stats,'b':stats}, dict(symbol='index',name='基准',price=11,month_close=10,quarter_close=10), date(2026,11,11))
        self.assertEqual(result['metrics']['pct_above_sma20'], 50)
        self.assertEqual(result['metrics']['pct_outperforming_benchmark_20d'], 50)
        self.assertAlmostEqual(result['metrics']['equal_weight_vs_benchmark_spread_21d'], 0)
        self.assertEqual(result['chart'][0]['newHigh'], 1)
        self.assertEqual(result['chart'][0]['newLow'], 1)

    def test_calendar_month_handles_month_end(self):
        # 自然月末回看不能用固定交易日数替代。
        self.assertEqual(months_before(date(2024,3,31),1),date(2024,2,29))

    def test_old_history_does_not_qualify_as_complete_sma_window(self):
        # 总行数足够但近期少一天，也不能拿更早的数据补作最近十九个交易日。
        rows=[dict(symbol='a',price=12,change=1,volume=100)]
        history={'a':dict(history_size=300,count19=18,count49=48,count199=198,history_as_of=date(2026,11,5))}
        result=calculate_breadth(rows,history,dict(symbol='index',name='基准'),date(2026,11,12))
        self.assertIsNone(result['metrics']['pct_above_sma20'])
        self.assertEqual(result['coverage']['sma20'],0)
