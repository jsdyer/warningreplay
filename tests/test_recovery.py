"""Replay midnight and rollover failures with no upstream requests."""

import io
import os
import pathlib
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from datetime import date, datetime
from unittest.mock import patch
from urllib.error import HTTPError

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "scripts"))
import archive
import collect as cap


class Recovery(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = pathlib.Path(temp.name)
        self.enterContext(patch.object(cap, "DATA", root))
        self.enterContext(patch.object(archive, "DATA", root))
        self.out = root / "output"
        self.enterContext(patch.dict(os.environ, GITHUB_OUTPUT=str(self.out)))
        self.enterContext(redirect_stdout(io.StringIO()))
        self.today = date(2026, 12, 29)
        self.status = root / "status.json"
        self.stamp = "2026-12-29T00:01:21Z"
        self.clock = self.enterContext(patch.object(cap, "datetime", wraps=datetime))
        self.clock.now.return_value = datetime.fromisoformat(self.stamp)
        self.enterContext(patch.object(archive, "now", return_value=self.stamp))
        self.sleep = self.enterContext(patch.object(archive.time, "sleep"))
        self.get = self.enterContext(patch.object(archive.urllib.request, "urlopen"))
        self.old = "2026-12-28T23:02:08Z"
        self.saved = {"20261228": {"CWTO": {"count": 27}}}
        cap.save(self.status, dict(days=self.saved, checked_at=self.old))

    def missing(self):
        return HTTPError("https://dd.weather.gc.ca/", 404, "Not Found", {}, None)

    def listing(self, content=""):
        return io.BytesIO(("Index of /" + content).encode())

    def test_rollover_retries_only_new_root_once_before_advancing(self):
        self.get.side_effect = [self.missing(), self.listing(), self.listing()]
        cap.collect()
        saved = cap.read(self.status)
        self.sleep.assert_called_once_with(90)
        self.assertEqual(self.get.call_count, 3)
        self.assertEqual(saved["checked_at"], self.stamp)
        self.assertEqual(saved["days"], self.saved)
        self.assertEqual(saved["errors"], [])
        self.assertFalse(self.out.exists())

    def test_persistent_404_keeps_queue_checked_time_and_records_until_recovery(self):
        self.get.side_effect = [self.missing(), self.missing(), self.listing()]
        cap.collect()
        saved = cap.read(self.status)
        self.sleep.assert_called_once_with(90)
        self.assertEqual(saved["checked_at"], self.old)
        self.assertEqual(saved["count"], 27)
        self.assertEqual(saved["retry"], ["20261229"])
        self.assertIn("20261229 HTTP Error 404", saved["errors"][0])
        self.assertIn("partial=yes", self.out.read_text())
        with patch.object(cap, "filelist", return_value=[]) as files:
            cap.collect()
        self.assertEqual(files.call_count, 2)
        self.assertEqual(cap.read(self.status)["retry"], [])
        self.assertEqual(cap.read(self.status)["checked_at"], self.stamp)

    def test_ordinary_dates_and_nested_failures_keep_short_retries(self):
        self.get.side_effect = [self.listing('<a href="CWTO/">')] + [self.missing() for _ in range(6)]
        cap.collect()
        self.assertEqual([call.args for call in self.sleep.call_args_list], [(1,), (2,), (1,), (2,)])
        self.assertEqual(cap.read(self.status)["retry"], ["20261228", "20261229"])

    def test_missing_closed_root_stays_unknown_without_blocking_later_checks(self):
        yesterday = "20261228"
        problem = HTTPError(cap.cap_root(yesterday), 404, "Not Found", {}, None)
        self.get.side_effect = [self.listing(), problem, problem, problem, self.listing()]
        cap.collect()
        self.assertEqual(cap.read(self.status)["checked_at"], self.old)
        self.assertIn("partial=yes", self.out.read_text())
        self.out.unlink()
        cap.collect()
        saved = cap.read(self.status)
        self.assertEqual(self.get.call_count, 5)
        self.assertFalse(self.out.exists())
        self.assertEqual(saved["checked_at"], self.stamp)
        self.assertEqual(saved["missing_directories"], {yesterday: "2026-12-29"})
        self.assertEqual(saved["retry"], [yesterday])
        self.assertEqual(saved["days"], self.saved)
        self.clock.now.return_value = datetime.fromisoformat("2026-12-30T01:10:00Z")
        with patch.object(cap, "filelist", return_value=[]) as files:
            cap.collect()
        files.assert_any_call(yesterday)
        self.assertEqual(cap.read(self.status)["retry"], [])
        self.assertEqual(cap.read(self.status)["missing_directories"], {})

    def test_last_available_day_included_and_expired_dates_never_reassigned(self):
        cap.save(self.status, dict(days=self.saved, checked_at="2026-11-27T23:04:17Z",
                                   retry=["20261127", "20261129"], unresolved_days=["20261126"]))
        calls = []
        with patch.object(cap, "filelist", side_effect=lambda d: calls.append(d) or []):
            cap.collect()
            first = cap.read(self.status)
            self.assertEqual(calls, ["20261229", "20261228", "20261130", "20261201"])
            self.assertEqual(first["unresolved_days"], ["20261126", "20261127", "20261128", "20261129"])
            self.assertEqual(len(first["retry"]), 26)
            self.assertEqual(first["checked_at"], "2026-11-27T23:04:17Z")
            self.assertIn("20261128", first["errors"][0])
            self.out.unlink()
            cap.collect()
            self.assertIn("partial=yes", self.out.read_text())
            self.assertFalse(cap.read(self.status)["errors"])
            for _ in range(12):
                cap.collect()
        recovered = cap.read(self.status)
        self.assertEqual(recovered["unresolved_days"], first["unresolved_days"])
        self.assertEqual(recovered["retry"], [])
        self.assertEqual(recovered["checked_at"], self.stamp)
        self.assertEqual(recovered["days"], self.saved)
        historical = [d for d in calls if d < "20261228"]
        self.assertEqual(len(set(historical)), 28)
        self.assertEqual(len(historical), 28)

    def test_persistent_failure_does_not_starve_untried_dates(self):
        cap.save(self.status, dict(days=self.saved, checked_at="2026-12-23T22:00:00Z"))

        def files(day):
            if day == "20261223":
                raise ValueError("Corrupt directory")
            return []

        with patch.object(cap, "filelist", side_effect=files):
            cap.collect()
            self.assertEqual(cap.read(self.status)["retry"], ["20261225", "20261226", "20261227", "20261223"])
            cap.collect()
            self.assertEqual(cap.read(self.status)["retry"], ["20261227", "20261223"])
            cap.collect()
            self.assertEqual(cap.read(self.status)["retry"], ["20261223"])
        self.assertEqual(cap.read(self.status)["checked_at"], "2026-12-23T22:00:00Z")

    def test_normal_check_needs_only_the_two_open_dates_across_midnight(self):
        self.assertEqual(cap.scan_days(dict(checked_at=self.old), self.today),
                         (["20261229", "20261228"], [], []))
        with self.assertRaises(ValueError):
            cap.scan_days(dict(planned_through="2026-12-30"), self.today)
