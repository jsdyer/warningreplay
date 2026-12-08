"""Incrementally reconcile the dated MSC archive. Hourly polling can recover intervening issues."""

from archive import *
from datetime import timedelta
from concurrent.futures import ThreadPoolExecutor
from collections import defaultdict
from shapely.geometry import Polygon
import xml.etree.ElementTree as ET
import gzip, sys, re

base = "https://dd.weather.gc.ca/"


def utc(s):
    d = datetime.fromisoformat(s)
    if d.tzinfo is None:
        raise ValueError("Missing CAP time zone")
    return (
        d.astimezone(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")
    )


def geometry(area):
    rings = []
    for p in area.findall("polygon"):
        pts = [
            tuple(reversed([float(n) for n in pair.split(",")]))
            for pair in p.text.split()
        ]
        if not all(-180 <= x <= 180 and -90 <= y <= 90 for x, y in pts):
            raise ValueError("Invalid polygon")
        poly = Polygon(pts).simplify(0.008, preserve_topology=True)
        rings.append([[round(x, 4), round(y, 4)] for x, y in poly.exterior.coords])
    return rings


def parse(b, url):
    p = ET.fromstring(b)
    for x in p.iter():
        x.tag = x.tag.split("}")[-1]
    t = lambda k: (p.findtext(k) or "").strip()
    if (
        t("status") != "Actual"
        or t("scope") != "Public"
        or t("msgType") not in ["Alert", "Update", "Cancel"]
    ):
        return None, {}
    if not t("identifier"):
        raise ValueError("Missing CAP identifier")
    msg = dict(
        id=t("identifier"),
        sent=utc(t("sent")),
        type=t("msgType"),
        sender=t("sender"),
        refs=t("references").split(),
        url=url,
        sha256=sha(b),
        info=[],
    )
    areas = {}
    for i in p.findall("info"):
        lang = i.findtext("language", "en")[:2]
        if lang not in ("en", "fr"):
            continue
        params = {
            a.findtext("valueName", "").split(":")[-1]: a.findtext("value", "")
            for a in i.findall("parameter")
        }
        entry = {
            k: i.findtext(k, "").strip()
            for k in (
                "event",
                "headline",
                "description",
                "instruction",
                "severity",
                "certainty",
                "urgency",
                "onset",
            )
        }
        entry.update(
            lang=lang,
            expires=utc(i.findtext("expires")) if i.findtext("expires") else "",
            status=params.get("Alert_Location_Status", "unknown"),
            colour=params.get("Colour", ""),
            code=params.get("Designation_Code", ""),
            areas=[],
        )
        for a in i.findall("area"):
            clc = next(
                (
                    g.findtext("value")
                    for g in a.findall("geocode")
                    if g.findtext("valueName", "").endswith(":CLC")
                ),
                "",
            )
            area = dict(name=a.findtext("areaDesc", ""), clc=clc, rings=geometry(a))
            key = sha(dump(area))[:18]
            areas[key] = area
            entry["areas"].append(key)
        msg["info"].append(entry)
    if not msg["info"] and msg["type"] != "Cancel":
        raise ValueError("Missing warning details")
    return msg, areas


def children(url, pattern):
    body = get(url).decode()
    if "Index of" not in body:
        raise ValueError("Unexpected MSC directory")
    return sorted(
        {
            url + x
            for x in re.findall('href="([^"]+)"', body)
            if re.fullmatch(pattern, x)
        }
    )


def filelist(day):
    directory = f"{base}{day}/WXO-DD/alerts/cap/{day}/"
    with ThreadPoolExecutor(4) as pool:
        offices = children(directory, r"[A-Z]{4}/")
        hours = sum(pool.map(lambda u: children(u, r"[0-2]\d/"), offices), [])
        return sum(pool.map(lambda u: children(u, r"[A-Za-z0-9_.-]+\.cap"), hours), [])


def load(path):
    return (
        json.loads(gzip.decompress(path.read_bytes()))
        if path.exists()
        else dict(messages=[], areas={}, excluded=[])
    )


def store(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_bytes(gzip.compress(dump(data).encode(), compresslevel=8, mtime=0))
    tmp.replace(path)


def index(data):
    groups = defaultdict(lambda: dict(places=set(), count=0))
    for m in data["messages"]:
        for event in {i["event"] for i in m["info"] if i["lang"] == "en"}:
            g = groups[event]
            g["count"] += 1
            for i in m["info"]:
                if i["lang"] == "en" and i["event"] == event:
                    g["places"].update(data["areas"][a]["name"] for a in i["areas"])
    return {
        k: dict(count=v["count"], places=sorted(v["places"])) for k, v in groups.items()
    }


def collect(seed=None):
    s = read(DATA / "status.json", dict(days={}, retry=[]))
    errors = []
    retry = set()
    groups = defaultdict(list)
    files = {}
    if seed:
        for f in seed.glob("*.cap"):
            url = base + "/".join(f.name.split("_", 7))
            files[url] = f
        urls = sorted(files)
    else:
        today = datetime.now(timezone.utc).date()
        first = datetime.fromisoformat(s.get("checked_at") or now()).date() - timedelta(
            days=1
        )
        first = max(first, today - timedelta(days=28))
        days = set(s.get("retry", [])) | {
            (today - timedelta(days=i)).strftime("%Y%m%d")
            for i in range((today - first).days + 1)
        }
        urls = []
        for day in sorted(days, reverse=True):
            if datetime.strptime(day, "%Y%m%d").date() < today - timedelta(days=29):
                s.setdefault("unresolved_days", []).append(day)
                continue
            try:
                urls.extend(filelist(day))
            except Exception as e:
                errors.append(day + " " + str(e)[:100])
                retry.add(day)
    for url in urls:
        parts = url[len(base) :].split("/")
        groups[(parts[0], parts[5])].append(url)
    for (day, office), items in groups.items():
        rel = day + "/" + office + ".json.gz"
        path = DATA / rel
        data = load(path)
        known = {m["url"] for m in data["messages"]} | set(data["excluded"])
        ids = {m["id"] for m in data["messages"]}
        if known.issuperset(items):
            continue

        def fetch(url):
            try:
                return (
                    url,
                    parse(files[url].read_bytes() if seed else get(url), url),
                    None,
                )
            except Exception as e:
                return url, None, str(e)[:120]

        with ThreadPoolExecutor(4) as pool:
            for url, result, error in pool.map(fetch, sorted(set(items) - known)):
                if error:
                    retry.add(day)
                    errors.append(url + " " + error)
                    continue
                m, areas = result
                if m and m["id"] not in ids:
                    data["messages"].append(m)
                    ids.add(m["id"])
                    data["areas"].update(areas)
                else:
                    data["excluded"].append(url)
        data["messages"].sort(key=lambda x: (x["sent"], x["id"]))
        store(path, data)
        s["days"].setdefault(day, {})[office] = dict(
            file=rel, count=len(data["messages"]), events=index(data)
        )
    s["retry"] = sorted(retry)
    s["count"] = sum(o["count"] for d in s["days"].values() for o in d.values())
    if not s["count"]:
        raise ValueError("Empty CAP archive")
    finish(s, errors)


if __name__ == "__main__":
    collect(Path(sys.argv[1]) if len(sys.argv) > 1 else None)
