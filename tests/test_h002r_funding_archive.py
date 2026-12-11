import unittest
from datetime import datetime,timezone
from scripts.acquire_h002r_funding_archive import month_bounds

class FundingArchiveTests(unittest.TestCase):
    def test_month_bounds_january(self):
        a,b=month_bounds("2024-01")
        self.assertEqual(datetime.fromtimestamp(a/1000,timezone.utc).isoformat(),"2024-01-01T00:00:00+00:00")
        self.assertEqual(datetime.fromtimestamp(b/1000,timezone.utc).isoformat(),"2024-02-01T00:00:00+00:00")
    def test_december_rollover(self):
        a,b=month_bounds("2025-12")
        self.assertEqual(datetime.fromtimestamp(b/1000,timezone.utc).isoformat(),"2026-01-01T00:00:00+00:00")

if __name__=="__main__": unittest.main()
