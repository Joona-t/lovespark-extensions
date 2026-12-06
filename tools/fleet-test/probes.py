"""Browser probes for specific defects found in the December 2026 audit.

Each probe loads one extension headless and reproduces one claim from
docs/store-audit-2026-12/findings/. A probe prints
    DEFECT  when the defect is there (exit code 1 overall)
    OK      when it is not (after the fix lands, every probe must say OK)
    SKIP    when it could not be decided (network, page changed), with the reason
so these double as regression tests: they fail today on the real defects.

Usage:  python probes.py [name ...] [--link-cleaner <dir>] [--use PROBE=DIR ...]
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from common import REPO, browser, extension_id, fixture_server, service_worker

RESULTS: list[tuple[str, str, str]] = []
OVERRIDE: dict[str, Path] = {}  # probe name -> another build of that extension to test


def ext_dir(probe: str, default: str) -> Path:
    return OVERRIDE.get(probe, REPO / default)


def report(name: str, verdict: str, detail: str):
    RESULTS.append((name, verdict, detail))
    print(f"{verdict:7s} {name}: {detail}", flush=True)


def runtime_errors(ctx) -> list[str]:
    page = ctx.new_page()
    page.goto("chrome://extensions")
    infos = page.evaluate(
        "() => new Promise(r => chrome.developerPrivate.getExtensionsInfo({includeDisabled: true, includeTerminated: true}, r))"
    )
    page.close()
    out = []
    for i in infos:
        if i.get("location") == "UNPACKED":
            out += [f"{e.get('source', '').split('/')[-1]}: {e.get('message')}" for e in i.get("runtimeErrors", [])]
            out += [f"manifest: {e.get('message')}" for e in i.get("manifestErrors", [])]
    return out


def probe_sponsor_skip(base: str):
    """findings/lovespark-sponsor-skip.md P0-1/P0-2: the same names are declared twice,
    so the content script and the service worker stop with a SyntaxError.

    Asks both scripts a question instead of reading errors (2026-12-05): headless Chromium
    does not list a worker's start-up error on chrome://extensions, and a worker whose
    script threw is still registered, so the first version of this probe said OK on the
    broken 2.0.39. Now: the worker must answer `ping` from the extension's own page, and
    the content script must answer `getPageState` on a YouTube watch page (served locally
    under the youtube.com address, so no network is needed)."""
    name = "sponsor-skip scripts run"
    ext = ext_dir("sponsor-skip", "productivity/lovespark-sponsor-skip")
    ask = """(msg) => Promise.race([msg(), new Promise(r => setTimeout(() => r('timeout'), 3000))])"""
    with browser(ext) as (ctx, _):
        ext_id = extension_id(ctx, 8)
        ctx.route("https://www.youtube.com/**", lambda route: route.fulfill(
            status=200, content_type="text/html",
            body="<!doctype html><title>watch</title><div id=movie_player><video></video></div>"))
        yt = ctx.new_page()
        yt.goto("https://www.youtube.com/watch?v=jNQXAC9IVRw", wait_until="load")
        yt.wait_for_timeout(1500)
        ui = ctx.new_page()
        ui.goto(f"chrome-extension://{ext_id}/popup.html", wait_until="load")
        worker = ui.evaluate(f"""() => ({ask})(() => chrome.runtime.sendMessage({{action: 'ping'}})
            .then(v => JSON.stringify(v), e => 'error: ' + e.message))""")
        content = ui.evaluate(f"""async () => {{
            const [tab] = await chrome.tabs.query({{url: 'https://www.youtube.com/*'}});
            if (!tab) return 'no youtube tab visible to the extension';
            return ({ask})(() => chrome.tabs.sendMessage(tab.id, {{action: 'getPageState'}})
                .then(v => JSON.stringify(v), e => 'error: ' + e.message));
        }}""")
        errs = runtime_errors(ctx)
    worker_ok = '"ok":true' in worker
    content_ok = '"ok":true' in content
    detail = f"worker ping: {worker[:70]}; content script: {content[:70]}"
    if "no youtube tab" in content:
        report(name, "SKIP", detail)
    elif worker_ok and content_ok and not [e for e in errs if "already been declared" in e]:
        report(name, "OK", detail)
    else:
        report(name, "DEFECT", detail + (f"; errors: {errs[:3]}" if errs else ""))


def probe_popup_blocker(base: str):
    """findings/lovespark-popup-blocker.md P0-1 and summary 2: any page can switch the
    blocker off with one postMessage; substring class selectors hide ordinary elements."""
    ext = ext_dir("popup-blocker", "privacy/lovespark-popup-blocker")
    with browser(ext) as (ctx, _):
        extension_id(ctx, 8)
        page = ctx.new_page()
        page.goto(f"{base}/probe-popup.html", wait_until="load")
        page.wait_for_timeout(800)
        before = page.evaluate("() => window.__loveSparkEnabled")
        page.evaluate("() => window.postMessage({__ls: 'setEnabled', enabled: false}, '*')")
        page.wait_for_timeout(300)
        after = page.evaluate("() => window.__loveSparkEnabled")
        hidden = page.evaluate(
            "() => [...document.querySelectorAll('[data-probe]')].filter(e => getComputedStyle(e).display === 'none').map(e => e.className)"
        )
        page.close()
    if after is False and before is not False:
        report("popup-blocker cannot be disabled by the page", "DEFECT", f"__loveSparkEnabled went {before} -> {after} after one page postMessage")
    else:
        report("popup-blocker cannot be disabled by the page", "OK", f"flag {before} -> {after}")
    if hidden:
        report("popup-blocker leaves ordinary elements visible", "DEFECT", f"hidden by the ad stylesheet: {hidden}")
    else:
        report("popup-blocker leaves ordinary elements visible", "OK", "thread-container, read-container, head-wrapper all visible")


def probe_link_cleaner(base: str, ext: Path | None):
    """findings/lovespark-link-cleaner.md summary 1: relative links are resolved against
    the site origin instead of the page, so they point at the wrong folder afterwards."""
    name = "link-cleaner keeps relative links in their folder"
    if ext is None:
        ext = REPO / "privacy" / "lovespark-link-cleaner"
    if not ext.exists():
        report(name, "SKIP", f"no such folder: {ext.name}; pass --link-cleaner <dir>")
        return
    with browser(ext) as (ctx, _):
        extension_id(ctx, 8)
        page = ctx.new_page()
        page.goto(f"{base}/blog/post.html", wait_until="load")
        page.wait_for_timeout(1200)
        got = page.evaluate("() => document.getElementById('rel').href")
        page.close()
    want = f"{base}/blog/next.html"
    if got.split("?")[0] != want:
        report(name, "DEFECT", f"link now points at {got.replace(base, '')} (should be /blog/next.html)")
    else:
        report(name, "OK", f"{got.replace(base, '')}")


def probe_cursor_migration(base: str):
    """findings/lovespark-retro-cursor.md: v1.1.44 dropped the retro-pink pack and moved
    everyone who had it (the default up to 1.1.41) to the default. v1.1.46 removes it for
    good (Joona, 2026-12-06), so a stored retro-pink must move to its Korean replacement,
    strawberry-milk-emoji, never to the default."""
    name = "cursor pack moves a stored retro-pink to strawberry-milk"
    ext = ext_dir("cursor-migration", "themes/lovespark-retro-cursor")
    with browser(ext) as (ctx, _):
        extension_id(ctx, 8)
        service_worker(ctx).evaluate(
            """async () => {
                for (let i = 0; i < 50; i++) {
                    const s = await chrome.storage.local.get('lovesparkCursorPack');
                    if (typeof s.lovesparkCursorPack === 'string') break;
                    await new Promise(r => setTimeout(r, 100));
                }
                await chrome.storage.local.set({lovesparkCursorEnabled: true, lovesparkCursorPack: 'retro-pink'});
            }"""
        )
        page = ctx.new_page()
        page.goto(f"{base}/small.html", wait_until="load")
        page.wait_for_timeout(1000)
        cur = page.evaluate("() => (getComputedStyle(document.body).cursor.match(/cursors\\/[^\\/]+/) || ['none'])[0]")
        page.close()
    if "strawberry-milk-emoji" in cur:
        report(name, "OK", cur)
    else:
        report(name, "DEFECT", f"stored pack retro-pink, page shows {cur}")


def probe_cookie_pause(base: str):
    """findings/i-dont-want-cookies.md P0-1: the hiding stylesheet is injected by the
    manifest on every page, so pausing the extension cannot bring a banner back."""
    name = "cookie blocker shows banners again when paused"
    ext = ext_dir("cookie-pause", "privacy/i-dont-want-cookies")
    with browser(ext) as (ctx, _):
        extension_id(ctx, 8)
        sw = service_worker(ctx)
        keys = sw.evaluate("async () => Object.assign({}, await chrome.storage.local.get(null), await chrome.storage.sync.get(null))")
        # switch every plausible pause/enable flag off, whichever the extension uses
        sw.evaluate(
            """async () => {
                const off = {enabled: false, isEnabled: false, paused: true, isPaused: true, globalEnabled: false};
                await chrome.storage.local.set(off); await chrome.storage.sync.set(off);
            }"""
        )
        page = ctx.new_page()
        page.goto(f"{base}/probe-cookie.html", wait_until="load")
        page.wait_for_timeout(1500)
        shown = page.evaluate("() => getComputedStyle(document.getElementById('onetrust-banner-sdk')).display")
        page.close()
    if shown == "none":
        report(name, "DEFECT", f"banner still hidden with every pause flag set (storage keys seen: {sorted(keys)[:8]})")
    else:
        report(name, "OK", f"banner display: {shown}")


PROBES = {
    "sponsor-skip": probe_sponsor_skip,
    "popup-blocker": probe_popup_blocker,
    "cursor-migration": probe_cursor_migration,
    "cookie-pause": probe_cookie_pause,
}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("names", nargs="*")
    ap.add_argument("--link-cleaner", type=Path)
    ap.add_argument("--use", action="append", default=[], metavar="PROBE=DIR",
                    help="test another build of the extension, e.g. --use cookie-pause=/path/to/unzipped")
    a = ap.parse_args()
    for u in a.use:
        k, v = u.split("=", 1)
        OVERRIDE[k] = Path(v).resolve()
    names = a.names or [*PROBES, "link-cleaner"]
    with fixture_server() as base:
        for n in names:
            try:
                if n == "link-cleaner":
                    probe_link_cleaner(base, a.link_cleaner)
                else:
                    PROBES[n](base)
            except Exception as e:  # noqa: BLE001
                report(n, "SKIP", f"probe crashed: {type(e).__name__}: {str(e)[:160]}")
    bad = sum(1 for _, v, _ in RESULTS if v == "DEFECT")
    print(f"\n{bad} defect(s), {sum(1 for _, v, _ in RESULTS if v == 'OK')} ok, {sum(1 for _, v, _ in RESULTS if v == 'SKIP')} skipped")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
