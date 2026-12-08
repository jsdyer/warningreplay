"""Small shared helpers. The deployed repositories each carry their own copy."""

from pathlib import Path
from datetime import datetime, timezone
import os, json, time, hashlib, urllib.request, urllib.error

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "web/data"


def now():
    return (
        datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")
    )


def read(p, default=None):
    p = Path(p)
    return json.loads(p.read_text()) if p.exists() else default


def dump(obj):
    return json.dumps(obj, ensure_ascii=False, separators=(",", ":"), allow_nan=False)


def save(p, obj):
    p = Path(p)
    p.parent.mkdir(parents=True, exist_ok=True)
    b = dump(obj) + "\n"
    if p.exists() and p.read_text() == b:
        return
    tmp = p.with_suffix(".tmp")
    tmp.write_text(b)
    tmp.replace(p)


def sha(b):
    return hashlib.sha256(b if isinstance(b, bytes) else b.encode()).hexdigest()


def get(url, limit=55000000):
    headers = {"User-Agent": "CoolCode.ca public archive (+https://coolcode.ca/about/)"}
    if url.startswith("https://api.github.com/") and os.getenv("GH_READ_TOKEN"):
        headers["Authorization"] = "Bearer " + os.environ["GH_READ_TOKEN"]
    for n in range(3):
        try:
            with urllib.request.urlopen(
                urllib.request.Request(url, headers=headers), timeout=45
            ) as r:
                b = r.read(limit + 1)
                if len(b) > limit or not b:
                    raise ValueError("Unexpected document size")
                return b
        except (OSError, urllib.error.URLError):
            if n == 2:
                raise
            time.sleep(2**n)


def finish(status, errors):
    status["attempted"] = now()
    status["errors"] = errors
    if not errors:
        status["checked_at"] = status["attempted"]
    save(DATA / "status.json", status)
    if errors:
        print("::warning::Earlier records retained", errors)
        if os.getenv("GITHUB_OUTPUT"):
            with open(os.environ["GITHUB_OUTPUT"], "a") as f:
                print("partial=yes", file=f)
