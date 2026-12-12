"""UK publication statistics. No UK bulletins, forecasts or shapes are stored."""
import hashlib
import json
import os
import re
import time
import urllib.request
import urllib.error
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo
from archive import DATA, now, read, save

BASE = "https://data.hub.api.metoffice.gov.uk/nswws/v1.1/objects/"
FILE = DATA / "uk.json"
ATOM = "{http://www.w3.org/2005/Atom}"
UK = ZoneInfo("Europe/London")


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def request(path):
    if not re.fullmatch(r"feed|(?:updated|issued)/[a-fA-F0-9-]{36}/?", path):
        raise ValueError("Unexpected path")
    key = os.environ["METOFFICE_WARNINGS_API_KEY"].strip()
    if not key:
        raise ValueError("Missing key")
    req = urllib.request.Request(BASE + path, headers={
        "apikey": key, "User-Agent": "CoolCode.ca archive statistics (+https://coolcode.ca/warningreplay/)"})
    for delay in [1, 2, 0]:
        try:
            with urllib.request.build_opener(NoRedirect()).open(req, timeout=25) as r:
                body = r.read(24_000_001)
            if not body or len(body) > 24_000_000 or key.encode() in body:
                raise ValueError("Invalid payload")
            return body
        except OSError as e:
            if not delay or getattr(e, "code", 500) in (401, 403, 404):
                raise
            time.sleep(delay)


def dt(stamp):
    value = datetime.fromisoformat(stamp.replace("Z", "+00:00"))
    if value.utcoffset() is None:
        raise ValueError("No timezone")
    return value


def path_for(node, kind):
    for link in node.findall(ATOM + "link"):
        parsed = urlsplit(link.get("href", ""))
        match = re.fullmatch(r"/nswws/v1\.1/objects/(" + kind + "/[a-fA-F0-9-]{36}/?)", parsed.path)
        if match and parsed.netloc == urlsplit(BASE).netloc and parsed.scheme == "https":
            return match[1]
    raise ValueError("Missing feed link")


def features(body):
    payload = json.loads(body)
    if payload["type"] != "FeatureCollection" or not isinstance(payload["features"], list):
        raise ValueError("Bad publication")
    return [f["properties"] for f in payload["features"]]


def tally(day, p):
    # Group a dual hazard only once. Region totals can overlap.
    types = p["weatherType"]
    if not isinstance(types, list) or not types or not all(re.fullmatch("[A-Z_ ]{2,24}", t) for t in types):
        raise ValueError("Unknown hazards")
    label = " + ".join(t.replace("_", " ").title() for t in types)
    row = day.setdefault(label, {"n": 0, "regions": {}, "changes": {}})
    row["n"] += 1
    for name in set(a["regionName"] for a in p["affectedAreas"]):
        if not name or len(name) > 100:
            raise ValueError("Bad area name")
        row["regions"][name] = row["regions"].get(name, 0) + 1
    status = p["warningStatus"]
    if status not in ("ISSUED", "CANCELLED", "EXPIRED"):
        raise ValueError("Unknown change")
    if status == "ISSUED" and float(p["warningVersion"]) > 1:
        status = "REVISED"
    row["changes"][status] = row["changes"].get(status, 0) + 1


def collect(previous, stamp, fetch=request):
    data = json.loads(json.dumps(previous)) if previous else {
        "days": {}, "seen": {}, "first": stamp, "gaps": [], "count": 0}
    feed = ET.fromstring(fetch("feed"))
    if feed.tag != ATOM + "feed":
        raise ValueError("Bad Atom response")
    dt(feed.findtext(ATOM + "updated"))
    entries = feed.findall(ATOM + "entry")
    checked = dt(stamp)
    if not previous:
        # Verify issued object access even during a quiet 24-hour period.
        features(fetch(path_for(feed, "issued")))
    elif checked - dt(data["checked"]) > timedelta(hours=24):
        data["gaps"].append([data["checked"], stamp])
    data["seen"] = {key: value for key, value in data["seen"].items()
                    if checked - dt(value) < timedelta(days=2)}
    for entry in reversed(entries):
        path = path_for(entry, "updated")
        digest = hashlib.sha256(path.rstrip("/").encode()).hexdigest()
        if digest in data["seen"]:
            continue
        publication = dt(entry.findtext(ATOM + "updated"))
        key = publication.astimezone(UK).date().isoformat()
        for p in features(fetch(path)):
            tally(data["days"].setdefault(key, {}), p)
            data["count"] += 1
        data["seen"][digest] = stamp
    data["checked"] = stamp
    return data


if __name__ == "__main__":
    try:
        snapshot = collect(read(FILE), now())
        save(FILE, snapshot)
        print("Verified Met Office publication statistics.", snapshot["count"], "changes observed.")
    except Exception as exc:
        print("::error::UK statistics unavailable. Earlier history retained.", type(exc).__name__, getattr(exc, "code", ""))
        raise SystemExit(1)
