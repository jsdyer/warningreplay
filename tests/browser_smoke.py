"""Exercise real saved records at desktop and mobile widths, without logging visits."""

from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread
from functools import partial
import os, shutil
from playwright.sync_api import sync_playwright
from exercise import check, ready, polar_fixture

root = Path(__file__).resolve().parents[1]


class Quiet(SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


server = ThreadingHTTPServer(
    ("127.0.0.1", 0), partial(Quiet, directory=str(root / "dist"))
)
Thread(target=server.serve_forever, daemon=True).start()
live = os.environ.get("CHECK_URL")
url = live or f"http://127.0.0.1:{server.server_port}/"
out = root / "browser-checks"
out.mkdir(exist_ok=True)
with sync_playwright() as p:
    b = p.chromium.launch(
        executable_path=os.environ.get("CHROME_BIN"),
        proxy=(
            {"server": os.environ["HTTPS_PROXY"]}
            if live and os.getenv("HTTPS_PROXY")
            else None
        ),
    )
    for width in (1280, 375):
        c = b.new_context(
            ignore_https_errors=bool(live),
            viewport=dict(width=width, height=900),
            reduced_motion="reduce",
        )
        c.add_init_script(
            "Object.defineProperty(navigator,'globalPrivacyControl',{get:()=>true})"
        )

        def route(r):
            if (
                r.request.method != "GET"
                or "/assets/tool-" in r.request.url
                and not live
            ):
                r.fulfill(status=200, content_type="text/javascript", body="")
            else:
                r.continue_()

        c.route("**/*", route)
        page = c.new_page()
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto(url, timeout=90000)
        page.locator(ready).first.wait_for(timeout=60000)
        page.screenshot(path=out / f"{width}.png", full_page=True)
        assert page.evaluate(
            "document.documentElement.scrollWidth <= innerWidth"
        ), width
        check(page, width)
        if not live:
            polar_fixture(page, url)
            page.screenshot(path=out / f"polar-fixture-{width}.png", full_page=True)
        assert not errors, errors
        c.close()
    b.close()
server.shutdown()
