"""Probes for four extensions fixed on 2026-12-05: Porn Blocker Rewire Brain, Flappy
Waifu, Dreamy Garden and Are You Cooked. One probe per behaviour fixed, each
reproducing a claim in docs/store-audit-2026-12/findings/<folder>.md. Same convention
as probes.py:
    DEFECT  the defect is there (exit code 1 overall)
    OK      it is not
    SKIP    it could not be decided, with the reason

Game loops are judged by counting requestAnimationFrame callbacks (and timer
callbacks) over the same short window, hidden against visible, never by waiting
long. Headless Chromium never hides a tab, so hiding is emulated as the page sees it
(see set_hidden below).

Every probe runs offline: only extension pages and local fixtures are opened.

Usage:  python probe_games.py [name ...] [--use KEY=DIR ...]
        KEY is porn, flappy, dreamy or cooked; DIR is another build of that extension,
        e.g. the unmodified code from `git archive HEAD <folder> | tar -x -C <dir>`.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from contextlib import contextmanager
from pathlib import Path

from playwright.sync_api import sync_playwright

from common import REPO, extension_id, fixture_server, service_worker

RESULTS: list[tuple[str, str, str]] = []
OVERRIDE: dict[str, Path] = {}
FOLDERS = {
    "porn": "privacy/porn-blocker-rewire-brain",
    "flappy": "Games/lovespark-flappy-waifu",
    "dreamy": "Games/dreamy-garden",
    "cooked": "productivity/are-you-cooked",
}


def ext_dir(key: str) -> Path:
    return OVERRIDE.get(key, REPO / FOLDERS[key])


def report(name: str, verdict: str, detail: str):
    RESULTS.append((name, verdict, detail))
    print(f"{verdict:7s} {name}: {detail}", flush=True)


@contextmanager
def launch(ext: Path, profile: str | None = None, viewport=(1280, 800), tz: str | None = None, **ctx_args):
    """Headless Chromium with one unpacked extension. Like common.browser, but the
    profile folder can be reused (to restart the browser), context options such as
    reduced_motion can be passed, and `tz` sets the whole browser's time zone (TZ):
    Playwright's timezone_id reaches pages only, not the extension's service worker,
    so a probe that compares the two would see two different "local" days."""
    own = profile is None
    tmp = tempfile.TemporaryDirectory(prefix="ls-games-") if own else None
    prof = tmp.name if own else profile
    try:
        with sync_playwright() as pw:
            ctx = pw.chromium.launch_persistent_context(
                prof, channel="chromium", headless=True,
                args=["--no-first-run", "--no-default-browser-check", "--mute-audio",
                      f"--disable-extensions-except={ext}", f"--load-extension={ext}"],
                viewport={"width": viewport[0], "height": viewport[1]},
                env={**os.environ, "TZ": tz} if tz else None, **ctx_args)
            try:
                yield ctx
            finally:
                ctx.close()
    finally:
        if tmp:
            tmp.cleanup()


def any_extension_id(ctx) -> str | None:
    """The loaded extension's id, also for extensions without a service worker
    (Flappy Waifu, Dreamy Garden): asked from chrome://extensions."""
    ext_id = extension_id(ctx, 2)
    if ext_id:
        return ext_id
    page = ctx.new_page()
    try:
        page.goto("chrome://extensions", wait_until="load")
        infos = page.evaluate("() => new Promise(r => chrome.developerPrivate.getExtensionsInfo({includeDisabled: true}, r))")
    finally:
        page.close()
    ids = [i["id"] for i in infos if i.get("location") == "UNPACKED"]
    return ids[0] if ids else None


def ext_page(ctx, ext_id: str, path: str, **goto):
    page = ctx.new_page()
    page.goto(f"chrome-extension://{ext_id}/{path}", wait_until="load", **goto)
    return page


# Counts requestAnimationFrame callbacks and timer callbacks made by the page's own
# code. Installed before any page script runs (add_init_script).
COUNTER_JS = r"""
(() => {
  const c = window.__lsCount = {raf: 0, timers: 0};
  const raf = window.requestAnimationFrame.bind(window);
  window.requestAnimationFrame = (cb) => raf((t) => { c.raf++; return cb(t); });
  const si = window.setInterval.bind(window), st = window.setTimeout.bind(window);
  window.setInterval = (cb, ms, ...a) => si(typeof cb === 'function' ? (...x) => { c.timers++; return cb(...x); } : cb, ms, ...a);
  window.setTimeout = (cb, ms, ...a) => st(typeof cb === 'function' ? (...x) => { c.timers++; return cb(...x); } : cb, ms, ...a);
})();
"""


def frames_over(page, ms: int) -> dict:
    """rAF and timer callbacks made by the page in `ms` of wall time (a fixed window,
    measured by the probe, not a wait for something to happen)."""
    a = page.evaluate("() => ({...window.__lsCount})")
    page.wait_for_timeout(ms)
    b = page.evaluate("() => ({...window.__lsCount})")
    return {k: b[k] - a[k] for k in a}


# Headless Chromium keeps every tab "visible": a background tab, a covered tab and a
# minimised window all still report visibilityState 'visible' (tried 2026-12-05). So
# a hidden page is emulated the way the page itself observes it: document.hidden and
# visibilityState report hidden and a visibilitychange event fires. The browser's own
# throttling of hidden tabs does not happen here, which is the point: what is
# counted is whether the extension's code stops its own loop, timers and audio.
SET_HIDDEN_JS = r"""
(hidden) => {
  Object.defineProperty(document, 'visibilityState', {configurable: true, get: () => hidden ? 'hidden' : 'visible'});
  Object.defineProperty(document, 'hidden', {configurable: true, get: () => hidden});
  document.dispatchEvent(new Event('visibilitychange'));
}
"""


def set_hidden(page, hidden: bool):
    page.evaluate(SET_HIDDEN_JS, hidden)


# ─── Are You Cooked ───────────────────────────────────────────────────────────

def probe_cooked_mascot_case(base=None):
    """findings/are-you-cooked.md F1: the file is Mascot.png, every page asks for
    mascot.png. Works on macOS and Windows, broken on Linux/ChromeOS and in a package
    checked on a case-sensitive system. Checked the way Linux sees it (exact names on
    disk) and with the repo's packager, which refuses a case-only match."""
    name = "are-you-cooked mascot file name matches its references"
    ext = ext_dir("cooked")
    on_disk = sorted(p.name for p in ext.iterdir() if p.name.lower() == "mascot.png")
    pkg = subprocess.run([sys.executable, str(REPO / "tools/build/package.py"), str(ext), "--report"],
                         capture_output=True, text=True)
    case_lines = [ln.strip() for ln in (pkg.stdout + pkg.stderr).splitlines() if "case" in ln.lower()][:2]
    if on_disk == ["mascot.png"] and pkg.returncode == 0:
        report(name, "OK", f"on disk {on_disk}; package.py --report exit 0")
    else:
        report(name, "DEFECT", f"on disk {on_disk}, pages ask for mascot.png; package.py --report exit {pkg.returncode} {case_lines}")


def probe_cooked_badge_restart(base=None):
    """findings/are-you-cooked.md F4: the badge is only set in tabs.onCreated/onRemoved,
    so after a browser restart it stays blank until a tab opens or closes. The same
    profile is started twice; the second start opens no tab after the worker is up."""
    name = "are-you-cooked badge shows the tab count after a browser restart"
    ext = ext_dir("cooked")
    with tempfile.TemporaryDirectory(prefix="ls-games-prof-") as prof:
        with launch(ext, prof) as ctx:
            if not extension_id(ctx, 8):
                report(name, "SKIP", "extension did not start")
                return
            for _ in range(2):
                ctx.new_page().goto("about:blank")
        with launch(ext, prof) as ctx:
            ext_id = extension_id(ctx, 8)
            sw = service_worker(ctx)
            if not sw:
                report(name, "SKIP", "no service worker after restart")
                return
            text = ""
            for _ in range(20):  # up to 2 s for the worker's start-up code
                text = sw.evaluate("() => chrome.action.getBadgeText({})")
                if text:
                    break
                time.sleep(0.1)
            tabs = sw.evaluate("async () => (await chrome.tabs.query({windowType: 'normal'})).length")
    if text == str(tabs):
        report(name, "OK", f"badge '{text}' with {tabs} tab(s) open after restart")
    else:
        report(name, "DEFECT", f"badge '{text}' with {tabs} tab(s) open after restart (id {ext_id})")


def _tz_where_local_date_differs() -> str:
    """A time zone whose calendar date differs from the UTC date right now."""
    now = dt.datetime.now(dt.timezone.utc)
    return "Pacific/Kiritimati" if now.hour >= 10 else "Pacific/Pago_Pago"


def probe_cooked_local_day(base=None):
    """findings/are-you-cooked.md F7: "peak today" is keyed on the UTC date, so it
    resets at UTC midnight, not the person's. In a time zone whose date differs from
    UTC now, a peak stored for the local today must still show in the popup."""
    name = "are-you-cooked 'peak today' follows the local day"
    ext = ext_dir("cooked")
    tz = _tz_where_local_date_differs()
    with launch(ext, tz=tz) as ctx:
        ext_id = extension_id(ctx, 8)
        sw = service_worker(ctx)
        page = ext_page(ctx, ext_id, "popup.html")  # the page's clock is in `tz`
        local = page.evaluate("() => { const d = new Date(); const p = n => String(n).padStart(2, '0');"
                              " return d.getFullYear() + '-' + p(d.getMonth() + 1) + '-' + p(d.getDate()); }")
        page.close()
        sw.evaluate(f"() => chrome.storage.local.set({{worstToday: 7, ayc_worstResetDate: '{local}'}})")
        sw.evaluate("() => new Promise(r => setTimeout(r, 200))")
        page = ext_page(ctx, ext_id, "popup.html")
        page.wait_for_function("() => document.getElementById('worstToday').textContent !== '—'", timeout=5000)
        shown = page.evaluate("() => document.getElementById('worstToday').textContent")
        stored = sw.evaluate("() => chrome.storage.local.get(['worstToday', 'ayc_worstResetDate'])")
    utc = dt.datetime.now(dt.timezone.utc).date().isoformat()
    detail = f"{tz}: local day {local}, UTC day {utc}; stored peak 7 for {local}, popup shows {shown}; storage now {stored}"
    report(name, "OK" if shown == "7" else "DEFECT", detail)


def probe_cooked_cold_wake(base=None):
    """findings/are-you-cooked.md F6: mildWarningDelivered and lastWarningTime are
    worker globals; after the worker is stopped, the next new tab wakes it with the
    globals reset, so the once-only 5-tab warning appears again."""
    name = "are-you-cooked shows the 5-tab warning once, also across a worker restart"
    ext = ext_dir("cooked")
    with launch(ext) as ctx:
        ext_id = extension_id(ctx, 8)
        warnings = lambda: [p for p in ctx.pages if "warning.html" in p.url]  # noqa: E731
        while len([p for p in ctx.pages if not p.url.startswith("chrome-extension://")]) < 5:
            ctx.new_page().goto("about:blank")
        ctx.pages[0].wait_for_timeout(800)
        first = len(warnings())
        for p in warnings():
            p.close()
        page = ctx.pages[0]
        stopped = stop_worker(ctx, ext_id)
        page.wait_for_timeout(3200)  # past the 3 s cooldown
        ctx.new_page().goto("about:blank")  # 6th tab wakes the worker
        page.wait_for_timeout(1000)
        second = len(warnings())
    if first != 1:
        report(name, "SKIP", f"the 5th tab gave {first} warning windows (expected 1); worker stopped {stopped}")
    elif not stopped:
        report(name, "SKIP", "could not stop the service worker")
    elif second == 0:
        report(name, "OK", "1 warning at 5 tabs; none for the 6th tab after the worker was stopped and woke again")
    else:
        report(name, "DEFECT", f"1 warning at 5 tabs, then {second} more for the 6th tab after the worker restarted")



def stop_worker(ctx, ext_id: str) -> bool:
    """Stop the extension's service worker the way chrome://serviceworker-internals
    does (its Stop button); True once Playwright no longer lists the worker."""
    page = ctx.new_page()
    try:
        page.goto("chrome://serviceworker-internals/", wait_until="load")
        page.wait_for_timeout(500)
        clicked = page.evaluate(
            """(id) => { const reg = [...document.querySelectorAll('.serviceworker-registration')]
                   .find(r => r.textContent.includes('chrome-extension://' + id));
                 if (!reg) return false;
                 const stop = [...reg.querySelectorAll('*')].find(e => e.children.length === 0 && e.textContent.trim() === 'Stop');
                 if (!stop) return false;
                 stop.click(); return true; }""", ext_id)
        if not clicked:
            return False
        # The page's own "Running Status" is the source of truth: Playwright can
        # keep listing a stopped worker in ctx.service_workers.
        status_js = """(id) => { const reg = [...document.querySelectorAll('.serviceworker-registration')]
                         .find(r => r.textContent.includes('chrome-extension://' + id));
                       const s = reg && reg.querySelector('.serviceworker-running-status .value');
                       return s ? s.textContent.trim() : null; }"""
        for _ in range(40):
            if page.evaluate(status_js, ext_id) == "STOPPED":
                return True
            page.wait_for_timeout(100)
        return False
    finally:
        page.close()


# ─── Porn Blocker Rewire Brain ────────────────────────────────────────────────

def _porn(ctx):
    ext_id = extension_id(ctx, 8)
    sw = service_worker(ctx)
    # wait for onInstalled to write the defaults
    for _ in range(50):
        if sw.evaluate("async () => (await chrome.storage.local.get('installDate')).installDate || null"):
            break
        time.sleep(0.1)
    return ext_id, sw


def _send(page, msg: dict):
    return page.evaluate("(m) => new Promise(r => chrome.runtime.sendMessage(m, r))", msg)


def probe_porn_hosts_only(base=None):
    """findings/porn-blocker-rewire-brain.md P0-1: blocked pages, bypasses and reports
    are stored with their full address (and PRIVACY.md says no pages are recorded).
    The three messages the pages send are sent with a full address; nothing of the
    path or query may be stored."""
    name = "porn-blocker stores host names, never page addresses"
    ext = ext_dir("porn")
    with launch(ext) as ctx:
        ext_id, sw = _porn(ctx)
        page = ext_page(ctx, ext_id, "options.html")
        url = "https://www.pornhub.com/view_video.php?viewkey=SECRETPATH"
        _send(page, {"type": "SITE_BLOCKED", "url": url})
        _send(page, {"type": "LOG_BYPASS", "url": url, "reason": "note"})
        _send(page, {"type": "REPORT_SITE", "url": url})
        got = sw.evaluate("() => chrome.storage.local.get(['blockLog', 'bypassLog', 'reportedSites'])")
    stored = [e.get("url") for k in ("blockLog", "bypassLog", "reportedSites") for e in (got.get(k) or [])]
    leaks = [u for u in stored if "SECRETPATH" in (u or "") or "/" in (u or "")]
    if leaks or not stored:
        report(name, "DEFECT", f"stored {stored}")
    else:
        report(name, "OK", f"stored {stored}")


def probe_porn_delete_all(base=None):
    """findings/porn-blocker-rewire-brain.md P0-1: no way to delete the journal, the
    onboarding reason or the reported sites (Reset All Stats leaves them). Settings
    must offer one control that deletes all of it."""
    name = "porn-blocker Settings deletes all stored data"
    ext = ext_dir("porn")
    with launch(ext) as ctx:
        ext_id, sw = _porn(ctx)
        page = ext_page(ctx, ext_id, "options.html")
        _send(page, {"type": "SAVE_JOURNAL_ENTRY", "text": "private journal"})
        _send(page, {"type": "COMPLETE_ONBOARDING", "reason": "private reason"})
        _send(page, {"type": "REPORT_SITE", "url": "example.com"})
        page.reload(wait_until="load")
        button = page.query_selector("#deleteData")
        if button is None:
            texts = page.evaluate("() => [...document.querySelectorAll('button')].map(b => b.textContent.trim())")
            got = sw.evaluate("() => chrome.storage.local.get(['journalEntries', 'userReason', 'reportedSites'])")
            report(name, "DEFECT", f"no delete control; buttons {texts[:6]}; still stored: journal {len(got.get('journalEntries') or [])}, reason {got.get('userReason')!r}, reported {len(got.get('reportedSites') or [])}")
            return
        page.on("dialog", lambda d: d.accept())
        with page.expect_navigation(wait_until="load"):
            button.click()
        got = sw.evaluate("() => chrome.storage.local.get(['journalEntries', 'userReason', 'reportedSites', 'onboardingComplete'])")
    left = {k: v for k, v in got.items() if v not in ([], "", None, True)}
    report(name, "DEFECT" if left else "OK", f"after Delete all my data: {got}")


def probe_porn_counts_network_block(base=None):
    """findings/porn-blocker-rewire-brain.md P1-5: a site blocked by the network rules
    (rules.json) lands on blocked.html without any content script, and nothing counts
    it, so the blocked counter, streak and block XP stay put."""
    name = "porn-blocker counts a site blocked by the network rules"
    ext = ext_dir("porn")
    with launch(ext) as ctx:
        ext_id, sw = _porn(ctx)
        before = sw.evaluate("async () => (await chrome.storage.local.get('blockedCount')).blockedCount || 0")
        page = ctx.new_page()
        try:
            page.goto("https://www.pornhub.com/", wait_until="load", timeout=10000)
        except Exception:  # noqa: BLE001  (the redirect can abort the first navigation)
            pass
        page.wait_for_timeout(800)
        landed = page.url
        after = sw.evaluate("async () => (await chrome.storage.local.get('blockedCount')).blockedCount || 0")
    if "blocked.html" not in landed:
        report(name, "SKIP", f"the network rule did not redirect (landed on {landed[:60]})")
    elif after == before + 1:
        report(name, "OK", f"redirected to blocked.html; blockedCount {before} -> {after}")
    else:
        report(name, "DEFECT", f"redirected to blocked.html; blockedCount {before} -> {after}")


def probe_porn_open_tab(base=None):
    """Same root cause as Focus Blossom's blossom-open-tab (2026-12-05): a site added
    to the block list while it is open in a tab stays usable there until a reload,
    because the network rule only acts on new page requests."""
    name = "porn-blocker: adding a site also blocks the tab already open on it"
    ext = ext_dir("porn")
    html = "<!doctype html><title>fixture</title><p>an ordinary page</p>"
    with launch(ext) as ctx:
        ext_id, sw = _porn(ctx)
        sw.evaluate("() => chrome.storage.local.set({onboardingComplete: true})")
        for h in ("added-site.test", "other.test"):
            ctx.route(f"https://{h}/**", lambda r: r.fulfill(status=200, content_type="text/html", body=html))
        tabs = {}
        for h in ("added-site.test", "other.test"):
            tabs[h] = ctx.new_page()
            tabs[h].goto(f"https://{h}/page", wait_until="load")
        page = ext_page(ctx, ext_id, "options.html")
        r = _send(page, {"type": "ADD_DOMAIN", "domain": "added-site.test"})
        # Asked of the browser itself: Playwright's page.url does not follow a tab that an
        # extension moves to one of its own pages.
        seen = "async () => (await chrome.tabs.query({})).map(t => t.url)"
        end = time.time() + 3
        urls = sw.evaluate(seen)
        while time.time() < end and any("added-site.test" in u for u in urls):
            time.sleep(0.1)
            urls = sw.evaluate(seen)
    on_site = [u for u in urls if "added-site.test" in u]
    other = [u for u in urls if "other.test" in u]
    blocked = [u for u in urls if u.endswith("/blocked.html")]
    if not other:
        report(name, "DEFECT", f"the tab on another site was moved too: {urls}")
    elif on_site:
        report(name, "DEFECT", f"3 s after adding the site (worker said {r}), a tab is still on it: {on_site}")
    else:
        report(name, "OK", f"no tab left on the added site, {len(blocked)} tab(s) on the block page; other.test left alone")


def probe_porn_prefix_rules(base=None):
    """findings/porn-blocker-rewire-brain.md P1-7: rules like ||reddit.com/r/anal have
    no end separator, so r/analog (and r/assholedesign...) are blocked too. Reddit is
    answered by a local fixture; r/anal must still be blocked."""
    name = "porn-blocker blocks r/anal but not r/analog"
    ext = ext_dir("porn")
    html = "<!doctype html><title>fixture</title><p>reddit fixture</p>"
    with launch(ext) as ctx:
        _porn(ctx)
        ctx.route("https://www.reddit.com/**", lambda r: r.fulfill(status=200, content_type="text/html", body=html))
        out = {}
        for sub in ("analog", "anal"):
            page = ctx.new_page()
            try:
                page.goto(f"https://www.reddit.com/r/{sub}/", wait_until="load", timeout=10000)
            except Exception:  # noqa: BLE001
                pass
            page.wait_for_timeout(1500)  # content.js fallback answers within its 1.5 s budget
            out[sub] = "blocked" if "blocked.html" in page.url else "open"
            page.close()
    if out.get("anal") != "blocked":
        report(name, "SKIP", f"r/anal was not blocked ({out}); cannot judge")
    elif out.get("analog") == "blocked":
        report(name, "DEFECT", f"{out}")
    else:
        report(name, "OK", f"{out}")


def probe_porn_web_detect(base=None):
    """findings/porn-blocker-rewire-brain.md P0-2 (part): dashboard.html, onboarding.html
    and the page scripts are web-accessible, so any site can fetch them and learn the
    extension is installed. blocked.html and the classifier files stay exposed (the
    redirect and the in-page classifier need them); this checks the pages that do not."""
    name = "porn-blocker dashboard/onboarding not readable by websites"
    ext = ext_dir("porn")
    with fixture_server() as base_url, launch(ext) as ctx:
        ext_id, _ = _porn(ctx)
        page = ctx.new_page()
        page.goto(f"{base_url}/small.html", wait_until="load")
        res = page.evaluate(
            """async (id) => { const out = {};
                 for (const f of ['dashboard.html', 'onboarding.html', 'dashboard.js', 'xp.js', 'blocked.html']) {
                   try { out[f] = (await fetch('chrome-extension://' + id + '/' + f)).ok; } catch (e) { out[f] = false; } }
                 return out; }""", ext_id)
    exposed = [f for f, ok in res.items() if ok and f != "blocked.html"]
    report(name, "DEFECT" if exposed else "OK", f"fetch from a web page: {res}")


def probe_porn_pause_restart(base=None):
    """findings/porn-blocker-rewire-brain.md P1-8: only the pauseExpired alarm turns
    the shield back on; if the pause ran out while the browser was closed (alarms may
    not survive a restart) the shield stayed off. The pause is set to have ended and
    its alarm removed, then the browser is restarted."""
    name = "porn-blocker shield comes back on after a pause that ended during a restart"
    ext = ext_dir("porn")
    with tempfile.TemporaryDirectory(prefix="ls-games-prof-") as prof:
        with launch(ext, prof) as ctx:
            _, sw = _porn(ctx)
            sw.evaluate("""async () => {
                await chrome.storage.local.set({enabled: false, pauseMinutes: 5, pauseUntil: new Date(Date.now() - 60000).toISOString(), onboardingComplete: true});
                await chrome.alarms.clear('pauseExpired'); }""")
        with launch(ext, prof) as ctx:
            sw = service_worker(ctx) or (extension_id(ctx, 8) and service_worker(ctx))
            state = None
            for _ in range(30):
                state = sw.evaluate("() => chrome.storage.local.get(['enabled', 'pauseUntil'])")
                if state.get("enabled"):
                    break
                time.sleep(0.1)
    report(name, "OK" if state.get("enabled") else "DEFECT", f"after restart: {state}")


def probe_porn_journal(base=None):
    """findings/porn-blocker-rewire-brain.md P1-10: the dashboard files the journal
    under the UTC date and says "+15 XP" that is never granted. In a time zone whose
    date differs from UTC now, the entry must be filed under the local day and XP
    must rise by 15."""
    name = "porn-blocker journal: local day and the promised +15 XP"
    ext = ext_dir("porn")
    tz = _tz_where_local_date_differs()
    with launch(ext, tz=tz) as ctx:
        ext_id, sw = _porn(ctx)
        page = ext_page(ctx, ext_id, "dashboard.html")
        local = page.evaluate("() => { const d = new Date(); const p = n => String(n).padStart(2, '0');"
                              " return d.getFullYear() + '-' + p(d.getMonth() + 1) + '-' + p(d.getDate()); }")
        xp0 = sw.evaluate("async () => (await chrome.storage.local.get('xp')).xp || 0")
        page.fill("#journalInput", "a calm day")
        page.click("#journalSaveBtn")
        page.wait_for_function("() => document.getElementById('journalFeedback').textContent.length > 0", timeout=5000)
        msg = page.evaluate("() => document.getElementById('journalFeedback').textContent")
        got = sw.evaluate("() => chrome.storage.local.get(['journalEntries', 'xp'])")
    dates = [e["date"] for e in got.get("journalEntries") or []]
    xp1 = got.get("xp") or 0
    detail = f"{tz}: local day {local}; entry filed under {dates}; xp {xp0} -> {xp1}; page said {msg!r}"
    report(name, "OK" if dates == [local] and xp1 == xp0 + 15 else "DEFECT", detail)


def probe_porn_popup(base=None):
    """Found 2026-12-05 once the sweep could open this popup (it closes itself until
    onboarding is done, so no earlier sweep had looked at it): the popup document was
    934 px tall (a popup must stay within about 520 px and scroll its body), and the
    Quick Block field had only a placeholder for a name."""
    name = "porn-blocker popup within 520 px, body scrolls, Quick Block field is named"
    with launch(ext_dir("porn")) as ctx:
        ext_id, sw = _porn(ctx)
        sw.evaluate("() => chrome.storage.local.set({onboardingComplete: true})")
        page = ctx.new_page()
        page.set_viewport_size({"width": 360, "height": 600})
        page.goto(f"chrome-extension://{ext_id}/popup.html", wait_until="load")
        page.wait_for_timeout(600)
        m = page.evaluate("""() => { const d = document.documentElement, b = document.body;
            const i = document.getElementById('quickAddInput');
            const lab = i && (i.getAttribute('aria-label') || (i.labels && i.labels[0] && i.labels[0].textContent.trim())
                || (i.getAttribute('aria-labelledby') && (document.getElementById(i.getAttribute('aria-labelledby')) || {}).textContent) || '');
            b.scrollTop = 99999;
            const e = document.querySelector('.btn-expand'), r = e && e.getBoundingClientRect();
            return {doc: Math.round(d.getBoundingClientRect().height), bodyScroll: b.scrollHeight, bodyClient: b.clientHeight,
                    overflowY: getComputedStyle(b).overflowY, fieldName: (lab || '').trim(),
                    scrolled: Math.round(b.scrollTop), expandTopAfterScroll: r ? Math.round(r.top) : null}; }""")
    bad = []
    if m["doc"] > 530:
        bad.append(f"popup document is {m['doc']} px tall")
    if not m["fieldName"]:
        bad.append("Quick Block field has no accessible name")
    if m["doc"] <= 530 and m["scrolled"] > 0 and m["expandTopAfterScroll"] is not None and m["expandTopAfterScroll"] >= 0:
        bad.append(f"the expand button stays over the content when the body is scrolled (top {m['expandTopAfterScroll']} px)")
    report(name, "DEFECT" if bad else "OK", "; ".join(bad) + f" ({m})" if bad else
           f"popup document {m['doc']} px; body {m['bodyClient']} px showing {m['bodyScroll']} px, overflow-y {m['overflowY']}; field named {m['fieldName']!r}")


def probe_porn_bypass_honest(base=None):
    """findings/porn-blocker-rewire-brain.md P1-6: "I've reflected, proceed" cannot
    proceed (the block rule matches again, or for network blocks there is no address),
    so the tab is just sent back. The page must say what really happens instead.
    The countdown is set to 1 s in storage to keep the probe short."""
    name = "porn-blocker reflection step says what it does (no fake proceed)"
    ext = ext_dir("porn")
    with launch(ext) as ctx:
        ext_id, sw = _porn(ctx)
        sw.evaluate("() => chrome.storage.local.set({bypassCooldownSec: 1})")
        page = ctx.new_page()
        page.goto("about:blank")
        page.goto(f"chrome-extension://{ext_id}/blocked.html", wait_until="load")
        page.wait_for_timeout(300)
        page.click("#dismissBtn")
        page.wait_for_selector("#bypassConfirm.visible", timeout=5000)
        label = page.inner_text("#bypassConfirm")
        page.click("#bypassConfirm")
        page.wait_for_timeout(800)
        url = page.url
        note = page.evaluate("() => { const n = document.getElementById('bypassNote'); return n ? n.textContent : null; }")
    stayed = "blocked.html" in url
    if stayed and note and "proceed" not in label.lower():
        report(name, "OK", f"button {label!r}; stayed on the block page; note: {note[:90]!r}")
    else:
        report(name, "DEFECT", f"button {label!r}; after it the tab is at {url[:50]}; note {note!r}")


# ─── Flappy Waifu ─────────────────────────────────────────────────────────────

def _flappy_test_build(tmp: Path) -> Path:
    """A copy of the Flappy build under test with one line added inside game.js's
    closure that exports its own functions to window.__flappyTest, so the real game
    logic (daily challenge, streak hearts, day key) runs in the real page."""
    src = ext_dir("flappy")
    dst = tmp / "flappy"
    shutil.copytree(src, dst)
    js = (dst / "game.js").read_text(encoding="utf-8")
    hook = """  window.__flappyTest = {
    medalRun(score) {
      dailyChallenge = CHALLENGE_POOL.find(c => c.type === 'medal');
      dailyChallengeProgress = 0; dailyChallengeComplete = false; runHearts = 0; runHeartsBreakdown = {};
      updateDailyChallenge({}, score, 0, 0, 0, getMedal(score));
      return { complete: dailyChallengeComplete, progress: dailyChallengeProgress, hearts: runHearts, target: dailyChallenge.target };
    },
    streakRun(st) {
      streak = st; comebackHearts = 0; dailyChallenge = null; dailyChallengeComplete = true;
      state.score = 0; state.pipes = []; newBestFlag = false; saveStats();
    },
    today: () => getTodayStr(),
  };
  return { start: startGame };"""
    assert js.count("  return { start: startGame };") == 1
    (dst / "game.js").write_text(js.replace("  return { start: startGame };", hook), encoding="utf-8")
    return dst


def probe_flappy_medal(base=None):
    """findings/lovespark-flappy-waifu.md P1-1: the "Earn Gold medal or higher"
    challenge compares 1 >= 'Gold' and never completes (and only Gold counts, not
    Diamond); the popup shows "NaN%". A run scoring 50 (Diamond) must complete it,
    and the popup must show a number."""
    name = "flappy 'Gold medal or higher' challenge completes and shows a percentage"
    with tempfile.TemporaryDirectory(prefix="ls-games-fl-") as tmp:
        ext = _flappy_test_build(Path(tmp))
        with launch(ext) as ctx:
            ext_id = any_extension_id(ctx)
            page = ext_page(ctx, ext_id, "game.html")
            page.wait_for_function("() => window.__flappyTest", timeout=5000)
            run = page.evaluate("() => window.__flappyTest.medalRun(50)")
            today = page.evaluate("() => window.__flappyTest.today()")
            pop = ext_page(ctx, ext_id, "popup.html")
            idx = pop.evaluate("() => CHALLENGE_POOL.findIndex(c => c.type === 'medal')")
            pop.evaluate(f"() => chrome.storage.local.set({{dailyChallengeDate: '{today}', dailyChallengeIdx: {idx}, dailyChallengeProgress: 0, dailyChallengeComplete: false, lastPlayed: '{today}'}})")
            pop.reload(wait_until="load")
            pop.wait_for_function("() => document.getElementById('daily-pct').textContent.length > 0", timeout=5000)
            pct = pop.inner_text("#daily-pct")
    ok = run["complete"] and run["hearts"] >= 80 and "nan" not in pct.lower()
    report(name, "OK" if ok else "DEFECT", f"score 50 (Diamond): complete {run['complete']}, hearts {run['hearts']}, target {run['target']!r}; popup shows {pct!r}")


def probe_flappy_streak_once(base=None):
    """findings/lovespark-flappy-waifu.md P1-2: at streak 3/7/14/30 the streak hearts
    are paid on every run of the day. Two runs at streak 3 (each worth 0 other
    hearts) must add 25 hearts in total, not 50."""
    name = "flappy streak hearts are paid once per day"
    with tempfile.TemporaryDirectory(prefix="ls-games-fl-") as tmp:
        ext = _flappy_test_build(Path(tmp))
        with launch(ext) as ctx:
            ext_id = any_extension_id(ctx)
            page = ext_page(ctx, ext_id, "game.html")
            page.wait_for_function("() => window.__flappyTest", timeout=5000)
            page.wait_for_timeout(300)  # loadStats
            h0 = page.evaluate("async () => (await chrome.storage.local.get('hearts')).hearts || 0")
            for _ in range(2):
                page.evaluate("() => window.__flappyTest.streakRun(3)")
                page.wait_for_timeout(300)
            h1 = page.evaluate("async () => (await chrome.storage.local.get('hearts')).hearts || 0")
    report(name, "OK" if h1 - h0 == 25 else "DEFECT", f"two runs at streak 3: hearts {h0} -> {h1} (+{h1 - h0}; streak reward is 25)")


def probe_flappy_local_day(base=None):
    """findings/lovespark-flappy-waifu.md P1-3: the game's "today" is the UTC date."""
    name = "flappy daily challenge and streak use the local day"
    tz = _tz_where_local_date_differs()
    with tempfile.TemporaryDirectory(prefix="ls-games-fl-") as tmp:
        ext = _flappy_test_build(Path(tmp))
        with launch(ext, tz=tz) as ctx:
            ext_id = any_extension_id(ctx)
            page = ext_page(ctx, ext_id, "game.html")
            page.wait_for_function("() => window.__flappyTest", timeout=5000)
            got = page.evaluate("() => window.__flappyTest.today()")
            local = page.evaluate("() => { const d = new Date(); const p = n => String(n).padStart(2, '0');"
                                  " return d.getFullYear() + '-' + p(d.getMonth() + 1) + '-' + p(d.getDate()); }")
    report(name, "OK" if got == local else "DEFECT", f"{tz}: game day {got}, local day {local}")


# Records every AudioContext and every decodeAudioData result (bytes of PCM held).
AUDIO_JS = r"""
(() => {
  const A = window.AudioContext;
  if (!A) return;
  window.__lsAudio = {ctxs: [], pcmBytes: 0};
  window.AudioContext = function (...a) { const c = new A(...a); window.__lsAudio.ctxs.push(c); return c; };
  window.AudioContext.prototype = A.prototype;
  const dec = A.prototype.decodeAudioData;
  A.prototype.decodeAudioData = function (...a) {
    return dec.apply(this, a).then(b => { window.__lsAudio.pcmBytes += b.length * b.numberOfChannels * 4; return b; });
  };
})();
"""

AUDIO_STATE_JS = """() => ({
  ctx: (window.__lsAudio && window.__lsAudio.ctxs.length) ? window.__lsAudio.ctxs[0].state : 'none',
  media: [...document.querySelectorAll('audio')].concat(window.__lsMedia || []).map(m => m.paused ? 'paused' : 'playing'),
  pcmMB: window.__lsAudio ? Math.round(window.__lsAudio.pcmBytes / 1048576 * 10) / 10 : 0,
})"""

MEDIA_JS = r"""
(() => {  // remember Audio elements created from script (they are not in the DOM)
  window.__lsMedia = [];
  const play = HTMLMediaElement.prototype.play;
  HTMLMediaElement.prototype.play = function (...a) { if (!window.__lsMedia.includes(this)) window.__lsMedia.push(this); return play.apply(this, a); };
})();
"""


def _flappy_started(ctx, ext_id):
    page = ctx.new_page()
    page.add_init_script(COUNTER_JS)
    page.add_init_script(AUDIO_JS)
    page.add_init_script(MEDIA_JS)
    page.goto(f"chrome-extension://{ext_id}/game.html", wait_until="load")
    page.evaluate("() => chrome.storage.local.set({bgmEnabled: true, bgmVolume: 0.25})")
    page.reload(wait_until="load")
    page.wait_for_timeout(300)
    # A real mouse click (the gesture that starts audio). force: the button's
    # decorative pulse keeps it moving, so Playwright's "stable" wait never ends.
    page.click("#start-btn", force=True)
    return page


def probe_flappy_music_hidden(base=None):
    """findings/lovespark-flappy-waifu.md P1-4: when the tab is hidden the frame loop
    stops but the music keeps playing. After hiding: the audio context must be
    suspended and no media element playing."""
    name = "flappy music stops when the tab is hidden"
    ext = ext_dir("flappy")
    with launch(ext) as ctx:
        ext_id = any_extension_id(ctx)
        page = _flappy_started(ctx, ext_id)
        playing = None
        for _ in range(60):  # up to 6 s for the track to load and start
            st = page.evaluate(AUDIO_STATE_JS)
            if st["ctx"] == "running" and (st["pcmMB"] > 0 or "playing" in st["media"]):
                playing = st
                break
            page.wait_for_timeout(100)
        if not playing:
            report(name, "SKIP", f"music never started: {page.evaluate(AUDIO_STATE_JS)}")
            return
        set_hidden(page, True)
        page.wait_for_timeout(400)
        hidden = page.evaluate(AUDIO_STATE_JS)
        set_hidden(page, False)
        page.wait_for_timeout(400)
        back = page.evaluate(AUDIO_STATE_JS)
    ok = hidden["ctx"] != "running" and "playing" not in hidden["media"]
    report(name, "OK" if ok else "DEFECT", f"playing: {playing}; hidden: {hidden}; visible again: {back}")


def probe_flappy_music_memory(base=None):
    """findings/lovespark-flappy-waifu.md audio + plan item 9: the 123 s track is
    decoded whole with decodeAudioData, about 43 MB of PCM for the life of the tab.
    Counts the PCM bytes the page decodes once the music plays (short sounds are
    26 KB files, well under 1 MB decoded)."""
    name = "flappy music is streamed, not decoded whole (decoded PCM under 5 MB)"
    ext = ext_dir("flappy")
    with launch(ext) as ctx:
        ext_id = any_extension_id(ctx)
        page = _flappy_started(ctx, ext_id)
        st = None
        for _ in range(60):
            st = page.evaluate(AUDIO_STATE_JS)
            if st["pcmMB"] > 5 or "playing" in st["media"]:
                break
            page.wait_for_timeout(100)
        page.wait_for_timeout(500)
        st = page.evaluate(AUDIO_STATE_JS)
    if st["pcmMB"] > 5:
        report(name, "DEFECT", f"{st['pcmMB']} MB of decoded PCM held by the page; media {st['media']}")
    elif "playing" in st["media"]:
        report(name, "OK", f"{st['pcmMB']} MB decoded (sound effects); music streamed by a media element: {st['media']}")
    else:
        report(name, "SKIP", f"music did not start: {st}")


def probe_flappy_loop_hidden(base=None):
    """Brief for 2026-12-05: a game loop must stop when the page is hidden. Counts
    requestAnimationFrame callbacks in 300 ms of a running game, visible and hidden."""
    name = "flappy frame loop stops while hidden"
    ext = ext_dir("flappy")
    with launch(ext) as ctx:
        ext_id = any_extension_id(ctx)
        page = _flappy_started(ctx, ext_id)
        page.keyboard.press("Space")
        # The old build decodes the whole music file before the run starts.
        try:
            page.wait_for_function("() => window.__lsCount.raf > 10", timeout=15000)
        except Exception:
            pass
        vis = frames_over(page, 300)
        set_hidden(page, True)
        page.wait_for_timeout(50)
        hid = frames_over(page, 300)
    if vis["raf"] < 5:
        report(name, "SKIP", f"the game was not running (visible: {vis})")
    else:
        report(name, "OK" if hid["raf"] <= 1 else "DEFECT", f"300 ms visible: {vis['raf']} frames; 300 ms hidden: {hid['raf']} frames")


# ─── Dreamy Garden ────────────────────────────────────────────────────────────

def _dreamy_page(ctx, ext_id, **kw):
    page = ctx.new_page()
    page.add_init_script(COUNTER_JS)
    page.goto(f"chrome-extension://{ext_id}/newtab.html", wait_until="load")
    page.wait_for_function("() => typeof gs === 'object' && typeof gameLoop === 'function'", timeout=5000)
    # The extension replaces the new-tab page, so the context's first tab is a
    # second Dreamy Garden; keep the measured tab in front or Chromium may stop
    # giving it frames.
    page.bring_to_front()
    page.wait_for_timeout(200)
    return page


def probe_dreamy_idle_loop(base=None):
    """findings/dreamy-garden.md game loop + P1-1: the canvas is redrawn every display
    frame on the idle start screen of every new tab. Counts requestAnimationFrame
    callbacks in 500 ms on the visible, idle start screen."""
    name = "dreamy-garden draws nothing per frame on the idle start screen"
    ext = ext_dir("dreamy")
    with launch(ext) as ctx:
        ext_id = any_extension_id(ctx)
        page = _dreamy_page(ctx, ext_id)
        idle = frames_over(page, 500)
        phase = page.evaluate("() => gs.phase")
    report(name, "OK" if idle["raf"] <= 2 else "DEFECT", f"phase {phase}, visible: {idle['raf']} frames and {idle['timers']} timer callbacks in 500 ms")


def probe_dreamy_hidden_loop(base=None):
    """Brief for 2026-12-05: a game loop must stop (and the run pause) when the page is
    hidden. Starts a run, counts frames for 300 ms visible, hides, counts again."""
    name = "dreamy-garden pauses and stops drawing while hidden"
    ext = ext_dir("dreamy")
    with launch(ext) as ctx:
        ext_id = any_extension_id(ctx)
        page = _dreamy_page(ctx, ext_id)
        page.keyboard.press("Enter")
        vis = frames_over(page, 300)
        state = page.evaluate("() => ({phase: gs.phase, frame: gs.frame, rafId: typeof rafId === 'undefined' ? null : rafId, focus: document.hasFocus(), active: document.activeElement && (document.activeElement.id || document.activeElement.tagName)})")
        set_hidden(page, True)
        page.wait_for_timeout(50)
        hid = frames_over(page, 300)
        phase = page.evaluate("() => gs.phase")
    if vis["raf"] < 5:
        report(name, "SKIP", f"the run did not animate (visible: {vis}; state {state})")
    else:
        ok = hid["raf"] <= 1 and phase == "paused"
        report(name, "OK" if ok else "DEFECT", f"300 ms visible: {vis['raf']} frames; 300 ms hidden: {hid['raf']} frames; phase while hidden: {phase}")


def probe_dreamy_reduced_motion(base=None):
    """findings/dreamy-garden.md P1-1: prefers-reduced-motion stops the CSS animations
    but game.js never checks it, so the decorative sparkles keep drifting on the
    canvas. During a run with reduced motion there must be no decorative particles."""
    name = "dreamy-garden honours reduced motion on the canvas"
    ext = ext_dir("dreamy")
    with launch(ext, reduced_motion="reduce") as ctx:
        ext_id = any_extension_id(ctx)
        page = _dreamy_page(ctx, ext_id)
        idle = frames_over(page, 300)
        page.keyboard.press("Enter")
        page.wait_for_timeout(600)
        parts = page.evaluate("() => gs.particles.length")
    ok = parts == 0 and idle["raf"] <= 2
    report(name, "OK" if ok else "DEFECT", f"reduced motion: {idle['raf']} idle frames in 300 ms; {parts} decorative particles after 600 ms of a run")


def probe_dreamy_stale_overlay(base=None):
    """findings/dreamy-garden.md P1-2: Space/Enter within 620 ms of dying starts a new
    run, then the old death timer shows "Oh No" over the running game."""
    name = "dreamy-garden: a quick restart is not covered by the old 'Oh No' overlay"
    ext = ext_dir("dreamy")
    with launch(ext) as ctx:
        ext_id = any_extension_id(ctx)
        page = _dreamy_page(ctx, ext_id)
        page.keyboard.press("Enter")
        page.wait_for_timeout(200)
        page.evaluate("() => die()")
        page.wait_for_timeout(150)
        page.keyboard.press("Enter")
        page.wait_for_timeout(800)
        st = page.evaluate("() => ({phase: gs.phase, overlay: !document.getElementById('overlay').classList.contains('hidden'),"
                           " title: document.getElementById('overlay-title').textContent})")
    bad = st["phase"] == "playing" and st["overlay"]
    report(name, "DEFECT" if bad else "OK", f"800 ms after restarting: {st}")


# ─── Dreamy Garden v2 (DESIGN-v2.md, 2026-12-06) ─────────────────────────────
# Each drives the game through the keyboard where a person would, and sets up board
# positions through the top-level `gs` state object. A build without the v2 feature
# (v1.0.32) reports DEFECT, not a crash.

V2_MISSING = "v2 feature missing"
READY_JS = "() => typeof gs === 'object' && typeof meta === 'object' && typeof startRun === 'function'"


def _dreamy_start_mode(page, mode: str):
    """Start screen → select `mode` with the keyboard → Enter on the main button."""
    page.focus(f'.mode-btn[data-mode="{mode}"]', timeout=2000)
    page.keyboard.press("Enter")
    page.focus("#action-btn", timeout=2000)
    page.keyboard.press("Enter")
    page.wait_for_timeout(120)


def _dreamy_reload(page, clear_meta=False):
    if clear_meta:
        page.evaluate("() => localStorage.removeItem('dg_meta')")
    page.reload(wait_until="load")
    page.wait_for_function(READY_JS, timeout=5000)
    page.bring_to_front()
    page.wait_for_timeout(100)


def _dreamy_v2(name: str, body):
    """Run a v2 probe body against the dreamy build; failing to find the v2 UI or
    state is the defect itself."""
    ext = ext_dir("dreamy")
    with launch(ext) as ctx:
        ext_id = any_extension_id(ctx)
        page = _dreamy_page(ctx, ext_id)
        try:
            body(page)
        except Exception as e:  # noqa: BLE001
            report(name, "DEFECT", f"{V2_MISSING}: {type(e).__name__}: {str(e).splitlines()[0][:160]}")


# Puts the next mushroom right in front of the head (one evaluate, so no step runs
# between reading the head and placing the food).
FOOD_AHEAD_JS = """() => { const h = gs.snake[0];
  gs.food = {x: h.x + gs.dir.x, y: h.y + gs.dir.y, mush: 0, kind: 'normal', spawnedAt: gs.clock};
  return gs.score; }"""


def probe_dreamy_modes(base=None):
    """DESIGN-v2 Modes: Journey, Zen, Classic and Daily Dream are each picked on the
    start screen by keyboard and start a run of that mode."""
    name = "dreamy-garden v2: each of the 4 modes starts from the start screen"

    def body(page):
        got = {}
        for mode in ["journey", "zen", "classic", "daily"]:
            page.evaluate("() => { if (gs.phase !== 'idle') { gs.phase = 'idle'; showScreen('start'); } }")
            page.wait_for_timeout(50)
            _dreamy_start_mode(page, mode)
            got[mode] = page.evaluate("() => gs.phase + ':' + gs.mode + ':biome ' + gs.level.biome")
        ok = all(v.startswith(f"playing:{m}:") for m, v in got.items())
        report(name, "OK" if ok else "DEFECT", f"phase:mode:biome per mode: {got}")
    _dreamy_v2(name, body)


ZEN_LOOP_JS = """() => {
  const pts = [[10,10],[11,10],[12,10],[12,11],[11,11],[10,11],[9,11],[8,11]];
  gs.snake = pts.map(([x,y]) => ({x, y, px: x, py: y}));
  gs.dir = {x:0, y:1}; gs.nextDir = {x:0, y:1}; gs.dirQueue = [];
  gs.food = {x:0, y:0, mush:0, kind:'normal', spawnedAt: gs.clock}; gs.powerup = null; gs.activePowers = [];
  gs.moon = null; gs.berries = null; gs.morph = null;
  gs.lastTick = gs.clock;   // the bite happens on the next step
}"""


def probe_dreamy_zen_trim(base=None):
    """DESIGN-v2 Zen: biting yourself trims the tail behind the bite instead of ending
    the run. The head (10,10) heading down bites segment 5 at (10,11): Zen must keep
    playing with 5 segments; the same board in Classic must end the run (control)."""
    name = "dreamy-garden v2: a Zen self-bite trims the tail instead of dying"

    def body(page):
        _dreamy_start_mode(page, "zen")
        page.evaluate(ZEN_LOOP_JS)
        page.wait_for_timeout(260)
        zen = page.evaluate("() => ({phase: gs.phase, len: gs.snake.length})")
        page.evaluate("() => { gs.phase = 'idle'; showScreen('start'); }")
        _dreamy_start_mode(page, "classic")
        page.evaluate(ZEN_LOOP_JS)
        page.wait_for_timeout(260)
        classic = page.evaluate("() => gs.phase")
        ok = zen["phase"] == "playing" and zen["len"] == 5 and classic == "dead"
        report(name, "OK" if ok else "DEFECT", f"Zen after the bite: {zen}; Classic control: {classic}")
    _dreamy_v2(name, body)


def probe_dreamy_journey_clear(base=None):
    """DESIGN-v2 Journey: eating the stage's goal clears it, the stage-clear screen's
    main button starts the next stage, and the unlocked stage survives a reload."""
    name = "dreamy-garden v2: a Journey stage clear advances and is saved across a reload"

    def body(page):
        _dreamy_reload(page, clear_meta=True)
        _dreamy_start_mode(page, "journey")
        page.evaluate("() => { gs.eaten = gs.goal - 1; }")
        page.evaluate(FOOD_AHEAD_JS)
        page.wait_for_function("() => gs.phase === 'clear'", timeout=2000)
        page.wait_for_function("() => gs.screen === 'clear'", timeout=3000)
        title = page.evaluate("() => document.getElementById('overlay-title').textContent")
        focused = page.evaluate("() => document.activeElement && document.activeElement.id")
        page.keyboard.press("Enter")
        page.wait_for_timeout(150)
        after = page.evaluate("() => ({phase: gs.phase, stage: gs.stage})")
        _dreamy_reload(page)
        saved = page.evaluate("() => ({unlocked: meta.unlocked, stored: JSON.parse(localStorage.getItem('dg_meta')).unlocked})")
        page.focus("#stage-btn")
        page.keyboard.press("Enter")
        page.wait_for_timeout(60)
        open2 = page.evaluate("() => { const b = document.querySelector('#stage-grid [data-stage=\"1\"]'); return !!b && !b.disabled; }")
        locked3 = page.evaluate("() => document.querySelector('#stage-grid [data-stage=\"2\"]').disabled")
        ok = (after == {"phase": "playing", "stage": 1} and saved == {"unlocked": 1, "stored": 1}
              and open2 and locked3 and focused == "action-btn")
        report(name, "OK" if ok else "DEFECT",
               f"clear screen '{title}' (focus {focused}); after Enter {after}; after reload {saved}; 1-2 open {open2}, 1-3 locked {locked3}")
    _dreamy_v2(name, body)


def probe_dreamy_combo(base=None):
    """DESIGN-v2 combos: a second mushroom within 4 s raises the combo to 2 and doubles
    its points (10 then 20 = 30)."""
    name = "dreamy-garden v2: the combo multiplier rises on quick eats"

    def body(page):
        _dreamy_start_mode(page, "zen")
        page.evaluate(FOOD_AHEAD_JS)
        page.wait_for_function("() => gs.score > 0", timeout=2000)
        first = page.evaluate("() => ({score: gs.score, combo: gs.combo})")
        page.evaluate(FOOD_AHEAD_JS)
        page.wait_for_function("() => gs.score > 10", timeout=2000)
        second = page.evaluate("() => ({score: gs.score, combo: gs.combo, mult: comboMultiplier()})")
        ok = first == {"score": 10, "combo": 1} and second == {"score": 30, "combo": 2, "mult": 2}
        report(name, "OK" if ok else "DEFECT", f"after the 1st eat {first}; after the 2nd {second}")
    _dreamy_v2(name, body)


def probe_dreamy_butterfly(base=None):
    """DESIGN-v2 Metamorphosis: reaching length 20 makes a cocoon, then a butterfly.
    Length is set to 19, then one mushroom is eaten."""
    name = "dreamy-garden v2: the butterfly triggers at length 20"

    def body(page):
        _dreamy_start_mode(page, "zen")
        page.evaluate("""() => { const t = gs.snake[gs.snake.length - 1];
            while (gs.snake.length < 19) gs.snake.push({x: t.x, y: t.y, px: t.x, py: t.y}); }""")
        before = page.evaluate("() => ({len: gs.snake.length, morph: gs.morph})")
        page.evaluate(FOOD_AHEAD_JS)
        page.wait_for_function("() => gs.snake.length >= 20", timeout=2000)
        cocoon = page.evaluate("() => gs.morph && gs.morph.stage")
        page.wait_for_function("() => gs.morph && gs.morph.stage === 'fly'", timeout=2500)
        fly = page.evaluate("() => ({stage: gs.morph.stage, butterflies: gs.butterflies, journal: !!meta.achievements.butterfly})")
        ok = before["morph"] is None and cocoon == "cocoon" and fly == {"stage": "fly", "butterflies": 1, "journal": True}
        report(name, "OK" if ok else "DEFECT", f"before {before}; at length 20: {cocoon}; then {fly}")
    _dreamy_v2(name, body)


def probe_dreamy_meta_persist(base=None):
    """DESIGN-v2 Between runs: petals earned in a run (floor(score/10) + flowers) and a
    skin bought in the Garden Shop (keyboard only) are still there after a reload."""
    name = "dreamy-garden v2: petals and the bought skin persist across a reload"

    def body(page):
        _dreamy_reload(page, clear_meta=True)
        _dreamy_start_mode(page, "zen")
        page.evaluate("() => { gs.score = 2000; }")
        page.keyboard.press("p")
        page.wait_for_timeout(80)
        page.focus("#secondary-btn")          # "End run" on the pause screen
        page.keyboard.press("Enter")
        page.wait_for_timeout(80)
        earned = page.evaluate("() => ({petals: meta.petals, phase: gs.phase, flowers: gs.flowersGrown})")
        page.focus("#shop-btn")
        page.keyboard.press("Enter")
        page.focus('#shop-list [data-skin="strawberry"]')
        page.keyboard.press("Enter")
        page.keyboard.press("Escape")
        _dreamy_reload(page)
        after = page.evaluate("() => ({petals: meta.petals, skin: meta.skin, owned: meta.owned})")
        want = earned["petals"] - 150
        ok = (earned["petals"] == 200 + earned["flowers"] and earned["phase"] == "idle"
              and after["skin"] == "strawberry" and after["petals"] == want and "strawberry" in after["owned"])
        report(name, "OK" if ok else "DEFECT", f"after the run {earned}; after buying and a reload {after} (want {want} petals)")
    _dreamy_v2(name, body)


def probe_dreamy_panels(base=None):
    """DESIGN-v2 Rules held: the Garden Shop, Dream Journal and stage select open with
    the keyboard, take focus, keep Tab inside, close on Escape and give focus back."""
    name = "dreamy-garden v2: shop, journal and stage panels open/close by keyboard, focus returned"

    def body(page):
        rows = []
        for btn, panel in [("shop-btn", "shop-panel"), ("journal-btn", "journal-panel"), ("stage-btn", "stage-panel")]:
            page.focus(f"#{btn}")
            page.keyboard.press("Enter")
            page.wait_for_timeout(60)
            opened = page.evaluate(f"() => ({{shown: !document.getElementById('{panel}').hidden, focusInside: document.getElementById('{panel}').contains(document.activeElement)}})")
            for _ in range(8):
                page.keyboard.press("Tab")
            trapped = page.evaluate(f"() => document.getElementById('{panel}').contains(document.activeElement)")
            page.keyboard.press("Escape")
            page.wait_for_timeout(60)
            closed = page.evaluate(f"() => ({{hidden: document.getElementById('{panel}').hidden, focus: document.activeElement && document.activeElement.id, phase: gs.phase}})")
            good = opened["shown"] and opened["focusInside"] and trapped and closed["hidden"] and closed["focus"] == btn and closed["phase"] == "idle"
            rows.append((btn, good, {**opened, "trapped": trapped, **closed}))
        ok = all(r[1] for r in rows)
        report(name, "OK" if ok else "DEFECT", "; ".join(f"{b}: {d}" for b, _, d in rows))
    _dreamy_v2(name, body)


# Records what the canvas draws: roundRect boxes (HUD pills are rounded boxes at
# least 40 px wide and 10-40 px tall; mushroom stems are ~6 px, the board is 500 px)
# and fillText strings. Installed before any page script.
CANVAS_SPY_JS = r"""
(() => {
  const log = window.__lsCanvas = {rects: [], texts: []};
  const P = CanvasRenderingContext2D.prototype;
  const rr = P.roundRect, ft = P.fillText;
  P.roundRect = function (x, y, w, h, ...r) { if (window.__lsSpy) log.rects.push([x, y, w, h]); return rr.call(this, x, y, w, h, ...r); };
  P.fillText = function (t, ...a) { if (window.__lsSpy) log.texts.push(String(t)); return ft.call(this, t, ...a); };
})();
"""

# Puts every HUD element on: all six power-ups, a combo, the butterfly and a banner,
# draws a few frames with the spy on, and lists the gameplay cells of the board.
HUD_SCENE_JS = r"""async ({mode, stage, date}) => {
  if (date) window.todayKey = () => date;
  meta.unlocked = 11;
  startRun(mode, stage);
  await new Promise(r => setTimeout(r, 120));
  gs.activePowers = [0,1,2,3,4,5].map(t => ({type: t, expiresAt: gs.clock + 60000}));
  gs.combo = 4; gs.lastEatAt = gs.clock;
  gs.morph = {stage: 'fly', until: gs.clock + 60000};
  showBanner('🌟 Banner test');
  gs.powerup = {x: 0, y: 0, type: 0, spawnedAt: gs.clock};
  window.__lsCanvas.rects = []; window.__lsCanvas.texts = [];
  window.__lsSpy = true;
  await new Promise(r => setTimeout(r, 150));
  window.__lsSpy = false;
  const cells = [];
  for (const b of gs.level.blocks) cells.push(['block', b.x, b.y]);
  for (const p of gs.level.portals) { cells.push(['portal', p.a.x, p.a.y]); cells.push(['portal', p.b.x, p.b.y]); }
  for (const y of gs.level.waterRows) for (let x = 0; x < 20; x++) cells.push(['lily path', x, y]);
  if (gs.snail) cells.push(['snail', gs.snail.x, gs.snail.y]);
  for (const c of gs.crystals) cells.push(['crystal', c.x, c.y]);
  cells.push(['food', gs.food.x, gs.food.y]);
  cells.push(['power-up', gs.powerup ? gs.powerup.x : -1, gs.powerup ? gs.powerup.y : -1]);
  const cv = document.getElementById('gameCanvas').getBoundingClientRect();
  const hud = [...document.querySelectorAll('.run-hud .hud-chip, .run-event')]
    .filter(e => !e.hidden && e.getBoundingClientRect().height > 0)
    .map(e => { const r = e.getBoundingClientRect(); return {id: e.id || e.className, over: r.left < cv.right && r.right > cv.left && r.top < cv.bottom && r.bottom > cv.top}; });
  const result = {rects: window.__lsCanvas.rects, texts: [...new Set(window.__lsCanvas.texts)], cells, hud, phase: gs.phase};
  gs.phase = 'idle'; showScreen('start');
  return result;
}"""

HUD_WORDS = ("Combo", "Butterfly", "Cocoon", "SPEED", "GHOST", "WRAP", "MAGNET", "SLOW-MO", "BLOOM", "Banner test")


def probe_dreamy_hud_clear(base=None):
    """Coordinator review of 85474a4: the combo, power-up and butterfly pills (and the
    banner) were drawn on the board, over cells that block (clouds on 4-2), so a player
    could die on a tile they could not see. For all 12 Journey stages and 3 Daily
    seeds, with every HUD element switched on: the canvas must draw no HUD pill and no
    HUD text, and the HUD shown in the page must lie outside the canvas. A pill found
    on the canvas is reported with the gameplay cells it covers."""
    name = "dreamy-garden v2: no HUD pill covers the board (12 stages, 3 daily seeds)"
    ext = ext_dir("dreamy")
    with launch(ext) as ctx:
        ext_id = any_extension_id(ctx)
        page = ctx.new_page()
        page.add_init_script(CANVAS_SPY_JS)
        page.goto(f"chrome-extension://{ext_id}/newtab.html", wait_until="load")
        page.wait_for_function(READY_JS, timeout=5000)
        page.bring_to_front()
        scenes = [("journey", i, None) for i in range(12)] + [("daily", 0, d) for d in ("2026-12-06", "2026-12-07", "2027-01-15")]
        bad, worst = [], None
        for mode, stage, date in scenes:
            r = page.evaluate(HUD_SCENE_JS, {"mode": mode, "stage": stage, "date": date})
            pills = sorted({tuple(round(v) for v in q) for q in r["rects"] if q[2] >= 40 and 10 <= q[3] <= 40})
            words = [t for t in r["texts"] if any(w in t for w in HUD_WORDS)]
            covered = sorted({f"{k}({x},{y})" for p in pills for k, x, y in r["cells"]
                              if x * 25 < p[0] + p[2] and x * 25 + 25 > p[0] and y * 25 < p[1] + p[3] and y * 25 + 25 > p[1]})
            over = [h["id"] for h in r["hud"] if h["over"]]
            tag = f"{mode} {stage + 1 if mode == 'journey' else date}"
            # the fixed build must still show the HUD (power-ups, combo, butterfly), in the page
            if pills or words or over or len(r["hud"]) < 3:
                bad.append(tag)
                if worst is None or len(covered) > len(worst[1]):
                    worst = (tag, covered, len(pills), words[:3], over)
        if bad:
            t, cov, n, w, o = worst
            report(name, "DEFECT", f"{len(bad)}/{len(scenes)} boards draw HUD on the canvas; worst {t}: {n} pills, text {w}, page HUD over canvas {o}, covering {len(cov)} gameplay cells e.g. {cov[:6]}")
        else:
            report(name, "OK", f"{len(scenes)}/{len(scenes)} boards: 0 HUD pills and 0 HUD texts drawn on the canvas; the page HUD lies outside the canvas")


PROBES = {
    "porn-hosts": probe_porn_hosts_only,
    "porn-delete": probe_porn_delete_all,
    "porn-count": probe_porn_counts_network_block,
    "porn-open-tab": probe_porn_open_tab,
    "porn-prefix": probe_porn_prefix_rules,
    "porn-detect": probe_porn_web_detect,
    "porn-pause": probe_porn_pause_restart,
    "porn-journal": probe_porn_journal,
    "porn-bypass": probe_porn_bypass_honest,
    "porn-popup": probe_porn_popup,
    "flappy-medal": probe_flappy_medal,
    "flappy-streak": probe_flappy_streak_once,
    "flappy-day": probe_flappy_local_day,
    "flappy-music-hidden": probe_flappy_music_hidden,
    "flappy-music-memory": probe_flappy_music_memory,
    "flappy-loop": probe_flappy_loop_hidden,
    "dreamy-idle": probe_dreamy_idle_loop,
    "dreamy-hidden": probe_dreamy_hidden_loop,
    "dreamy-motion": probe_dreamy_reduced_motion,
    "dreamy-overlay": probe_dreamy_stale_overlay,
    "dreamy-modes": probe_dreamy_modes,
    "dreamy-zen-trim": probe_dreamy_zen_trim,
    "dreamy-journey-clear": probe_dreamy_journey_clear,
    "dreamy-combo": probe_dreamy_combo,
    "dreamy-butterfly": probe_dreamy_butterfly,
    "dreamy-meta": probe_dreamy_meta_persist,
    "dreamy-panels": probe_dreamy_panels,
    "dreamy-hud": probe_dreamy_hud_clear,
    "cooked-mascot": probe_cooked_mascot_case,
    "cooked-badge": probe_cooked_badge_restart,
    "cooked-day": probe_cooked_local_day,
    "cooked-wake": probe_cooked_cold_wake,
}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("names", nargs="*")
    ap.add_argument("--use", action="append", default=[], metavar="KEY=DIR")
    a = ap.parse_args()
    for u in a.use:
        k, v = u.split("=", 1)
        OVERRIDE[k] = Path(v).resolve()
    names = a.names or list(PROBES)
    # A bare extension key (porn, flappy, dreamy, cooked) runs all of its probes.
    names = [k for n in names for k in ([n] if n in PROBES else [p for p in PROBES if p.startswith(n + "-")] or [n])]
    for n in names:
        try:
            PROBES[n]()
        except Exception as e:  # noqa: BLE001
            report(n, "SKIP", f"probe crashed: {type(e).__name__}: {str(e)[:200]}")
    bad = sum(1 for _, v, _ in RESULTS if v == "DEFECT")
    print(f"\n{bad} defect(s), {sum(1 for _, v, _ in RESULTS if v == 'OK')} ok, {sum(1 for _, v, _ in RESULTS if v == 'SKIP')} skipped")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
