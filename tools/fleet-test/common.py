"""Shared pieces for the LoveSpark store-fleet tests.

Everything here runs Chromium headless (Playwright's bundled Chromium, new headless
mode), so no window ever opens. Branded Google Chrome cannot load unpacked
extensions from the command line any more, which is why the bundled build is used.

Setup once:  pip install playwright && python -m playwright install chromium
"""
from __future__ import annotations

import functools
import http.server
import json
import socketserver
import subprocess
import tempfile
import threading
from contextlib import contextmanager
from pathlib import Path

from playwright.sync_api import BrowserContext, sync_playwright

HERE = Path(__file__).resolve().parent
REPO = HERE.parent.parent
FIXTURES = HERE / "fixtures"


class _Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):  # keep test output readable
        pass

    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        super().end_headers()


@contextmanager
def fixture_server():
    """Serve tools/fleet-test/fixtures on a free 127.0.0.1 port; yields the base URL."""
    handler = functools.partial(_Quiet, directory=str(FIXTURES))
    socketserver.TCPServer.allow_reuse_address = True
    with socketserver.ThreadingTCPServer(("127.0.0.1", 0), handler) as srv:
        t = threading.Thread(target=srv.serve_forever, daemon=True)
        t.start()
        try:
            yield f"http://127.0.0.1:{srv.server_address[1]}"
        finally:
            srv.shutdown()


@contextmanager
def browser(ext_dir: Path | None = None, viewport=(1280, 800)):
    """A headless Chromium with one unpacked extension loaded (or none).

    Yields (context, profile_dir). The profile is a fresh temp folder every time.
    """
    with tempfile.TemporaryDirectory(prefix="ls-fleet-") as profile, sync_playwright() as pw:
        args = ["--no-first-run", "--no-default-browser-check", "--mute-audio"]
        if ext_dir is not None:
            args += [f"--disable-extensions-except={ext_dir}", f"--load-extension={ext_dir}"]
        ctx = pw.chromium.launch_persistent_context(
            profile,
            channel="chromium",  # full Chromium in new headless mode: extensions work
            headless=True,
            args=args,
            viewport={"width": viewport[0], "height": viewport[1]},
        )
        try:
            yield ctx, profile
        finally:
            ctx.close()


def extension_id(ctx: BrowserContext, timeout_s: float = 10.0) -> str | None:
    """The loaded extension's id, read from its service worker URL."""
    import time

    end = time.time() + timeout_s
    while time.time() < end:
        for sw in ctx.service_workers:
            if sw.url.startswith("chrome-extension://"):
                return sw.url.split("/")[2]
        try:
            ctx.wait_for_event("serviceworker", timeout=500)
        except Exception:
            pass
    return None


def service_worker(ctx: BrowserContext):
    for sw in ctx.service_workers:
        if sw.url.startswith("chrome-extension://"):
            return sw
    return None


def process_table(profile: str) -> list[dict]:
    """Every Chromium process of this profile: pid, kind, resident MB, CPU seconds.

    CPU seconds are cumulative per process and cover every thread (main, compositor,
    raster, GPU), which a page-level trace does not.
    """
    out = subprocess.run(
        ["ps", "-axo", "pid=,rss=,cputime=,command="], capture_output=True, text=True
    ).stdout
    rows = []
    for line in out.splitlines():
        if profile not in line:
            continue
        pid, rss, cpu, cmd = line.split(None, 3)
        kind = "browser"
        if "--type=" in cmd:
            kind = cmd.split("--type=")[1].split()[0]
            if kind == "renderer" and "--extension-process" in cmd:
                kind = "extension"
        parts = [float(x) for x in cpu.replace("-", ":").split(":")]
        secs = 0.0
        for p in parts:
            secs = secs * 60 + p
        rows.append({"pid": int(pid), "kind": kind, "rss_mb": int(rss) / 1024, "cpu_s": secs})
    return rows


def manifest(ext_dir: Path) -> dict:
    return json.loads((ext_dir / "manifest.json").read_text(encoding="utf-8-sig"))


def display_name(ext_dir: Path) -> str:
    m = manifest(ext_dir)
    name = m.get("name", ext_dir.name)
    if name.startswith("__MSG_"):
        key = name[6:-2]
        loc = ext_dir / "_locales" / m.get("default_locale", "en") / "messages.json"
        try:
            return json.loads(loc.read_text(encoding="utf-8-sig"))[key]["message"]
        except Exception:
            return ext_dir.name
    return name
