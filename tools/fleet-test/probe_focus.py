"""Probes for the two focus extensions (store audit 2026-12, agent "focus"):

  neurodivergent/lovespark-focus  "Pomodoro Timer & Site Blocker - LoveSpark" (key: pomodoro)
  neurodivergent/focus-blossom    "Focus Blossom: Site Blocker & Digital Detox" (key: blossom)

Each probe reproduces one finding of docs/store-audit-2026-12/findings/<folder>.md (named
in its docstring). Same convention as probes.py:
    DEFECT  the defect is there (exit code 1 overall)
    OK      it is not
    SKIP    it could not be decided, with the reason

Timers are never waited out in real minutes: the Pomodoro probes set a focus length of a
few seconds (unpacked extensions are not held to Chrome's 30 s alarm minimum), and the
Focus Blossom friction timer is driven with Playwright's clock on the page while the
service worker's own record is moved back in chrome.storage.session.

Web pages are fixtures answered by Playwright at made-up hosts (start.test, x.com,
x.comcast.test ...); nothing goes to the network.

Usage:  python probe_focus.py [name ...] [--use KEY=DIR ...]
        KEY is pomodoro or blossom; DIR is another build of that extension, e.g. the
        unmodified code from `git archive HEAD <folder> | tar -x -C <dir>`.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import sys
import tempfile
from contextlib import contextmanager
from pathlib import Path

from playwright.sync_api import sync_playwright

from common import REPO, extension_id

RESULTS: list[tuple[str, str, str]] = []
OVERRIDE: dict[str, Path] = {}
FOLDERS = {
    "pomodoro": "neurodivergent/lovespark-focus",
    "blossom": "neurodivergent/focus-blossom",
}


def ext_dir(key: str) -> Path:
    return OVERRIDE.get(key, REPO / FOLDERS[key])


def report(name: str, verdict: str, detail: str):
    RESULTS.append((name, verdict, detail))
    print(f"{verdict:7s} {name}: {detail}", flush=True)


@contextmanager
def browser(ext: Path, tz: str | None = None, bfcache_hosts: list[str] | None = None):
    """common.browser, plus an optional time zone for the whole browser (service worker
    included), which Playwright's per-page timezone_id does not reach.

    bfcache_hosts: Playwright starts Chromium with the back/forward cache switched off
    (--disable-back-forward-cache), so a probe about a page restored by Back cannot fail
    in the default browser. With this list the flag is left out and the named hosts
    resolve to 127.0.0.1, to be served by a real local server (a routed page is not
    cached either)."""
    with tempfile.TemporaryDirectory(prefix="ls-focus-") as profile, sync_playwright() as pw:
        env = dict(os.environ)
        if tz:
            env["TZ"] = tz
        args = ["--no-first-run", "--no-default-browser-check", "--mute-audio",
                f"--disable-extensions-except={ext}", f"--load-extension={ext}"]
        extra = {}
        if bfcache_hosts:
            args.append("--host-resolver-rules=" + ", ".join(f"MAP {h} 127.0.0.1" for h in bfcache_hosts))
            extra["ignore_default_args"] = ["--disable-back-forward-cache"]
        ctx = pw.chromium.launch_persistent_context(
            profile, channel="chromium", headless=True, env=env, args=args,
            viewport={"width": 1280, "height": 800}, **extra,
        )
        try:
            yield ctx
        finally:
            ctx.close()


PAGE = """<!doctype html><html><head><title>{t}</title></head><body>
<h1>{t}</h1><a id="go" href="{href}">go</a></body></html>"""


def serve_hosts(ctx, hosts: list[str]):
    """Answer every http(s) request to these made-up hosts with a small page."""
    for h in hosts:
        for scheme in ("http", "https"):
            ctx.route(f"{scheme}://{h}/**", lambda route, h=h: route.fulfill(
                status=200, content_type="text/html; charset=utf-8",
                body=PAGE.format(t=h, href="#")))


def ext_page(ctx, ext_id: str, path: str = "popup.html", **kw):
    page = ctx.new_page(**kw) if kw else ctx.new_page()
    page.goto(f"chrome-extension://{ext_id}/{path}", wait_until="load")
    return page


def poll(page, js: str, timeout_ms: int, every_ms: int = 50):
    """Evaluate an (async) expression in the page until it returns something truthy; the
    value, or None at the timeout. (wait_for_function did not wait for async predicates.)"""
    import time
    end = time.time() + timeout_ms / 1000
    while time.time() < end:
        v = page.evaluate(js)
        if v:
            return v
        page.wait_for_timeout(every_ms)
    return None


def landed_on_block(page) -> bool:
    return page.url.startswith("chrome-extension://") and "blocked.html" in page.url


def try_goto(page, url: str):
    try:
        page.goto(url, wait_until="load", timeout=8000)
    except Exception:  # noqa: BLE001  (a redirect to the block page can abort the original load)
        page.wait_for_load_state("load")


# ─── Pomodoro Timer & Site Blocker ───────────────────────────────────────────

def _pomo_start(page, settings: dict):
    page.evaluate("s => chrome.runtime.sendMessage({action: 'UPDATE_SETTINGS', settings: s})", settings)
    page.evaluate("() => chrome.runtime.sendMessage({action: 'START'})")


def _pomo_state(page, *keys):
    return page.evaluate("k => chrome.storage.local.get(k)", list(keys))


def probe_pomo_state_alarm():
    """Task A1 / findings P1-3: a 5-second 'stateSave' alarm keeps waking the worker and
    rewriting storage while a session runs. The running state needs only endTime."""
    name = "pomodoro: no short wake-up alarm while a session runs"
    with browser(ext_dir("pomodoro")) as ctx:
        ext_id = extension_id(ctx, 8)
        if not ext_id:
            return report(name, "SKIP", "service worker did not start")
        page = ext_page(ctx, ext_id)
        _pomo_start(page, {"siteBlockingEnabled": False, "focusDuration": 25})
        alarms = page.evaluate("() => chrome.alarms.getAll()")
    short = [a for a in alarms if a.get("periodInMinutes") and a["periodInMinutes"] < 0.5]
    names = sorted(a["name"] for a in alarms)
    if short:
        report(name, "DEFECT", f"alarms {names}; under 30 s period: {[(a['name'], round(a['periodInMinutes']*60, 1)) for a in short]} s")
    else:
        report(name, "OK", f"alarms while running: {names}; none with a period under 30 s")


def probe_pomo_worker_sleep():
    """Task A1: the timer must stay correct when the service worker is stopped mid-session:
    the remaining time comes from the stored end time and the session still completes, once,
    when its alarm fires with the worker asleep. After it, no alarm of the finished session
    may keep waking the worker (1.1.46 left 'stateSave', every 5 s, and 'badgeTick')."""
    name = "pomodoro: session survives a stopped worker, then its alarms stop"
    with browser(ext_dir("pomodoro")) as ctx:
        ext_id = extension_id(ctx, 8)
        if not ext_id:
            return report(name, "SKIP", "service worker did not start")
        page = ext_page(ctx, ext_id)
        _pomo_start(page, {"siteBlockingEnabled": False, "focusDuration": 0.1,  # 6 s
                           "autoStartBreaks": False})
        cdp = ctx.new_cdp_session(page)
        cdp.send("ServiceWorker.enable")
        cdp.send("ServiceWorker.stopAllWorkers")
        st = {}
        for _ in range(40):  # poll storage every 0.5 s, at most 20 s
            page.wait_for_timeout(500)
            st = _pomo_state(page, "timerState", "totalSessionsCompleted", "sessionType")
            if st.get("timerState") == "idle":
                break
        page.wait_for_timeout(1000)  # a second completion would land here
        st = _pomo_state(page, "timerState", "totalSessionsCompleted", "sessionType")
        alarms = sorted(a["name"] for a in page.evaluate("() => chrome.alarms.getAll()"))
    left = [a for a in alarms if a in ("stateSave", "badgeTick", "sessionEnd")]
    if st.get("timerState") != "idle" or st.get("totalSessionsCompleted") != 1:
        report(name, "DEFECT", f"session did not complete exactly once after the worker was stopped ({st})")
    elif left:
        report(name, "DEFECT", f"completed once ({st}), but alarms still scheduled after the session: {left}")
    else:
        report(name, "OK", f"completed once after the worker was stopped ({st}); alarms left: {alarms or 'none'}")


def probe_pomo_local_day():
    """Findings P1-12: the daily counters reset on the UTC date (toISOString), not the
    local date. The browser runs in a zone where today's local date differs from UTC."""
    name = "pomodoro: daily reset uses the local date"
    utc = dt.datetime.now(dt.timezone.utc)
    tz, off = ("Pacific/Kiritimati", 14) if utc.hour >= 12 else ("Etc/GMT+12", -12)
    local = (utc + dt.timedelta(hours=off)).date().isoformat()
    if local == utc.date().isoformat():
        return report(name, "SKIP", f"local and UTC dates agree right now ({local})")
    with browser(ext_dir("pomodoro"), tz=tz) as ctx:
        ext_id = extension_id(ctx, 8)
        if not ext_id:
            return report(name, "SKIP", "service worker did not start")
        page = ext_page(ctx, ext_id)
        poll(page, "async () => !!(await chrome.storage.local.get('lastResetDate')).lastResetDate", 5000)
        stored = _pomo_state(page, "lastResetDate")["lastResetDate"]
        page_local = page.evaluate("() => new Date().toLocaleDateString('en-CA')")
    if stored == local:
        report(name, "OK", f"TZ {tz}: lastResetDate {stored} = local date (UTC date {utc.date()})")
    else:
        report(name, "DEFECT", f"TZ {tz}: lastResetDate {stored}, local date {local} (page says {page_local}), UTC {utc.date()}")


def probe_pomo_blocking_off():
    """Findings P1-5: switching site blocking off (or emptying the list) during a focus
    session leaves the old rules active until the session ends."""
    name = "pomodoro: turning blocking off mid-session lifts the block"
    with browser(ext_dir("pomodoro")) as ctx:
        ext_id = extension_id(ctx, 8)
        if not ext_id:
            return report(name, "SKIP", "service worker did not start")
        serve_hosts(ctx, ["example.com"])
        page = ext_page(ctx, ext_id)
        _pomo_start(page, {"siteBlockingEnabled": True, "blockedSites": ["example.com"], "focusDuration": 25})
        n_on = len(page.evaluate("() => chrome.declarativeNetRequest.getDynamicRules()"))
        page.evaluate("() => chrome.runtime.sendMessage({action: 'UPDATE_SETTINGS', settings: {siteBlockingEnabled: false}})")
        n_off = len(page.evaluate("() => chrome.declarativeNetRequest.getDynamicRules()"))
        tab = ctx.new_page()
        try_goto(tab, "https://example.com/")
        blocked = landed_on_block(tab)
    if n_on == 0:
        report(name, "SKIP", "no rule was added when the session started")
    elif n_off or blocked:
        report(name, "DEFECT", f"rules on: {n_on}, after switching off: {n_off}; example.com {'still blocked' if blocked else 'loads'}")
    else:
        report(name, "OK", f"rules on: {n_on}, after switching off: 0; example.com loads")


def probe_pomo_lookalike():
    """Findings P1-7: urlFilter '||x.com' has no end anchor, so it also blocks
    x.comcast.test and the like. Blocking x.com itself (and its subdomains) must stay."""
    name = "pomodoro: blocking x.com leaves lookalike hosts alone"
    with browser(ext_dir("pomodoro")) as ctx:
        ext_id = extension_id(ctx, 8)
        if not ext_id:
            return report(name, "SKIP", "service worker did not start")
        hosts = ["x.com", "m.x.com", "x.comcast.test", "x.com.example.test"]
        serve_hosts(ctx, hosts)
        page = ext_page(ctx, ext_id)
        _pomo_start(page, {"siteBlockingEnabled": True, "blockedSites": ["x.com"], "focusDuration": 25})
        res = {}
        for h in hosts:
            tab = ctx.new_page()
            try_goto(tab, f"https://{h}/")
            res[h] = landed_on_block(tab)
            tab.close()
    if not (res["x.com"] and res["m.x.com"]):
        report(name, "DEFECT", f"x.com itself not blocked: {res}")
    elif res["x.comcast.test"] or res["x.com.example.test"]:
        report(name, "DEFECT", f"lookalike hosts blocked: {res}")
    else:
        report(name, "OK", f"blocked: {res}")


def probe_pomo_link_block():
    """Findings P0-2 (NEEDS-RUN there): a link on a web page to a blocked site. The rule
    redirects to blocked.html, which 1.1.46 does not declare web-accessible, so Chrome
    refuses the web-initiated redirect and shows its own ERR_BLOCKED_BY_CLIENT page."""
    name = "pomodoro: a link to a blocked site shows the block page"
    start = """<!doctype html><title>start</title><a id="go" href="https://example.com/">link</a>"""
    with browser(ext_dir("pomodoro")) as ctx:
        ext_id = extension_id(ctx, 8)
        if not ext_id:
            return report(name, "SKIP", "service worker did not start")
        ctx.route("http://start.test/**", lambda r: r.fulfill(status=200, content_type="text/html", body=start))
        serve_hosts(ctx, ["example.com"])
        page = ext_page(ctx, ext_id)
        _pomo_start(page, {"siteBlockingEnabled": True, "blockedSites": ["example.com"], "focusDuration": 25})
        tab = ctx.new_page()
        failed: list[str] = []
        tab.on("requestfailed", lambda r: failed.append(f"{r.url} {r.failure}"))
        tab.goto("http://start.test/", wait_until="load")
        tab.click("#go")
        try:
            tab.wait_for_url("**/blocked.html*", timeout=5000)
        except Exception:  # noqa: BLE001
            pass
        url = tab.url
    if "blocked.html" in url:
        report(name, "OK", f"link click landed on {url.split('/')[-1]}")
    else:
        report(name, "DEFECT", f"link click landed on {url} ({'; '.join(failed) or 'no failed request'})")


def probe_pomo_open_tab():
    """Same root cause as blossom-open-tab (2026-12-05): the network rule acts on new
    page requests, so a blocked site already open in a tab when a focus session starts
    stays usable until it is reloaded."""
    name = "pomodoro: starting a session also blocks the tab already open on a blocked site"
    with browser(ext_dir("pomodoro")) as ctx:
        ext_id = extension_id(ctx, 8)
        if not ext_id:
            return report(name, "SKIP", "service worker did not start")
        serve_hosts(ctx, ["example.com", "other.test"])
        tabs = {}
        for h in ("example.com", "other.test"):
            tabs[h] = ctx.new_page()
            try_goto(tabs[h], f"https://{h}/page")
        page = ext_page(ctx, ext_id)
        _pomo_start(page, {"siteBlockingEnabled": True, "blockedSites": ["example.com"], "focusDuration": 25})
        res = {h: _wait_block(t, 3000 if h != "other.test" else 500) for h, t in tabs.items()}
        urls = {h: t.url[:60] for h, t in tabs.items()}
    if res["other.test"]:
        report(name, "DEFECT", f"a tab on another site was sent to the block page: {urls}")
    elif not res["example.com"]:
        report(name, "DEFECT", f"3 s after the session started, the open tab is still on the blocked site: {urls}")
    else:
        report(name, "OK", f"the open tab on example.com moved to the block page; other.test left alone")


def probe_pomo_go_back():
    """Task A1 / findings P1-8: the blocked page's "Go Back" button. 1.1.46 added a click
    listener (the inline onclick was dead under the CSP); this runs it. With a page before
    it must go back to that page. A blocked site opened in a new tab has no page before it
    (history.length 1); there the button must not be dead (the tab closes)."""
    name = "pomodoro: blocked page Go Back works"
    with browser(ext_dir("pomodoro")) as ctx:
        ext_id = extension_id(ctx, 8)
        if not ext_id:
            return report(name, "SKIP", "service worker did not start")
        serve_hosts(ctx, ["start.test", "example.com"])
        page = ext_page(ctx, ext_id)
        _pomo_start(page, {"siteBlockingEnabled": True, "blockedSites": ["example.com"], "focusDuration": 25})
        errors: list[str] = []
        tab = ctx.new_page()
        tab.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
        tab.goto("http://start.test/", wait_until="load")
        try_goto(tab, "https://example.com/")
        if not landed_on_block(tab):
            return report(name, "SKIP", f"example.com did not land on the block page ({tab.url})")
        tab.click("#go-back")
        try:
            tab.wait_for_url("http://start.test/**", timeout=4000)
        except Exception:  # noqa: BLE001
            pass
        back = tab.url
        # a new tab whose first page is the blocked site (as from a bookmark in a new tab)
        with ctx.expect_page(timeout=5000) as info:
            page.evaluate("() => chrome.tabs.create({url: 'https://example.com/'})")
        fresh = info.value
        try:
            fresh.wait_for_url("**/blocked.html*", timeout=8000)
        except Exception:  # noqa: BLE001
            pass
        on_block = landed_on_block(fresh)
        hist = fresh.evaluate("() => history.length") if on_block else None
        closed = False
        if on_block:
            fresh.click("#go-back")
            try:
                fresh.wait_for_event("close", timeout=3000)
                closed = True
            except Exception:  # noqa: BLE001
                closed = fresh.is_closed()
        fresh_url = None if closed else fresh.url
    csp = [e for e in errors if "Content Security Policy" in e]
    if not back.startswith("http://start.test/"):
        report(name, "DEFECT", f"Go Back left the tab at {back} (CSP errors: {csp})")
    elif not on_block:
        report(name, "SKIP", f"the new tab did not land on the block page ({fresh_url})")
    elif not closed:
        report(name, "DEFECT", f"with a page before: back to {back}; new tab (history {hist}): Go Back did nothing (still at {fresh_url.split('/')[-1]})")
    else:
        report(name, "OK", f"with a page before: back to {back}; new tab (history {hist}): Go Back closed the tab; CSP errors: {csp or 'none'}")


def probe_pomo_badge_messages():
    """Findings P1-4: every open tab's content script (and the popup, every second) sends
    UPDATE_BADGE to the service worker, waking it for a badge that shows whole minutes and
    is already kept by the worker's own once-a-minute alarm."""
    name = "pomodoro: open tabs do not message the worker for the badge"
    with browser(ext_dir("pomodoro")) as ctx:
        ext_id = extension_id(ctx, 8)
        if not ext_id:
            return report(name, "SKIP", "service worker did not start")
        hosts = [f"t{i}.test" for i in range(5)]
        serve_hosts(ctx, hosts)
        tabs = []
        for h in hosts:
            t = ctx.new_page()
            t.goto(f"https://{h}/", wait_until="load")
            tabs.append(t)
        sw = next(w for w in ctx.service_workers if w.url.startswith("chrome-extension://"))
        sw.evaluate("""() => { self.__badgeMsgs = 0;
            chrome.runtime.onMessage.addListener(m => { if (m && m.action === 'UPDATE_BADGE') self.__badgeMsgs++; }); }""")
        page = ext_page(ctx, ext_id)
        _pomo_start(page, {"siteBlockingEnabled": False, "focusDuration": 25})
        page.close()
        tabs[0].wait_for_function("() => true")  # let the storage change reach the tabs
        tabs[0].wait_for_timeout(2500)
        n = sw.evaluate("() => self.__badgeMsgs")
        overlay = tabs[0].evaluate("() => !!document.querySelector('#lovespark-focus-overlay, [id^=lovespark]')")
    if n:
        report(name, "DEFECT", f"{n} UPDATE_BADGE messages from 5 tabs in 2.5 s")
    else:
        report(name, "OK", f"0 UPDATE_BADGE messages from 5 tabs in 2.5 s (overlay host in tab: {overlay})")


def probe_pomo_auto_start():
    """Findings P1-11: the 'autoStart' alarm starts the next session even when Joona has
    pressed Reset in the meantime. The probe waits until the alarm is pending, resets, and
    looks after the time the alarm was due."""
    name = "pomodoro: auto-start respects a reset"
    with browser(ext_dir("pomodoro")) as ctx:
        ext_id = extension_id(ctx, 8)
        if not ext_id:
            return report(name, "SKIP", "service worker did not start")
        page = ext_page(ctx, ext_id)
        _pomo_start(page, {"siteBlockingEnabled": False, "focusDuration": 0.05,  # 3 s
                           "autoStartBreaks": True})
        due = poll(page, """async () => { const a = (await chrome.alarms.getAll()).find(x => x.name === 'autoStart');
                    return a ? a.scheduledTime : false; }""", 15000)
        if not due:
            return report(name, "SKIP", "no autoStart alarm was scheduled after the session")
        before = _pomo_state(page, "timerState", "sessionType")
        page.evaluate("() => chrome.runtime.sendMessage({action: 'RESET'})")
        now = page.evaluate("() => Date.now()")
        if before.get("timerState") != "idle" or now >= due:
            return report(name, "SKIP", f"the alarm fired before Reset could be sent ({before})")
        page.wait_for_timeout(int(due - now) + 2000)
        st = _pomo_state(page, "timerState", "sessionType")
        left = [x["name"] for x in page.evaluate("() => chrome.alarms.getAll()")]
    if st.get("timerState") == "running":
        report(name, "DEFECT", f"Reset {round((due - now) / 1000, 1)} s before the auto-start was due; it started anyway ({st})")
    else:
        report(name, "OK", f"Reset {round((due - now) / 1000, 1)} s before the auto-start was due; timer stayed {st['timerState']} ({st['sessionType']} ready); alarms {left}")


def probe_pomo_blocked_mascot():
    """Sweep note: the blocked page has no Sparky mascot."""
    name = "pomodoro: blocked page shows Sparky"
    with browser(ext_dir("pomodoro")) as ctx:
        ext_id = extension_id(ctx, 8)
        if not ext_id:
            return report(name, "SKIP", "service worker did not start")
        page = ext_page(ctx, ext_id, "blocked.html")
        imgs = page.evaluate("""() => [...document.images].map(i => ({src: i.getAttribute('src'), alt: i.alt,
            ok: i.complete && i.naturalWidth > 0}))""")
    sparky = [i for i in imgs if "mascot" in (i["src"] or "") and i["ok"] and "Sparky" in i["alt"]]
    if sparky:
        report(name, "OK", f"mascot shown, alt \"{sparky[0]['alt']}\"")
    else:
        report(name, "DEFECT", f"no loaded Sparky image with alt text ({imgs})")


def probe_pomo_popup_height():
    """Sweep note: popup content was 698 px tall; a popup must stay within about 520 px
    and scroll its body instead."""
    name = "pomodoro: popup within 520 px, body scrolls"
    with browser(ext_dir("pomodoro")) as ctx:
        ext_id = extension_id(ctx, 8)
        if not ext_id:
            return report(name, "SKIP", "service worker did not start")
        page = ctx.new_page()
        page.set_viewport_size({"width": 360, "height": 600})
        page.goto(f"chrome-extension://{ext_id}/popup.html", wait_until="load")
        page.wait_for_timeout(400)
        m = page.evaluate("""() => { const d = document.documentElement, b = document.body;
            return {doc: Math.round(d.getBoundingClientRect().height), scroll: d.scrollHeight,
                    bodyScroll: b.scrollHeight, bodyClient: b.clientHeight, overflowY: getComputedStyle(b).overflowY}; }""")
    # An extension popup takes the height of its document box (up to 600 px).
    if m["doc"] > 530 or m["bodyScroll"] > m["bodyClient"] + 1 and m["overflowY"] not in ("auto", "scroll"):
        report(name, "DEFECT", f"popup document is {m['doc']} px tall ({m})")
    else:
        report(name, "OK", f"popup document {m['doc']} px; body {m['bodyClient']} px showing {m['bodyScroll']} px, overflow-y {m['overflowY']}")


# ─── Focus Blossom ───────────────────────────────────────────────────────────

def _bl_setup(ctx, ext_id, domains, friction="high"):
    page = ext_page(ctx, ext_id)
    for d in domains:
        page.evaluate("d => chrome.runtime.sendMessage({type: 'blockSite', domain: d})", d)
    page.evaluate("""f => chrome.storage.local.get('settings').then(({settings}) =>
        chrome.storage.local.set({settings: {...(settings || {}), unblockFriction: f}}))""", friction)
    return page


def _bl_gardens(page):
    return page.evaluate("() => chrome.storage.local.get('gardens').then(d => d.gardens || {})")


def probe_blossom_popup_unblock():
    """Findings P1-1: the popup's Unblock button needs one confirm() even on "high"
    friction (30 s wait plus typing the domain); the friction lived only in the page."""
    name = "focus-blossom: popup Unblock goes through the friction"
    with browser(ext_dir("blossom")) as ctx:
        ext_id = extension_id(ctx, 8)
        if not ext_id:
            return report(name, "SKIP", "service worker did not start")
        page = _bl_setup(ctx, ext_id, ["reddit.com"], "high")
        page.reload(wait_until="load")
        page.on("dialog", lambda d: d.accept())
        page.click(".garden-card")
        btn = page.locator("button[data-action=unblock]")
        if not btn.count():
            return report(name, "SKIP", "no Unblock button in the expanded card")
        btn.click()
        check = ctx.new_page()  # the popup may close itself after opening the friction page
        check.wait_for_timeout(800)
        check.goto(f"chrome-extension://{ext_id}/settings.html", wait_until="load")
        gardens = _bl_gardens(check)
        opened = next((p.url for p in ctx.pages if "blocked.html" in p.url), None)
    blocked = gardens.get("reddit.com", {}).get("isBlocked")
    if not blocked:
        report(name, "DEFECT", "one confirm() in the popup unblocked reddit.com on high friction")
    else:
        report(name, "OK", f"reddit.com still blocked; Unblock opened {opened and opened.split('/')[-1]}")


def probe_blossom_popup_remove():
    """Findings P1-1: Remove on a blocked garden deletes the garden and its rule after one
    confirm(), another way round the friction."""
    name = "focus-blossom: Remove cannot lift a block"
    with browser(ext_dir("blossom")) as ctx:
        ext_id = extension_id(ctx, 8)
        if not ext_id:
            return report(name, "SKIP", "service worker did not start")
        page = _bl_setup(ctx, ext_id, ["reddit.com"], "high")
        page.reload(wait_until="load")
        page.on("dialog", lambda d: d.accept())
        page.click(".garden-card")
        shown = page.locator("button[data-action=remove]").count()
        if shown:
            page.click("button[data-action=remove]")
            page.wait_for_timeout(500)
        # the service worker must refuse it too, whatever the page asks
        resp = page.evaluate("() => chrome.runtime.sendMessage({type: 'removeSite', domain: 'reddit.com'})")
        gardens = _bl_gardens(page)
        rules = page.evaluate("() => chrome.declarativeNetRequest.getDynamicRules()")
    g = gardens.get("reddit.com")
    if not g or not g.get("isBlocked") or not rules:
        report(name, "DEFECT", f"blocked garden removed (button shown: {bool(shown)}, garden: {bool(g)}, rules: {len(rules)})")
    else:
        report(name, "OK", f"garden kept and blocked, {len(rules)} rule(s); Remove button shown: {bool(shown)}; worker said {resp}")


def probe_blossom_friction_lower():
    """Findings P1-1: lowering friction from "high" to "low" in settings takes one click
    and applies at once, so the next unblock has no friction."""
    name = "focus-blossom: lowering friction does not apply at once"
    with browser(ext_dir("blossom")) as ctx:
        ext_id = extension_id(ctx, 8)
        if not ext_id:
            return report(name, "SKIP", "service worker did not start")
        _bl_setup(ctx, ext_id, ["reddit.com"], "high")
        s = ext_page(ctx, ext_id, "settings.html")
        s.select_option("#frictionLevel", "low")
        s.wait_for_timeout(500)
        eff = s.evaluate("() => chrome.runtime.sendMessage({type: 'getSettings'})")["settings"]
        shown = s.evaluate("() => document.getElementById('frictionLevel').value")
        # raising it again must apply at once
        s.select_option("#frictionLevel", "high")
        s.wait_for_timeout(300)
        eff2 = s.evaluate("() => chrome.runtime.sendMessage({type: 'getSettings'})")["settings"]
    if eff.get("unblockFriction") != "high":
        report(name, "DEFECT", f"friction is {eff.get('unblockFriction')} right after choosing low")
    elif eff2.get("unblockFriction") != "high" or eff2.get("pendingFriction"):
        report(name, "DEFECT", f"raising back to high did not cancel the pending change ({eff2})")
    else:
        report(name, "OK", f"after choosing low: still high, pending {eff.get('pendingFriction')}; select shows {shown}")


def probe_blossom_import():
    """Findings P1-1 / P1-4: settings import wrote the file's keys straight to storage,
    so a backup could unblock a garden or set friction to "low"; invalid domain keys were
    taken as they are (an empty key becomes a rule that blocks every page)."""
    name = "focus-blossom: import cannot lift a block or add a bad rule"
    with browser(ext_dir("blossom")) as ctx:
        ext_id = extension_id(ctx, 8)
        if not ext_id:
            return report(name, "SKIP", "service worker did not start")
        _bl_setup(ctx, ext_id, ["reddit.com"], "high")
        s = ext_page(ctx, ext_id, "settings.html")
        s.on("dialog", lambda d: d.accept())
        backup = {
            "gardens": {
                "reddit.com": {"domain": "reddit.com", "isBlocked": False, "totalBlockedMs": 0,
                               "lastGrowthTick": "2026-12-01T00:00:00.000Z", "growthStage": 0, "flowerType": 1},
                "": {"domain": "", "isBlocked": True, "totalBlockedMs": 0,
                     "lastGrowthTick": "2026-12-01T00:00:00.000Z", "growthStage": 0, "flowerType": 0},
                "news.test": {"domain": "news.test", "isBlocked": True, "totalBlockedMs": 3600000,
                              "lastGrowthTick": "2026-12-01T00:00:00.000Z", "growthStage": 1, "flowerType": 2},
            },
            "settings": {"unblockFriction": "low", "showAffirmations": True},
        }
        tmp = Path(tempfile.mkdtemp(prefix="ls-focus-imp-")) / "backup.json"
        tmp.write_text(json.dumps(backup))
        s.set_input_files("#importFile", str(tmp))
        s.wait_for_timeout(800)
        gardens = _bl_gardens(s)
        eff = s.evaluate("() => chrome.runtime.sendMessage({type: 'getSettings'})")["settings"]
        rules = s.evaluate("() => chrome.declarativeNetRequest.getDynamicRules()")
    problems = []
    if not gardens.get("reddit.com", {}).get("isBlocked"):
        problems.append("reddit.com unblocked by the import")
    if eff.get("unblockFriction") != "high":
        problems.append(f"friction now {eff.get('unblockFriction')}")
    if "" in gardens:
        problems.append("empty domain key stored")
    if not gardens.get("news.test", {}).get("isBlocked"):
        problems.append("valid imported block news.test missing")
    if problems:
        report(name, "DEFECT", "; ".join(problems) + f" (rules: {len(rules)})")
    else:
        report(name, "OK", f"reddit.com still blocked, friction high, bad key dropped, news.test imported ({len(rules)} rules)")


def probe_blossom_double_confirm():
    """Findings P1-2: each opening of the friction overlay adds another Confirm listener,
    so Cancel, reopen, Confirm sends two unblocks and the garden loses 75%, not 50%."""
    name = "focus-blossom: reopened friction dialog unblocks once"
    with browser(ext_dir("blossom")) as ctx:
        ext_id = extension_id(ctx, 8)
        if not ext_id:
            return report(name, "SKIP", "service worker did not start")
        serve_hosts(ctx, ["reddit.com"])
        page = _bl_setup(ctx, ext_id, ["reddit.com"], "low")
        page.evaluate("""() => chrome.storage.local.get('gardens').then(({gardens}) => {
            gardens['reddit.com'].totalBlockedMs = 8 * 3600000;
            gardens['reddit.com'].lastGrowthTick = new Date().toISOString();
            return chrome.storage.local.set({gardens}); })""")
        # count the unblock requests reaching the worker (two read-modify-writes racing in
        # the worker can hide the double decay, so the request count is the reliable signal)
        sw = next(w for w in ctx.service_workers if w.url.startswith("chrome-extension://"))
        sw.evaluate("""() => { self.__unblocks = 0;
            chrome.runtime.onMessage.addListener(m => { if (m && m.type === 'unblockSite') self.__unblocks++; }); }""")
        b = ctx.new_page()
        b.goto(f"chrome-extension://{ext_id}/blocked.html?domain=reddit.com", wait_until="load")
        b.wait_for_selector("#unblockLink", state="visible")
        b.click("#unblockLink")
        b.click("#frictionCancel")
        b.click("#unblockLink")
        b.click("#frictionConfirm")
        try:
            b.wait_for_url("https://reddit.com/**", timeout=5000)
        except Exception:  # noqa: BLE001  (a second handler's navigation aborts the first)
            pass
        page.wait_for_timeout(500)
        gardens = _bl_gardens(page)
        stats = page.evaluate("() => chrome.storage.local.get('stats').then(d => d.stats)")
        n_sent = sw.evaluate("() => self.__unblocks")
    ms = gardens["reddit.com"]["totalBlockedMs"]
    frac = ms / (8 * 3600000)
    n = n_sent
    if n != 1 or stats.get("totalGardensDestroyed", 0) != 1 or frac < 0.45:
        report(name, "DEFECT", f"one Confirm click sent {n} unblock requests; garden kept {frac:.0%}, destroyed counted {stats.get('totalGardensDestroyed')}")
    else:
        report(name, "OK", f"one Confirm click sent 1 unblock request; garden kept {frac:.0%}, destroyed counted once")


def probe_blossom_high_legit():
    """Guard for the fix of P1-1: a real high-friction unblock (wait 30 s, type the domain)
    still works. The page timer runs on Playwright's clock; the worker's record of when the
    dialog opened is moved back 31 s in chrome.storage.session."""
    name = "focus-blossom: a finished high-friction unblock still works"
    with browser(ext_dir("blossom")) as ctx:
        ext_id = extension_id(ctx, 8)
        if not ext_id:
            return report(name, "SKIP", "service worker did not start")
        serve_hosts(ctx, ["reddit.com"])
        page = _bl_setup(ctx, ext_id, ["reddit.com"], "high")
        b = ctx.new_page()
        b.clock.install()
        b.goto(f"chrome-extension://{ext_id}/blocked.html?domain=reddit.com", wait_until="load")
        b.wait_for_selector("#unblockLink", state="visible")
        b.click("#unblockLink")
        b.wait_for_timeout(300)
        early = not b.is_disabled("#frictionConfirm")
        b.evaluate("""() => chrome.storage.session.get(null).then(all => {
            for (const [k, v] of Object.entries(all)) if (v && typeof v === 'object' && v.startedAt) v.startedAt -= 31000;
            return chrome.storage.session.set(all); })""")
        b.clock.run_for(31000)
        b.fill("#frictionInput", "reddit.com")
        enabled = not b.is_disabled("#frictionConfirm")
        if enabled:
            b.click("#frictionConfirm")
            try:
                b.wait_for_url("https://reddit.com/**", timeout=5000)
            except Exception:  # noqa: BLE001
                pass
        gardens = _bl_gardens(page)
    blocked = gardens["reddit.com"]["isBlocked"]
    if early:
        report(name, "DEFECT", "Confirm was enabled before the wait")
    elif not enabled or blocked:
        report(name, "DEFECT", f"after the wait and typing: confirm enabled {enabled}, still blocked {blocked}")
    else:
        report(name, "OK", "Confirm stayed disabled until 30 s and the typed domain; then reddit.com was unblocked")


def probe_blossom_worker_refuses():
    """Findings P1-1, at its source: an unblock request straight to the service worker
    (what the popup sent) is refused while the friction has not been gone through."""
    name = "focus-blossom: worker refuses an unblock without friction"
    with browser(ext_dir("blossom")) as ctx:
        ext_id = extension_id(ctx, 8)
        if not ext_id:
            return report(name, "SKIP", "service worker did not start")
        page = _bl_setup(ctx, ext_id, ["reddit.com"], "medium")
        resp = page.evaluate("() => chrome.runtime.sendMessage({type: 'unblockSite', domain: 'reddit.com'})")
        gardens = _bl_gardens(page)
        rules = page.evaluate("() => chrome.declarativeNetRequest.getDynamicRules()")
    if not gardens["reddit.com"]["isBlocked"] or not rules:
        report(name, "DEFECT", f"unblocked on request (reply {resp}, rules left {len(rules)})")
    else:
        report(name, "OK", f"refused: {resp}; garden blocked, {len(rules)} rule(s)")


def probe_blossom_lookalike():
    """Findings P1-3: urlFilter '||x.com' without an end anchor also blocks x.comcast.test."""
    name = "focus-blossom: blocking x.com leaves lookalike hosts alone"
    with browser(ext_dir("blossom")) as ctx:
        ext_id = extension_id(ctx, 8)
        if not ext_id:
            return report(name, "SKIP", "service worker did not start")
        hosts = ["x.com", "m.x.com", "x.comcast.test", "x.com.example.test"]
        serve_hosts(ctx, hosts)
        _bl_setup(ctx, ext_id, ["x.com"], "high")
        res = {}
        for h in hosts:
            tab = ctx.new_page()
            try_goto(tab, f"https://{h}/")
            res[h] = landed_on_block(tab)
            tab.close()
    if not (res["x.com"] and res["m.x.com"]):
        report(name, "DEFECT", f"x.com itself not blocked: {res}")
    elif res["x.comcast.test"] or res["x.com.example.test"]:
        report(name, "DEFECT", f"lookalike hosts blocked: {res}")
    else:
        report(name, "OK", f"blocked: {res}")


def _wait_block(tab, timeout_ms: int = 3000) -> bool:
    import time
    end = time.time() + timeout_ms / 1000
    while time.time() < end:
        if landed_on_block(tab):
            return True
        tab.wait_for_timeout(100)
    return landed_on_block(tab)


def probe_blossom_open_tab():
    """Open pull request 13 (2026-11-03, never merged, not seen by the December audit):
    the network rule only fires on a new main-frame request, so a tab already open on a
    site stays usable after the site is blocked."""
    name = "focus-blossom: blocking a site also blocks the tab already open on it"
    with browser(ext_dir("blossom")) as ctx:
        ext_id = extension_id(ctx, 8)
        if not ext_id:
            return report(name, "SKIP", "service worker did not start")
        serve_hosts(ctx, ["news.test", "m.news.test", "other.test"])
        tabs = {}
        for h in ("news.test", "m.news.test", "other.test"):
            tabs[h] = ctx.new_page()
            try_goto(tabs[h], f"https://{h}/page")
        _bl_setup(ctx, ext_id, ["news.test"], "high").close()
        res = {h: _wait_block(t, 3000 if h != "other.test" else 500) for h, t in tabs.items()}
    if res["other.test"]:
        report(name, "DEFECT", f"a tab on another site was sent to the block page: {res}")
    elif not (res["news.test"] and res["m.news.test"]):
        report(name, "DEFECT", f"3 s after blocking news.test the open tabs are still on it (on the block page: {res})")
    else:
        report(name, "OK", f"open tabs on news.test and m.news.test moved to the block page; other.test left alone ({res})")


def probe_blossom_import_open_tab():
    """Same root cause as blossom-open-tab, another path: a backup import can add a garden
    that is blocked, and the network rule alone leaves a tab already open on it usable."""
    name = "focus-blossom: importing a blocked garden also blocks the tab already open on it"
    with browser(ext_dir("blossom")) as ctx:
        ext_id = extension_id(ctx, 8)
        if not ext_id:
            return report(name, "SKIP", "service worker did not start")
        serve_hosts(ctx, ["news.test", "other.test"])
        tabs = {}
        for h in ("news.test", "other.test"):
            tabs[h] = ctx.new_page()
            try_goto(tabs[h], f"https://{h}/page")
        s = ext_page(ctx, ext_id, "settings.html")
        r = s.evaluate("""() => chrome.runtime.sendMessage({type: 'importData', data: {gardens: {
            'news.test': {domain: 'news.test', isBlocked: true, totalBlockedMs: 0, growthStage: 0, flowerType: 1}}}})""")
        res = {h: _wait_block(t, 3000 if h != "other.test" else 500) for h, t in tabs.items()}
        s.close()
    if not (r or {}).get("ok"):
        report(name, "SKIP", f"the import was refused: {r}")
    elif res["other.test"]:
        report(name, "DEFECT", f"a tab on another site was sent to the block page: {res}")
    elif not res["news.test"]:
        report(name, "DEFECT", f"3 s after importing news.test as blocked, the open tab is still on it ({res})")
    else:
        report(name, "OK", f"the open tab on news.test moved to the block page; other.test left alone ({res})")


def probe_blossom_history_back():
    """Same pull request: a page kept in the back/forward cache comes back without a
    network request, so the network rule never sees it. Block the site while the tab is
    elsewhere, then press Back. Needs a browser with the back/forward cache on and pages
    from a real server (see browser()); the page records whether it really came from the
    cache, and the probe says SKIP when it did not."""
    import http.server
    import socketserver
    import threading
    name = "focus-blossom: Back to a cached page of a blocked site is blocked"

    class H(http.server.BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def do_GET(self):
            body = (b"<!doctype html><title>t</title><h1>page</h1><script>"
                    b"addEventListener('pageshow', e => { if (e.persisted) document.title = 'from-cache'; });"
                    b"</script>")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

    socketserver.TCPServer.allow_reuse_address = True
    with socketserver.ThreadingTCPServer(("127.0.0.1", 0), H) as srv:
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        port = srv.server_address[1]
        try:
            with browser(ext_dir("blossom"), bfcache_hosts=["news.test", "other.test", "control.test"]) as ctx:
                ext_id = extension_id(ctx, 8)
                if not ext_id:
                    return report(name, "SKIP", "service worker did not start")
                # Control: does this browser restore a page from the cache at all?
                ctl = ctx.new_page()
                try_goto(ctl, f"http://control.test:{port}/a")
                try_goto(ctl, f"http://other.test:{port}/")
                ctl.go_back(wait_until="commit", timeout=8000)
                ctl.wait_for_timeout(500)
                cache_works = ctl.title() == "from-cache"
                ctl.close()
                tab = ctx.new_page()
                try_goto(tab, f"http://news.test:{port}/article")
                try_goto(tab, f"http://other.test:{port}/")
                _bl_setup(ctx, ext_id, ["news.test"], "high").close()
                try:
                    tab.go_back(wait_until="commit", timeout=8000)
                except Exception:  # noqa: BLE001
                    pass
                blocked = _wait_block(tab, 3000)
                url = tab.url
        finally:
            srv.shutdown()
    if not cache_works:
        report(name, "SKIP", f"this browser did not restore the control page from the back/forward cache (Back on the blocked site: {'blocked' if blocked else url})")
    elif blocked:
        report(name, "OK", "Back landed on the block page (the browser restores pages from the back/forward cache: control page did)")
    else:
        report(name, "DEFECT", f"Back restored the blocked site and it stayed: {url}")


def probe_blossom_popup_height():
    """Sweep note: Focus Blossom's popup content was 816 px tall."""
    name = "focus-blossom: popup within 520 px, body scrolls"
    with browser(ext_dir("blossom")) as ctx:
        ext_id = extension_id(ctx, 8)
        if not ext_id:
            return report(name, "SKIP", "service worker did not start")
        _bl_setup(ctx, ext_id, ["reddit.com", "x.com", "tiktok.com", "news.test"], "high").close()
        page = ctx.new_page()
        page.set_viewport_size({"width": 360, "height": 600})
        page.goto(f"chrome-extension://{ext_id}/popup.html", wait_until="load")
        page.wait_for_timeout(500)
        m = page.evaluate("""() => { const d = document.documentElement, b = document.body;
            return {doc: Math.round(d.getBoundingClientRect().height), bodyScroll: b.scrollHeight,
                    bodyClient: b.clientHeight, overflowY: getComputedStyle(b).overflowY}; }""")
    # An extension popup takes the height of its document box (up to 600 px).
    if m["doc"] > 530:
        report(name, "DEFECT", f"popup document is {m['doc']} px tall with 5 gardens ({m})")
    else:
        report(name, "OK", f"popup document {m['doc']} px with 5 gardens; body {m['bodyClient']} px showing {m['bodyScroll']} px, overflow-y {m['overflowY']}")


PROBES = {
    "pomo-state-alarm": probe_pomo_state_alarm,
    "pomo-worker-sleep": probe_pomo_worker_sleep,
    "pomo-local-day": probe_pomo_local_day,
    "pomo-blocking-off": probe_pomo_blocking_off,
    "pomo-lookalike": probe_pomo_lookalike,
    "pomo-link-block": probe_pomo_link_block,
    "pomo-open-tab": probe_pomo_open_tab,
    "pomo-go-back": probe_pomo_go_back,
    "pomo-badge-messages": probe_pomo_badge_messages,
    "pomo-auto-start": probe_pomo_auto_start,
    "pomo-blocked-mascot": probe_pomo_blocked_mascot,
    "pomo-popup-height": probe_pomo_popup_height,
    "blossom-popup-unblock": probe_blossom_popup_unblock,
    "blossom-popup-remove": probe_blossom_popup_remove,
    "blossom-worker-refuses": probe_blossom_worker_refuses,
    "blossom-friction-lower": probe_blossom_friction_lower,
    "blossom-import": probe_blossom_import,
    "blossom-double-confirm": probe_blossom_double_confirm,
    "blossom-high-legit": probe_blossom_high_legit,
    "blossom-lookalike": probe_blossom_lookalike,
    "blossom-popup-height": probe_blossom_popup_height,
    "blossom-open-tab": probe_blossom_open_tab,
    "blossom-import-open-tab": probe_blossom_import_open_tab,
    "blossom-history-back": probe_blossom_history_back,
}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("names", nargs="*")
    ap.add_argument("--use", action="append", default=[], metavar="KEY=DIR",
                    help="test another build: pomodoro or blossom = folder")
    a = ap.parse_args()
    for u in a.use:
        k, v = u.split("=", 1)
        if k not in FOLDERS:
            ap.error(f"unknown key {k}; use one of {sorted(FOLDERS)}")
        OVERRIDE[k] = Path(v).resolve()
    for n in a.names or list(PROBES):
        if n not in PROBES:
            ap.error(f"unknown probe {n}; use one of {sorted(PROBES)}")
        try:
            PROBES[n]()
        except Exception as e:  # noqa: BLE001
            report(n, "SKIP", f"probe crashed: {type(e).__name__}: {str(e)[:200]}")
    bad = sum(1 for _, v, _ in RESULTS if v == "DEFECT")
    print(f"\n{bad} defect(s), {sum(1 for _, v, _ in RESULTS if v == 'OK')} ok, {sum(1 for _, v, _ in RESULTS if v == 'SKIP')} skipped")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
