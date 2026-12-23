from pathlib import Path
import io
import json
import sys
import tempfile
from unittest import TestCase
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.parse import parse_qs

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"scripts"))
import polar

STAMP = "2026-12-23T10:00:00Z"
LATER = "2026-12-23T11:00:00Z"
ALERT = dict(id="ignore", sent="2026-12-23T09:30:00+01:00", info=[dict(headLine="ignore")])


class Polar(TestCase):
    def test_empty_is_a_real_observation_and_rows_are_not_storm_counts(self):
        prior = polar.collect(None, STAMP, lambda: [])
        self.assertEqual(prior["count"], 0)
        now = polar.collect(prior, LATER, lambda: [ALERT, ALERT])
        self.assertEqual(now["count"], 2)
        self.assertEqual(now["samples"][1]["sent"], [ALERT["sent"]] * 2)
        self.assertNotIn("ignore", json.dumps(now))
        self.assertEqual(prior["samples"], [dict(at=STAMP, sent=[])])
        self.assertEqual(len(polar.collect(now, "2027-01-25T12:00:00Z", lambda: [])["samples"]), 1)

    def test_failed_check_keeps_success_and_recovery_resets_pair(self):
        def failed():
            raise polar.Failure("rejected")
        first = polar.collect(None, STAMP, failed)
        self.assertIsNone(first["count"])
        self.assertIsNone(first["checked"])
        before = polar.collect(None, STAMP, lambda: [ALERT])
        error = polar.collect(before, LATER, failed)
        self.assertEqual(error["samples"], before["samples"])
        self.assertEqual(polar.health(error), [dict(key=k, status="rejected", checkedAt=LATER,
                                                    lastSuccessAt=STAMP) for k in polar.KEYS])
        recovered = polar.collect(error, "2026-12-23T11:01:00Z", lambda: [])
        self.assertTrue(all(v["status"] == "ok" for v in polar.health(recovered)))

    def test_invalid_records_never_become_zero(self):
        for bad in (None, {}, [{}], [dict(ALERT, sent=STAMP[:-1])],
                    [dict(ALERT, sent=LATER)], [dict(ALERT, info=None)], "html"):
            self.assertEqual(polar.collect(None, STAMP, lambda: bad)["status"], "invalid")
        good = polar.collect(None, STAMP, lambda: [ALERT])
        for extra in (dict(count=2), dict(text="ignore"), dict(status="bad"),
                      dict(samples=[dict(at=STAMP, sent=["junk"])])):
            with self.assertRaises(ValueError):
                polar.health(dict(good, **extra))
        with self.assertRaises(ValueError):
            polar.collect(good, STAMP, lambda: [])

    def test_request_scope_and_header(self):
        def send(req, size):
            if req.full_url == polar.TOKEN:
                self.assertEqual(req.method if hasattr(req, "method") else req.get_method(), "POST")
                self.assertEqual(parse_qs(req.data.decode()),
                    dict(client_id=["a@b:demo"], client_secret=["a+b"], scope=["api"],
                         grant_type=["client_credentials"]))
                return dict(token_type="Bearer", access_token="fixture")
            self.assertEqual(req.full_url, polar.ALERTS)
            self.assertEqual(req.get_header("Authorization"), "Bearer fixture")
            self.assertIsNone(req.data)
            return []
        self.assertEqual(polar.fetch(" a@b:demo\n", "a+b\r\n", send), [])
        self.assertEqual(polar.collect(None, STAMP, lambda: polar.fetch("", "a+b", send))["status"], "missing")
        self.assertIsNone(polar.NoRedirect().redirect_request())

    def test_both_mypage_copy_buttons_produce_one_identical_request(self):
        forms = []
        def submit(req, size):
            forms.append(req.data)
            raise polar.Failure("rejected")

        raw = "example+app@example.invalid:forecast%3A"
        encoded = "example%2Bapp%40example.invalid%3Aforecast%253A"
        for value in (raw, encoded, encoded.replace("%3A", "%3a")):
            with self.assertRaises(polar.Failure):
                polar.fetch(value, " test%2B+&= \r\n", submit)
        self.assertEqual(len(forms), 3)
        self.assertEqual(len(set(forms)), 1)
        self.assertEqual(parse_qs(forms[0].decode()), dict(
            client_id=[raw], client_secret=[" test%2B+&= "],
            scope=["api"], grant_type=["client_credentials"]))
        self.assertEqual(polar.client_id("custom%3Aname"), "custom%3Aname")

    def test_fixed_error_classes_only(self):
        for code, status in [(400, "invalid"), (401, "rejected"), (403, "upstream"),
                             (429, "quota"), (502, "upstream"), (302, "upstream")]:
            with patch.object(polar, "build_opener") as op:
                op.return_value.open.side_effect = HTTPError(polar.TOKEN, code, "omit", {}, io.BytesIO(b"omit"))
                doc = polar.collect(None, STAMP, lambda: polar.fetch("demo", "fixture"))
                self.assertEqual(doc["status"], status)
                self.assertNotIn("omit", json.dumps(doc))

    def test_scope_and_client_are_distinguished_without_echoing_details(self):
        for error in ("invalid_client", "invalid_scope", "omit"):
            with patch.object(polar, "build_opener") as op, patch("sys.stdout", new_callable=io.StringIO) as log:
                body = json.dumps(dict(error=error, error_description="omit")).encode()
                op.return_value.open.side_effect = HTTPError(polar.TOKEN, 400, "omit", {}, io.BytesIO(body))
                doc = polar.collect(None, STAMP, lambda: polar.fetch("demo", "fixture"))
                self.assertNotIn("omit", log.getvalue() + json.dumps(doc))
                self.assertIn("token HTTP 400" if error == "omit" else "token: " + error, log.getvalue())
                self.assertEqual(doc["status"], "invalid" if error == "omit" else "rejected")

    def test_workflow_flags_failure_with_no_provider_content(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "polar.json"
            out = Path(d) / "outputs"
            with patch.object(polar, "FILE", path), patch.dict("os.environ", {"GITHUB_OUTPUT": str(out)}), \
                 patch.object(polar, "fetch", side_effect=OSError("omit")), patch("sys.stdout", new_callable=io.StringIO) as log:
                polar.main()
            self.assertEqual(out.read_text(), "failed=yes\n")
            self.assertEqual(json.loads(path.read_text())["status"], "upstream")
            self.assertNotIn("omit", path.read_text() + log.getvalue())
