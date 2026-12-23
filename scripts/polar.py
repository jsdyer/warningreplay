"""Dated polar low observations. Only UTC check times and issue timestamps leave the runner."""
from datetime import datetime, timedelta, timezone
import json
import os
from pathlib import Path
import re
from urllib.error import HTTPError
from urllib.parse import unquote, urlencode
from urllib.request import build_opener, HTTPRedirectHandler, Request

KEYS = ("BARENTSWATCH_CLIENT_ID", "BARENTSWATCH_CLIENT_SECRET")
TOKEN = "https://id.barentswatch.no/connect/token"
ALERTS = "https://www.barentswatch.no/bwapi/v1/metalerts/polarlows?lang=en"
FILE = Path(__file__).resolve().parents[1] / "web/data/polar.json"
ERRORS = ("missing", "rejected", "quota", "invalid", "upstream")
WINDOW = timedelta(days=30)


class Failure(Exception):
    """Only fixed classifications are allowed in public receipts."""

    def __init__(self, status, reason=None):
        super().__init__(status)
        self.reason = reason


OAUTH_ERRORS = ("invalid_client", "invalid_scope", "unauthorized_client",
                "invalid_request", "unsupported_grant_type", "invalid_grant")


def check_oauth(data):
    error = data.get("error") if isinstance(data, dict) else None
    if error in OAUTH_ERRORS:
        kind = "rejected" if error in ("invalid_client", "invalid_scope", "unauthorized_client") else "invalid"
        raise Failure(kind, "token: " + error)


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def require(condition):
    if not condition:
        raise ValueError("Invalid polar low snapshot")


def timestamp(value):
    require(isinstance(value, str) and re.fullmatch(
        r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d{1,9})?(?:Z|[+-]\d\d:\d\d)", value))
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def request(req, limit):
    req.add_header("Accept", "application/json")
    req.add_header("Cache-Control", "no-store")
    req.add_header("User-Agent", "CoolCode-WarningReplay/1 (+https://coolcode.ca/warningreplay/)")
    try:
        with build_opener(NoRedirect()).open(req, timeout=20) as response:
            require(response.status == 200)
            data = response.read(limit + 1)
            require(len(data) <= limit)
            return json.loads(data)
    except HTTPError as exc:
        with exc:
            token = req.full_url == TOKEN
            stage = "token" if token else "alerts"
            if token and exc.code in (400, 401, 403):
                try:
                    check_oauth(json.loads(exc.read(4096)))
                except (ValueError, OSError):
                    pass
            reason = stage + " HTTP " + str(exc.code)
            # A generic denial can be an upstream or network policy. Only an
            # explicit OAuth rejection identifies a client or scope problem.
            if exc.code == 401:
                raise Failure("rejected", reason) from None
            if exc.code == 400:
                raise Failure("invalid", reason) from None
            if exc.code == 429:
                raise Failure("quota", reason) from None
            raise Failure("upstream", reason) from None


def client_id(value):
    """MyPage offers raw and URL-encoded copies. The form encoder needs the raw ID."""
    value = value.strip()
    if "@" not in value and ":" not in value and re.fullmatch(
        r".+%40.+%3[aA].+", value
    ):
        # Decode just the encoded ID once. A literal plus is part of the ID.
        return unquote(value, errors="strict")
    return value


def fetch(client, secret, send=request):
    client, secret = client_id(client), secret.rstrip("\r\n")
    if not client or not secret.strip():
        raise Failure("missing")
    form = urlencode(dict(client_id=client, client_secret=secret, scope="api",
                          grant_type="client_credentials")).encode()
    auth = send(Request(TOKEN, data=form,
                        headers={"Content-Type": "application/x-www-form-urlencoded"}), 65536)
    require(isinstance(auth, dict))
    check_oauth(auth)
    require(str(auth.get("token_type", "")).lower() == "bearer")
    bearer = auth.get("access_token")
    require(isinstance(bearer, str) and re.fullmatch(r"[\w.~+/\-=]+", bearer, re.ASCII))
    return send(Request(ALERTS, headers={"Authorization": "Bearer " + bearer}), 4_000_000)


def issues(alerts, at):
    require(isinstance(alerts, list) and len(alerts) <= 1000)
    result = []
    for alert in alerts:
        require(isinstance(alert, dict) and set(alert) <= {"sent", "id", "info"})
        require(isinstance(alert.get("info"), list) and alert["info"])
        require(all(isinstance(item, dict) and
                    any(k in item for k in ("areas", "description", "headLine")) for item in alert["info"]))
        require(timestamp(alert.get("sent")) <= at + timedelta(minutes=5))
        result.append(alert["sent"])
    return result


def verify(doc):
    require(set(doc) == {"status", "checked", "last_attempt", "count", "samples"})
    require(doc["status"] in ("ok", *ERRORS))
    attempt = timestamp(doc["last_attempt"])
    prev = None
    require(isinstance(doc["samples"], list))
    for row in doc["samples"]:
        require(set(row) == {"at", "sent"})
        at = timestamp(row["at"])
        require((prev is None or prev < at) and at <= attempt)
        require(isinstance(row["sent"], list) and len(row["sent"]) <= 1000)
        for sent in row["sent"]:
            require(timestamp(sent) <= at + timedelta(minutes=5))
        prev = at
    if prev is None:
        require(doc["checked"] is None and doc["count"] is None and doc["status"] != "ok")
    else:
        require(doc["checked"] == doc["samples"][-1]["at"])
        require(type(doc["count"]) is int and doc["count"] == len(doc["samples"][-1]["sent"]))
        require((prev == attempt) == (doc["status"] == "ok"))
    return doc


def collect(previous, stamp, load):
    at = timestamp(stamp)
    if previous is not None:
        verify(previous)
        require(timestamp(previous["last_attempt"]) < at)
    doc = dict(previous or {"samples": [], "checked": None, "count": None}, last_attempt=stamp)
    try:
        sent = issues(load(), at)
    except Failure as exc:
        doc["status"] = str(exc) if str(exc) in ERRORS else "invalid"
        if exc.reason and (exc.reason in {"token: " + s for s in OAUTH_ERRORS}
                           or re.fullmatch(r"(?:token|alerts) HTTP [1-5][0-9]{2}", exc.reason)):
            print("BarentsWatch check stopped at", exc.reason)
    except (ValueError, TypeError, OverflowError, RecursionError):
        doc["status"] = "invalid"
    except Exception:
        # Transport exceptions can include arbitrary headers. Never forward them.
        doc["status"] = "upstream"
    else:
        rows = [s for s in doc["samples"] if timestamp(s["at"]) > at - WINDOW]
        doc.update(status="ok", checked=stamp, count=len(sent), samples=rows + [dict(at=stamp, sent=sent)])
    return verify(doc)


def health(doc):
    verify(doc)
    return [dict(key=k, status=doc["status"], checkedAt=doc["last_attempt"],
                 lastSuccessAt=doc["checked"]) for k in KEYS]


def main():
    previous = json.loads(FILE.read_text()) if FILE.exists() else None
    stamp = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    doc = collect(previous, stamp, lambda: fetch(*(os.getenv(k, "") for k in KEYS)))
    tmp = FILE.with_suffix(".tmp")
    tmp.write_text(json.dumps(doc, separators=(",", ":")) + "\n")
    tmp.replace(FILE)
    if doc["status"] == "ok":
        print("Polar low alerts returned", doc["count"])
    else:
        print("::error::BarentsWatch polar low check failed (" + doc["status"] + ").")
        if not os.getenv("GITHUB_OUTPUT"):
            raise SystemExit(1)
        with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as out:
            print("failed=yes", file=out)


if __name__ == "__main__":
    main()
