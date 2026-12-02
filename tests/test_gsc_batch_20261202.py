import datetime as dt
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import gsc_weekly_tracker as gsc

class BatchedQueryTests(unittest.TestCase):
    def test_two_reads_preserve_device_and_window(self):
        periods=gsc.windows(dt.date(2026,12,2))
        calls=[]
        def request(url,access,body):
            calls.append(body)
            self.assertEqual(body["dimensions"], ["query","device"])
            self.assertEqual(body["dimensionFilterGroups"][0]["filters"][0]["expression"], "usa")
            return {"rows":[{"keys":["psychological mystery books","DESKTOP"],"clicks":0,"impressions":2,"ctr":0,"position":27 if body["startDate"]==periods[0]["startDate"] else 41}]}
        fetch=gsc.batched_fetch("test",None,periods,request)
        report=gsc.collect(dt.date(2026,12,2),fetch)
        self.assertEqual(len(calls),2)
        row=next(r for r in report["rows"] if r["keyword"]==gsc.KEYWORDS[0] and r["device"]=="DESKTOP")
        self.assertEqual(row["improvement"],14)
        self.assertIsNone(report["rows"][0]["current"]["position"])

    def test_duplicate_rows_fail_closed(self):
        row={"keys":["q","DESKTOP"],"position":1}
        with self.assertRaises(gsc.GscError):
            gsc.batched_fetch("test",None,gsc.windows(dt.date(2026,12,2)),lambda *args:{"rows":[row,row]})

    def test_failed_window_is_not_a_zero_report(self):
        def request(*args):
            raise gsc.GscError("network timeout")
        with self.assertRaises(gsc.GscError):
            gsc.batched_fetch("test",None,gsc.windows(dt.date(2026,12,2)),request)
