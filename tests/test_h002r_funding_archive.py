import unittest
from datetime import datetime,timezone
from scripts.acquire_h002r_funding_archive import month_bounds, previous_completed_mark_proxy
from decimal import Decimal

class FundingArchiveTests(unittest.TestCase):
    def test_month_bounds_january(self):
        a,b=month_bounds("2024-01")
        self.assertEqual(datetime.fromtimestamp(a/1000,timezone.utc).isoformat(),"2024-01-01T00:00:00+00:00")
        self.assertEqual(datetime.fromtimestamp(b/1000,timezone.utc).isoformat(),"2024-02-01T00:00:00+00:00")
    def test_december_rollover(self):
        a,b=month_bounds("2025-12")
        self.assertEqual(datetime.fromtimestamp(b/1000,timezone.utc).isoformat(),"2026-01-01T00:00:00+00:00")

    def test_uses_latest_completed_candle_when_exact_prior_minute_missing(self):
        marks={100000:Decimal("10"),160000:Decimal("11")}
        candle,price,age=previous_completed_mark_proxy(180013,marks)
        self.assertEqual(candle,100000)
        self.assertEqual(price,Decimal("10"))
        self.assertEqual(age,20013)

    def test_rejects_stale_mark_proxy(self):
        marks={0:Decimal("10")}
        with self.assertRaises(RuntimeError):
            previous_completed_mark_proxy(300001,marks,max_age_ms=120000)

    def test_does_not_use_incomplete_current_minute(self):
        marks={0:Decimal("10"),60000:Decimal("11")}
        candle,price,age=previous_completed_mark_proxy(119999,marks)
        self.assertEqual(candle,0)
        self.assertEqual(price,Decimal("10"))

if __name__=="__main__": unittest.main()
