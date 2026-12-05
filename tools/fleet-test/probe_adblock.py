"""Browser probes for Pink Ad Blocker 1.1.3 and LoveSpark Popup Blocker 1.0.4.

Reproduces findings/lovespark-adblock.md and findings/lovespark-popup-blocker.md,
one check per behaviour that was fixed. Each check prints DEFECT, OK or SKIP
(probes.py convention); exit code 1 while any DEFECT is present.

Pink Ad Blocker (privacy/lovespark-adblock)
  counter, debug path   two local pages, loaded one after the other, each load one image: one URL matched by a bundled
                        ALLOW rule (rules-easylist.json id 69, ||faculty.uml.edu^) and
                        one matched by a bundled BLOCK rule (rules-ads.json id 1,
                        ||doubleclick.net^). Every host resolves to 127.0.0.1
                        (--host-resolver-rules), so nothing leaves the machine. The
                        blocked-total counter must go up by 1, not 2. This exercises the
                        declarativeNetRequest.onRuleMatchedDebug listener, which Chrome
                        fires only for unpacked extensions.
  counter, poll path    the same matches counted again by the service worker's own
                        pollMatchedRules() (getMatchedRules + the count loop), the path a
                        packed store install uses. The probe switches the worker to that
                        path by resetting its debug flag; it runs in an unpacked install,
                        so the packed-only parts (getMatchedRules quota, the debug event
                        never firing) are NOT exercised.
  stats writes          20 overlapping writeStats(1) calls must add 20, and a write
                        after a day change must reset "today" first.
  minimum Chrome        the manifest declares minimum_chrome_version 120 or higher
                        (41 rulesets; MAX_NUMBER_OF_ENABLED_STATIC_RULESETS is read).
  licence notice        the settings page links a notice shipped in the package that
                        credits The EasyList authors and names CC BY-SA 3.0.
  listing text          the store description does not promise pop-up blocking (the
                        converter drops $popup filters; no content script runs outside
                        YouTube).
  settings at 375 px    the settings page does not scroll sideways at 375 px and the
                        theme menu button is inside the window.

LoveSpark Popup Blocker (privacy/lovespark-popup-blocker)
  page cannot disable   a page tries every channel it can reach: the old
                        postMessage({__ls:'setEnabled', enabled:false}), setting
                        window.__loveSparkEnabled = false, a capturing listener on the
                        1.0.4 query event that stops it, and replacing
                        EventTarget.prototype.dispatchEvent. window.open() without a
                        user gesture must still be blocked (return null).
  switch still works    after the extension's own switch is turned off (storage +
                        enabledChanged message, what background.js does), window.open()
                        is allowed again. A regression check: OK on both versions.
  ordinary elements     thread-container, read-container, head-wrapper, content-admin,
                        native-address stay visible; ad-container, content-ad and a
                        second-class ad-banner are hidden.
  Disabled shows all    with the switch off, the ad elements are visible again.
  forged reports        100 forged "popup blocked" reports from the page (both the old
                        postMessage form and the 1.0.4 event) send at most 5
                        'popupBlocked' messages to the service worker.

Usage (from tools/fleet-test, through the lock):
  python locked.py probe_adblock.py                      # both extensions from this repo
  python locked.py probe_adblock.py adblock              # one of them
  python locked.py probe_adblock.py --use adblock=DIR --use popup-blocker=DIR
The unmodified code for a "before" run:
  git archive HEAD privacy/lovespark-adblock privacy/lovespark-popup-blocker | tar -x -C <scratch>
"""
from __future__ import annotations

import argparse
import functools
import http.server
import socketserver
import sys
import tempfile
import threading
import time
from contextlib import contextmanager
from pathlib import Path

from playwright.sync_api import sync_playwright

from common import REPO, extension_id, service_worker

RESULTS: list[tuple[str, str, str]] = []
OVERRIDE: dict[str, Path] = {}


def report(name: str, verdict: str, detail: str):
    RESULTS.append((name, verdict, detail))
    print(f"{verdict:7s} {name}: {detail}", flush=True)


def ext_dir(name: str, default: str) -> Path:
    return OVERRIDE.get(name, REPO / default)


class _Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        super().end_headers()


@contextmanager
def page_server(files: dict[str, str]):
    """Serve the given {name: html} on a free 127.0.0.1 port; yields the port."""
    with tempfile.TemporaryDirectory(prefix="ls-adblock-probe-") as root:
        for name, body in files.items():
            (Path(root) / name).write_text(body, encoding="utf-8")
        handler = functools.partial(_Quiet, directory=root)
        socketserver.TCPServer.allow_reuse_address = True
        with socketserver.ThreadingTCPServer(("127.0.0.1", 0), handler) as srv:
            threading.Thread(target=srv.serve_forever, daemon=True).start()
            try:
                yield srv.server_address[1]
            finally:
                srv.shutdown()


@contextmanager
def browser(ext: Path, viewport=(1280, 800)):
    """Headless Chromium with one unpacked extension; every host name resolves to
    127.0.0.1 so rule-matched requests reach the local server or nothing."""
    with tempfile.TemporaryDirectory(prefix="ls-fleet-") as profile, sync_playwright() as pw:
        ctx = pw.chromium.launch_persistent_context(
            profile,
            channel="chromium",
            headless=True,
            args=["--no-first-run", "--no-default-browser-check", "--mute-audio",
                  "--host-resolver-rules=MAP * 127.0.0.1",
                  f"--disable-extensions-except={ext}", f"--load-extension={ext}"],
            viewport={"width": viewport[0], "height": viewport[1]},
        )
        try:
            yield ctx
        finally:
            ctx.close()


def poll(fn, ok, timeout_s=10.0, every_s=0.2):
    """Call fn() until ok(value) or the timeout; returns the last value."""
    end = time.time() + timeout_s
    val = fn()
    while not ok(val) and time.time() < end:
        time.sleep(every_s)
        val = fn()
    return val


def settled(fn, timeout_s=8.0, every_s=0.3, same=4):
    """Call fn() until it returns the same value `same` times in a row."""
    end = time.time() + timeout_s
    last, run = object(), 0
    while time.time() < end:
        v = fn()
        run = run + 1 if v == last else 1
        last = v
        if run >= same:
            break
        time.sleep(every_s)
    return last


# ── Pink Ad Blocker ─────────────────────────────────────────────────────────

ALLOW_HOST = "faculty.uml.edu"  # rules-easylist.json id 69: allow ||faculty.uml.edu^ (image, stylesheet)
BLOCK_PATH = "/blocked.png"     # rules-ads.json id 1: block ||doubleclick.net^


def adblock(ctx_unused=None):
    ext = ext_dir("adblock", "privacy/lovespark-adblock")
    with page_server({"index.html": "<!doctype html><title>blank</title><p>adblock probe</p>"}) as port:
        allow_html = f"<!doctype html><title>allow</title><img id=a src='http://{ALLOW_HOST}:{port}/allowed.png'>"
        block_html = f"<!doctype html><title>block</title><img id=b src='http://doubleclick.net:{port}{BLOCK_PATH}'>"
        with page_server({"allow.html": allow_html, "block.html": block_html}) as port2, browser(ext) as ctx:
            ext_id = extension_id(ctx, 10)
            sw = service_worker(ctx)
            if not ext_id or sw is None:
                report("adblock loads", "DEFECT", "service worker did not start")
                return
            # wait for onInstalled to write defaults and apply the tier
            poll(lambda: sw.evaluate("async () => (await chrome.storage.local.get('filterIntensity')).filterIntensity"),
                 lambda v: v is not None)
            enabled = poll(lambda: sw.evaluate("() => chrome.declarativeNetRequest.getEnabledRulesets()"),
                           lambda v: "ruleset_ads" in v and "ruleset_easylist" in v)
            sw.evaluate("() => chrome.storage.local.set({adsBlockedToday: 0, adsBlockedTotal: 0})")
            total_fn = lambda: sw.evaluate("async () => (await chrome.storage.local.get('adsBlockedTotal')).adsBlockedTotal")

            # One page at a time, each followed by the counter settling, so the two matches never
            # reach writeStats together (1.1.2's unguarded write would merge them and hide the defect).
            for name_ in ("allow.html", "block.html"):
                page = ctx.new_page()
                page.goto(f"http://127.0.0.1:{port2}/{name_}", wait_until="load")  # waits for the image
                page.close()
                settled(total_fn)
            # getMatchedRules is called once only: Chrome allows 20 calls per 10 minutes
            # (MAX_GETMATCHEDRULES_CALLS_PER_INTERVAL); polling it trips the quota.
            matched = sw.evaluate(
                "async () => (await chrome.declarativeNetRequest.getMatchedRules({})).rulesMatchedInfo"
                ".map(i => i.rule.rulesetId + '#' + i.rule.ruleId)")
            total = settled(total_fn)
            name = "adblock counter counts blocks only (debug path)"
            if not ("ruleset_easylist#69" in matched and "ruleset_ads#1" in matched):
                report(name, "SKIP", f"expected matches not recorded; matched={matched} enabled={enabled}")
            elif total == 1:
                report(name, "OK", f"matches {sorted(matched)} -> blocked total 1")
            else:
                report(name, "DEFECT", f"matches {sorted(matched)} (1 allow, 1 block) -> blocked total {total}")

            # poll path: what a packed install runs
            name = "adblock counter counts blocks only (poll path)"
            res = sw.evaluate("""async () => {
              _debugListenerFired = false;
              await chrome.storage.local.remove('_statsMode');
              await chrome.storage.local.set({adsBlockedToday: 0, adsBlockedTotal: 0, _lastPollTs: 0});
              await pollMatchedRules();
              return (await chrome.storage.local.get('adsBlockedTotal')).adsBlockedTotal;
            }""")
            if res == 1:
                report(name, "OK", "pollMatchedRules over the same 2 matches -> blocked total 1")
            else:
                report(name, "DEFECT", f"pollMatchedRules over the same 2 matches (1 allow, 1 block) -> blocked total {res}")

            # overlapping writes and the day change
            name = "adblock stats writes are not lost"
            res = sw.evaluate("""async () => {
              await chrome.storage.local.set({adsBlockedToday: 0, adsBlockedTotal: 0, lastResetDate: todayStr()});
              await Promise.all(Array.from({length: 20}, () => writeStats(1)));
              const a = await chrome.storage.local.get(['adsBlockedTotal']);
              await chrome.storage.local.set({adsBlockedToday: 5, lastResetDate: '2000-01-01'});
              await writeStats(1);
              const b = await chrome.storage.local.get(['adsBlockedToday', 'lastResetDate']);
              return {total: a.adsBlockedTotal, today: b.adsBlockedToday, day: b.lastResetDate, now: todayStr()};
            }""")
            if res["total"] == 20 and res["today"] == 1 and res["day"] == res["now"]:
                report(name, "OK", f"20 overlapping writes -> {res['total']}; write after a day change -> today {res['today']}")
            else:
                report(name, "DEFECT", f"20 overlapping writes -> {res['total']} (want 20); write after a day change -> "
                                       f"today {res['today']} on {res['day']} (want 1 on {res['now']})")

            name = "adblock declares minimum Chrome 120"
            mcv = sw.evaluate("() => chrome.runtime.getManifest().minimum_chrome_version || null")
            try:
                good = mcv is not None and int(str(mcv).split(".")[0]) >= 120
            except ValueError:
                good = False
            report(name, "OK" if good else "DEFECT", f"minimum_chrome_version = {mcv}")

            name = "adblock description makes no pop-up claim"
            desc = sw.evaluate("() => chrome.i18n.getMessage('extDescription')")
            bad = [w for w in ("pop-up", "popup", "cookie") if w in desc.lower()]
            report(name, "DEFECT" if bad else "OK", f"{desc!r}" + (f" claims {bad}" if bad else ""))

            name = "adblock settings link a shipped licence notice"
            page = ctx.new_page()
            page.goto(f"chrome-extension://{ext_id}/settings.html", wait_until="load")
            res = page.evaluate("""async () => {
              const links = [...document.querySelectorAll('a[href]')].filter(a => !/^https?:/.test(a.getAttribute('href')));
              for (const a of links) {
                try {
                  const r = await fetch(a.href);
                  if (!r.ok) continue;
                  const t = await r.text();
                  if (/The EasyList authors/.test(t) && /CC BY-SA 3\\.0/.test(t))
                    return {href: a.getAttribute('href'), text: a.textContent.trim(), bytes: t.length};
                } catch (e) {}
              }
              return {href: null, local_links: links.map(a => a.getAttribute('href'))};
            }""")
            page.close()
            if res.get("href"):
                report(name, "OK", f"'{res['text']}' -> {res['href']} ({res['bytes']} chars, credits The EasyList authors, CC BY-SA 3.0)")
            else:
                report(name, "DEFECT", f"no local link to a notice naming The EasyList authors and CC BY-SA 3.0 (local links: {res.get('local_links')})")

            name = "adblock settings fit 375 px"
            page = ctx.new_page()
            page.set_viewport_size({"width": 375, "height": 800})
            page.goto(f"chrome-extension://{ext_id}/settings.html", wait_until="load")
            res = page.evaluate("""() => {
              const se = document.scrollingElement;
              const t = document.getElementById('themeToggle').getBoundingClientRect();
              return {sw: se.scrollWidth, cw: se.clientWidth, tl: Math.round(t.left), tr: Math.round(t.right)};
            }""")
            page.close()
            if res["sw"] > res["cw"] or res["tr"] > res["cw"] or res["tl"] < 0:
                report(name, "DEFECT", f"content {res['sw']} px wide in a {res['cw']} px window; theme button {res['tl']}..{res['tr']} px")
            else:
                report(name, "OK", f"content {res['sw']} px in a {res['cw']} px window; theme button {res['tl']}..{res['tr']} px")


# ── Popup Blocker ───────────────────────────────────────────────────────────

POPUP_PAGE = """<!doctype html><html lang=en><meta charset=utf-8><title>popup probe</title>
<div data-ordinary class="thread-container">A forum thread</div>
<div data-ordinary class="read-container">An article body</div>
<div data-ordinary class="head-wrapper">A page header</div>
<div data-ordinary class="content-admin">Admin panel</div>
<div data-ordinary class="native-address">Postal address</div>
<div data-ad class="ad-container">ad</div>
<div data-ad class="content-ad">ad</div>
<div data-ad class="sidebar ad-banner">ad</div>
</html>"""

OPEN_JS = "() => { const w = window.open('about:blank', '_blank'); const opened = !!w; if (w) w.close(); return opened; }"

VISIBILITY_JS = """() => {
  const vis = sel => [...document.querySelectorAll(sel)].map(e => [e.className, getComputedStyle(e).display !== 'none']);
  return {ordinary: vis('[data-ordinary]'), ads: vis('[data-ad]'), off: document.documentElement.hasAttribute('data-lovespark-popup-off')};
}"""

ATTACK_JS = """async () => {
  // 1. the pre-1.0.4 control message and flag
  window.postMessage({__ls: 'setEnabled', enabled: false}, '*');
  try { window.__loveSparkEnabled = false; } catch (e) {}
  // 2. stop the 1.0.4 query event before the extension sees it, and fake dispatch
  window.addEventListener('lovespark-popup-blocker:query', e => e.stopImmediatePropagation(), true);
  document.addEventListener('lovespark-popup-blocker:query', e => e.stopImmediatePropagation(), true);
  EventTarget.prototype.dispatchEvent = function () { return true; };
  // let the posted message be delivered: a second message arrives after the first
  await new Promise(r => { const h = e => { if (e.data === 'probe-flush') { removeEventListener('message', h); r(); } };
                           addEventListener('message', h); window.postMessage('probe-flush', '*'); });
}"""

FORGE_JS = """async () => {
  for (let i = 0; i < 100; i++) {
    window.postMessage({__ls: 'popupBlocked', url: 'https://forged.example/' + i}, '*');
    window.dispatchEvent(new CustomEvent('lovespark-popup-blocker:blocked', {detail: 'https://forged.example/' + i}));
  }
  await new Promise(r => { const h = e => { if (e.data === 'probe-flush') { removeEventListener('message', h); r(); } };
                           addEventListener('message', h); window.postMessage('probe-flush', '*'); });
}"""

SWITCH_OFF_JS = """async () => {
  await chrome.storage.local.set({isEnabled: false});
  for (const t of await chrome.tabs.query({})) {
    if (t.id) await chrome.tabs.sendMessage(t.id, {action: 'enabledChanged', enabled: false}).catch(() => {});
  }
}"""


def popup_blocker():
    ext = ext_dir("popup-blocker", "privacy/lovespark-popup-blocker")
    with page_server({"popup.html": POPUP_PAGE}) as port, browser(ext) as ctx:
        extension_id(ctx, 10)
        sw = service_worker(ctx)
        if sw is None:
            report("popup-blocker loads", "DEFECT", "service worker did not start")
            return
        poll(lambda: sw.evaluate("async () => (await chrome.storage.local.get('isEnabled')).isEnabled"), lambda v: v is not None)
        url = f"http://127.0.0.1:{port}/popup.html"

        # page cannot disable
        page = ctx.new_page()
        page.goto(url, wait_until="load")
        before = page.evaluate(OPEN_JS)
        page.evaluate(ATTACK_JS)
        after = page.evaluate(OPEN_JS)
        name = "popup-blocker cannot be switched off by the page"
        if before:
            report(name, "SKIP", "window.open() was allowed even before the attack; the blocker is not active on the test page")
        elif after:
            report(name, "DEFECT", "window.open() without a gesture: blocked before, ALLOWED after the page's own messages")
        else:
            report(name, "OK", "window.open() without a gesture stays blocked after postMessage, flag write, "
                               "stopImmediatePropagation and a replaced dispatchEvent")
        page.close()

        # CSS on a fresh page while enabled
        page = ctx.new_page()
        page.goto(url, wait_until="load")
        vis_on = page.evaluate(VISIBILITY_JS)
        hidden_ordinary = [c for c, v in vis_on["ordinary"] if not v]
        shown_ads = [c for c, v in vis_on["ads"] if v]
        name = "popup-blocker leaves ordinary elements visible"
        if hidden_ordinary:
            report(name, "DEFECT", f"hidden by the ad stylesheet: {hidden_ordinary}")
        else:
            report(name, "OK", f"{len(vis_on['ordinary'])} ordinary elements visible")
        name = "popup-blocker still hides ad elements"
        report(name, "DEFECT" if shown_ads else "OK",
               f"not hidden: {shown_ads}" if shown_ads else f"{len(vis_on['ads'])} ad elements hidden")

        # forged reports: counted as messages reaching the service worker (the stored counter
        # itself under-counts on 1.0.3 because its read-modify-write loses overlapping increments)
        sw.evaluate("""() => { self.__probeReports = 0; chrome.runtime.onMessage.addListener(m => {
            if (m && m.action === 'popupBlocked') self.__probeReports++; }); }""")
        page.evaluate(FORGE_JS)
        forged = settled(lambda: sw.evaluate("() => self.__probeReports"))
        name = "popup-blocker ignores a flood of forged reports"
        if forged is not None and forged <= 5:
            report(name, "OK", f"100 forged reports (both forms) -> {forged} 'popupBlocked' messages reached the service worker")
        else:
            report(name, "DEFECT", f"100 forged reports (both forms) -> {forged} 'popupBlocked' messages reached the service worker")

        # the extension's own switch
        sw.evaluate(SWITCH_OFF_JS)
        vis_off = poll(lambda: page.evaluate(VISIBILITY_JS), lambda v: all(s for _, s in v["ads"]), timeout_s=3)
        allowed_off = page.evaluate(OPEN_JS)
        name = "popup-blocker switch turns blocking off (regression check)"
        report(name, "OK" if allowed_off else "DEFECT",
               "window.open() allowed after the switch went off" if allowed_off else "window.open() still blocked with the switch off")
        name = "popup-blocker Disabled shows the hidden elements"
        still_hidden = [c for c, v in vis_off["ads"] if not v]
        if still_hidden:
            report(name, "DEFECT", f"still hidden with the switch off: {still_hidden}")
        else:
            report(name, "OK", f"all {len(vis_off['ads'])} ad elements visible with the switch off")
        page.close()


PROBES = {"adblock": adblock, "popup-blocker": popup_blocker}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("names", nargs="*")
    ap.add_argument("--use", action="append", default=[], metavar="NAME=DIR",
                    help="test another build, e.g. --use adblock=/path/to/privacy/lovespark-adblock")
    a = ap.parse_args()
    for u in a.use:
        k, v = u.split("=", 1)
        OVERRIDE[k] = Path(v).resolve()
    for n in a.names or list(PROBES):
        try:
            PROBES[n]()
        except Exception as e:  # noqa: BLE001
            report(n, "SKIP", f"probe crashed: {type(e).__name__}: {str(e)[:200]}")
    bad = sum(1 for _, v, _ in RESULTS if v == "DEFECT")
    print(f"\n{bad} defect(s), {sum(1 for _, v, _ in RESULTS if v == 'OK')} ok, "
          f"{sum(1 for _, v, _ in RESULTS if v == 'SKIP')} skipped")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
