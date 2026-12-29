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


def get(url, limit=55000000, *, missing_delay=None):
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
        except (OSError, urllib.error.URLError) as exc:
            if n == 2:
                raise
            if missing_delay and isinstance(exc, urllib.error.HTTPError) and exc.code == 404:
                if n:
                    raise
                print(f"::warning::New CAP directory returned 404. Retrying in {missing_delay}s.")
                time.sleep(missing_delay)
                continue
            time.sleep(2**n)


def finish(status, errors):
    status["attempted"] = now()
    status["errors"] = errors
    pending = set(status.get("retry", [])) - set(status.get("missing_directories", {}))
    partial = bool(errors or pending)
    if not partial:
        status["checked_at"] = status["attempted"]
    save(DATA / "status.json", status)
    if partial:
        print("::warning::Earlier records retained", errors, "Dates queued:", status.get("retry", []))
        if os.getenv("GITHUB_OUTPUT"):
            with open(os.environ["GITHUB_OUTPUT"], "a") as f:
                print("partial=yes", file=f)
