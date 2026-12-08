import sys, pathlib, unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "scripts"))
import collect as c


class Messages(unittest.TestCase):
    def test_public(self):
        self.assertIsNone(c.parse(b"<alert><status>Test</status></alert>", "u")[0])
        self.assertEqual(c.utc("2026-12-08T03:00:00-04:00"), "2026-12-08T07:00:00Z")

    def test_integrity(self):
        s = c.read(c.DATA / "status.json")
        n = 0
        for d in s["days"].values():
            for o in d.values():
                data = c.load(c.DATA / o["file"])
                self.assertEqual(c.index(data), o["events"])
                n += len(data["messages"])
                for m in data["messages"]:
                    for i in m["info"]:
                        self.assertTrue(set(i["areas"]) <= data["areas"].keys())
        self.assertEqual(n, s["count"])
