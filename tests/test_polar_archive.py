from datetime import datetime
import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from polar_archive import DEST, MONTHS, extract, sources, validate


class Archive(unittest.TestCase):
    def test_real_history(self):
        doc = json.loads(DEST.read_bytes())
        self.assertEqual(set(doc["months"]), set(MONTHS))
        datetime.fromisoformat(doc["retrieved"])
        self.assertTrue(doc["land"])
        for key, pack in doc["months"].items():
            self.assertEqual(sources(key), pack["sources"])
            rows = pack["records"]
            self.assertTrue(rows)
            self.assertEqual(len(rows), len(set(r["id"] for r in rows)))
            self.assertEqual(rows, sorted(rows, key=lambda r: (r["published"],r["id"])))
            for row in rows:
                validate(row, key)

    def test_extra_month_and_independent_formats(self):
        identifier = "2.49.0.1.578.0.20260217083311.111"
        month = "2026-02"
        rss = f"""<rss><channel><language>en</language><title>MET Norway Weather alerts {month}</title>
          <item><title>Example</title><guid>{identifier}</guid>
          <pubDate>Tue, 17 Feb 2026 10:00:00 +0000</pubDate></item></channel></rss>"""
        properties = dict(event="polarLow", status="Actual", type="Update", area="Example", id=identifier,
                          title="Example", awareness_level="1; green; Minor", eventAwarenessName="No polar low")
        ring = [[11,62],[13,63],[12,61],[11,62]]
        interval = ["2026-02-17T11:00:00Z","2026-02-17T13:30:00Z"]
        feature = dict(properties=properties, geometry=dict(type="Polygon", coordinates=[ring]),
                       when=dict(interval=interval))
        body = json.dumps(dict(type="FeatureCollection",lang="en",features=[feature]))
        row, = extract(month, body, rss)
        self.assertEqual(row["published"], "2026-02-17T10:00:00Z")
        self.assertEqual(row["outline"], ring)
        for bad in [rss.replace("Example","Other"), rss.replace(identifier, identifier+"1")]:
            with self.assertRaises(ValueError):
                extract(month, body, bad)
        for bad in (dict(area=""), dict(interval=interval[::-1]), dict(outline=ring[:-1]),
                    dict(level="unsafe"), dict(outline=[[11,62],[11,65],[0,0],[11,62]])):
            with self.assertRaises(ValueError):
                validate(dict(row, **bad), month)
