"""Regenerate selected MET Norway historical months separately from BarentsWatch."""
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
import io
import json
from pathlib import Path
import re
import sys
from urllib.request import Request, urlopen
import xml.etree.ElementTree as ET
import zipfile

from polar import require, timestamp

ROOT = Path(__file__).resolve().parents[1]
DEST = ROOT / "web/data/polar-archive.json"
LAND = "https://naturalearth.s3.amazonaws.com/50m_cultural/ne_50m_admin_0_countries.zip"
ARCHIVE = "https://api.met.no/weatherapi/metalerts/2.0/archive"
MONTHS = ("2022-12", "2025-01")
BOUNDS = (-12, 60, 36, 81)


def download(url):
    req = Request(url, headers={"User-Agent": "CoolCode-WarningReplay/1 (+https://coolcode.ca/)"})
    with urlopen(req, timeout=40) as resp:
        require(resp.status == 200)
        data = resp.read(8_000_001)
        require(0 < len(data) <= 8_000_000)
        return data


def sources(month):
    require(re.fullmatch(r"20\d\d-(?:0[1-9]|1[012])", month))
    return {fmt: f"{ARCHIVE}.{fmt}?period={month}&event=polarLow&lang=en" for fmt in ("xml", "json")}


def validate(row, month):
    require(set(row) == {"id", "published", "type", "area", "label", "level", "interval", "outline"})
    require(re.fullmatch(r"[\d._]{12,80}", row["id"]))
    require(timestamp(row["published"]).strftime("%Y-%m") == month)
    require(row["type"] in ("Alert", "Update", "Cancel"))
    require(row["level"] in ("green", "yellow", "orange", "red"))
    require(all(isinstance(row[k], str) and 0 < len(row[k]) <= 600 for k in ("area", "label")))
    start, end = row["interval"]
    require(timestamp(start) <= timestamp(end))
    ring = row["outline"]
    require(4 <= len(ring) <= 5000 and ring[0] == ring[-1])
    west, south, east, north = BOUNDS
    for lon, lat in ring:
        require(west <= lon <= east and south <= lat <= north)
    return row


def extract(month, content, rss):
    geo = json.loads(content)
    require(geo["type"] == "FeatureCollection" and geo["lang"] == "en")
    channel = ET.fromstring(rss).find("channel")
    require(channel.findtext("language") == "en" and channel.findtext("title").endswith(month))
    items = channel.findall("item")
    by_id = {item.findtext("guid"): item for item in items}
    require(len(by_id) == len(items) == len(geo["features"]) > 0)
    rows = []
    for f in geo["features"]:
        p, geom = f["properties"], f["geometry"]
        require(p["event"] == "polarLow" and p.get("status") in ("Actual", None))
        item = by_id.pop(p["id"], None)
        require(item is not None and item.findtext("title") == p["title"])
        published = parsedate_to_datetime(item.findtext("pubDate")).astimezone(timezone.utc)
        require(geom["type"] == "Polygon" and len(geom["coordinates"]) == 1)
        rows.append(validate(dict(id=p["id"], type=p["type"], area=p["area"],
                                  published=published.strftime("%Y-%m-%dT%H:%M:%SZ"),
                                  level=p["awareness_level"].split(";")[1].strip(),
                                  label=p["eventAwarenessName"], interval=f["when"]["interval"],
                                  outline=geom["coordinates"][0]), month))
    return sorted(rows, key=lambda r: (r["published"], r["id"]))


def coastline(data):
    import shapefile
    from shapely.geometry import box, shape
    frame = box(*BOUNDS)
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        reader = shapefile.Reader(**{
            ext: io.BytesIO(archive.read("ne_50m_admin_0_countries." + ext))
            for ext in ("shp", "shx", "dbf")})
    lines = []
    for feature in reader.iterShapes():
        if not frame.intersects(box(*feature.bbox)):
            continue
        clipped = shape(feature.__geo_interface__).intersection(frame).simplify(.034)
        for island in getattr(clipped, "geoms", [clipped]):
            if island.geom_type == "Polygon" and island.area > .009:
                lines.append([[round(x, 3), round(y, 3)] for x, y in island.exterior.coords])
    require(lines)
    return lines


def main():
    cache = Path(sys.argv[1]) if len(sys.argv) > 1 else None
    doc = dict(retrieved=datetime.now(timezone.utc).date().isoformat(), months={}, bounds=BOUNDS,
               land=coastline((cache/"land.zip").read_bytes() if cache else download(LAND)))
    for month in MONTHS:
        urls = sources(month)
        body = {k: (cache/f"{month}.{k}").read_bytes() if cache else download(url) for k, url in urls.items()}
        doc["months"][month] = dict(sources=urls, records=extract(month, body["json"], body["xml"]))
    DEST.write_text(json.dumps(doc, ensure_ascii=False, separators=(",", ":")) + "\n")


if __name__ == "__main__":
    main()
