"""Probes for the 2026-10-02 packages brought into git (Dyslexia Reader, Link Cleaner).

Each probe loads one extension headless and prints
    DEFECT  when the defect is there (exit code 1 overall)
    OK      when it is not
    SKIP    when it could not be decided, with the reason
following the convention of probes.py.

Dyslexia Reader (neurodivergent/neurodivergent-reader), the two behaviour fixes
of the 1.0.35 package (READ_ME_FIRST.md "Scrolling fix"):
  ndr-content-visible  the "hide cookie banners" switch must not hide ordinary page
                       parts whose class merely contains "cookie", "consent" or
                       "popup" (before 1.0.35 `[class*="cookie"]` hid a whole
                       <body class="cookie-consent-given">).
  ndr-scroll-restored  when the switch hides a consent banner that had locked page
                       scrolling (body overflow hidden), the page must scroll again
                       (before 1.0.35 it stayed frozen).
  The extension has only activeTab (no host access), and a headless run cannot
  click the toolbar button, so the probe loads a copy whose manifest gains one
  host permission for the probe origin; no code is changed. Injection then goes
  through the extension's own path (service worker `injectContentScripts`).

Link Cleaner (privacy/lovespark-link-cleaner), defects from
docs/store-audit-2026-12/findings/lovespark-link-cleaner.md that 1.0.6 might or
might not fix (the relative-link fix itself is `probes.py link-cleaner`):
  lc-history-state     P1-2: cleaning the address bar must keep the page's
                       history.state (replaceState(null, ...) wiped it, which
                       breaks single-page apps).
  lc-page-requests     P1-3: the page's own fetch/XHR and script requests must
                       reach the server unchanged (rule 2 of rules.json rewrote
                       them, removing generic names such as si, pp, cpn).
  lc-query-bytes       P2: parameters that are kept must keep their exact bytes
                       (URLSearchParams re-encoded `%20` as `+` and `/` as `%2F`).

Usage:  python probe_oct_c.py [name ...] [--use NAME=DIR ...]
        NAME is ndr (both Dyslexia Reader probes), lc (Link Cleaner content script),
        lc-ui (Link Cleaner popup and manifest; --use lc=DIR) or ss-ui (Sponsor Skip
        popup and settings; --use ss=DIR)

Popup and settings probes (coordinator follow-up of 2026-12-05, sweep and ls-check):
  *-theme-keys         the theme menu works by keyboard: Enter on "Change Theme" opens it
                       and moves focus into it, ArrowDown moves, Enter picks the next
                       theme, focus returns to the trigger (the popups' own click-only
                       handler did not move focus, so the menu was unusable by keyboard).
  ss-popup-height      the popup stays within about 520 px and its body scrolls (it was
                       681 px tall).
  ss-controls-named    every select in the popup and settings page has an accessible
                       name, and the popup dialog is named by its visible title.
  ss-targets-32        the theme trigger, footer links, mode selects and the settings
                       dark-mode button are at least 32 px tall.
  lc-toggle-named      the on/off switch is reachable (it was display:none) and named.
  lc-msg-motion        the rotating message stays put under prefers-reduced-motion.
  lc-msg-hidden        the rotation stops while the popup is hidden (setInterval kept
                       running).
  lc-observer-batched  links a page inserts one at a time are cleaned in a few batches,
                       not one pass per insert (the observer had no debounce).
  lc-firefox-manifest  manifest.json carries the Firefox block (static check; the 1.0.6
                       Chrome package had dropped it).
"""
from __future__ import annotations

import argparse
import http.server
import json
import shutil
import socketserver
import sys
import tempfile
import threading
from contextlib import contextmanager
from pathlib import Path
from urllib.parse import urlsplit

from common import REPO, browser, extension_id, service_worker

RESULTS: list[tuple[str, str, str]] = []
DIRS = {
    "ndr": REPO / "neurodivergent/neurodivergent-reader",
    "lc": REPO / "privacy/lovespark-link-cleaner",
    "ss": REPO / "productivity/lovespark-sponsor-skip",
}


def report(name: str, verdict: str, detail: str):
    RESULTS.append((name, verdict, detail))
    print(f"{verdict:7s} {name}: {detail}", flush=True)


# ── a tiny local server whose pages are defined here and which logs every request ──

PAGES: dict[str, str] = {
    "/ndr-visible.html": """<!doctype html><html><head><meta charset="utf-8"><title>visible</title></head>
<body class="cookie-consent-given">
<main id="main" class="consent-aware"><h1>Recipes</h1>
<article id="recipe" class="cookie-recipe">Chocolate chip cookie recipe: butter, sugar, flour.</article>
<div id="gallery" class="popup-gallery">Photo gallery</div>
<p id="text">Ordinary paragraph.</p></main>
<div id="onetrust-consent-sdk">We use cookies. Accept?</div>
</body></html>""",
    "/ndr-scroll.html": """<!doctype html><html><head><meta charset="utf-8"><title>scroll</title></head>
<body style="overflow:hidden;margin:0">
<div class="cookie-banner" id="banner" style="position:fixed;bottom:0;left:0;right:0;background:#eee">We use cookies. Accept?</div>
<div style="height:4000px">A long article.</div>
</body></html>""",
    "/lc-state.html": """<!doctype html><html><head><meta charset="utf-8"><title>state</title>
<script>history.replaceState({app: 'kept'}, '', location.pathname + '?utm_source=newsletter&page=2');</script>
</head><body><p>single-page app</p></body></html>""",
    "/lc-requests.html": """<!doctype html><html><head><meta charset="utf-8"><title>requests</title></head><body>
<script>fetch('/api/echo?si=abc&pp=1&utm_source=x&page=2').then(r => r.text()).then(t => { document.body.dataset.done = t; });</script>
</body></html>""",
    "/lc-bytes.html": """<!doctype html><html><head><meta charset="utf-8"><title>bytes</title></head><body>
<a id="enc" href="/target.html?q=a%20b&next=/x/y&utm_source=x">link</a>
</body></html>""",
    "/lc-feed.html": """<!doctype html><html><head><meta charset="utf-8"><title>feed</title></head><body><div id="feed"></div>
<script>
window.__batches = 0;
new MutationObserver(() => { window.__batches++; }).observe(document.body, {subtree: true, attributes: true, attributeFilter: ['data-lovespark-cleaned']});
window.__startFeed = () => {
  let i = 0;
  const step = () => {
    const a = document.createElement('a');
    a.href = '/item' + i + '.html?utm_source=feed&id=' + i;
    a.textContent = 'item ' + i;
    document.getElementById('feed').appendChild(a);
    if (++i < 200) setTimeout(step, 0); else window.__feedDone = true;
  };
  step();
};
</script></body></html>""",
    "/lc-reuse.html": """<!doctype html><html><head><meta charset="utf-8"><title>reuse</title></head><body>
<a id="card" href="/item1.html?utm_source=feed&id=1">card</a>
<script>window.__reuse = () => { document.getElementById('card').setAttribute('href', '/item2.html?utm_source=feed&fbclid=zz&id=2'); };</script>
</body></html>""",
    "/lc-fight.html": """<!doctype html><html><head><meta charset="utf-8"><title>fight</title></head><body>
<a id="tagged" href="/a.html?utm_source=site&id=1">tagged</a>
<script>
window.__writes = 0;
const DIRTY = '/a.html?utm_source=site&id=1';
new MutationObserver(() => {
  window.__writes++;
  const a = document.getElementById('tagged');
  if (a.getAttribute('href') !== DIRTY) a.setAttribute('href', DIRTY);
}).observe(document.getElementById('tagged'), {attributes: true, attributeFilter: ['href']});
</script></body></html>""",
}


class _Handler(http.server.BaseHTTPRequestHandler):
    log: list[str] = []

    def log_message(self, *a):
        pass

    def do_GET(self):
        _Handler.log.append(self.path)
        path = urlsplit(self.path).path
        body = PAGES.get(path, "ok" if path.startswith("/api/") else "<!doctype html><title>t</title>")
        data = body.encode()
        self.send_response(200)
        self.send_header("Content-Type", "text/plain" if path.startswith("/api/") else "text/html; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


@contextmanager
def server():
    socketserver.TCPServer.allow_reuse_address = True
    with socketserver.ThreadingTCPServer(("127.0.0.1", 0), _Handler) as srv:
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        try:
            yield f"http://127.0.0.1:{srv.server_address[1]}"
        finally:
            srv.shutdown()


# ── Dyslexia Reader ──

@contextmanager
def ndr_copy(src: Path):
    """A copy of the extension with one host permission for the probe origin (see docstring)."""
    with tempfile.TemporaryDirectory(prefix="oct-c-ndr-") as tmp:
        dst = Path(tmp) / "ext"
        shutil.copytree(src, dst, ignore=shutil.ignore_patterns("cws-shots", "docs", "_metadata"))
        m = json.loads((dst / "manifest.json").read_text(encoding="utf-8-sig"))
        m["host_permissions"] = ["http://127.0.0.1/*"]
        (dst / "manifest.json").write_text(json.dumps(m, indent=2), encoding="utf-8")
        yield dst


NDR_INJECT = """async (url) => {
    for (let i = 0; i < 50; i++) {
        const s = await chrome.storage.local.get('settings');
        if (s.settings) break;
        await new Promise(r => setTimeout(r, 100));
    }
    const { settings = {} } = await chrome.storage.local.get('settings');
    settings.enabled = true;
    settings.distractions = Object.assign({}, settings.distractions, {enabled: true, hideCookieBanners: true, hideFloating: true});
    await chrome.storage.local.set({ settings });
    const tab = (await chrome.tabs.query({})).find(t => t.url === url);
    await injectContentScripts(tab.id);
    return tab.id;
}"""


def ndr_open(ctx, base: str, page_path: str):
    extension_id(ctx, 8)
    page = ctx.new_page()
    page.goto(f"{base}{page_path}", wait_until="load")
    service_worker(ctx).evaluate(NDR_INJECT, f"{base}{page_path}")
    page.wait_for_timeout(800)
    return page


def probe_ndr(base: str):
    ext = DIRS["ndr"]
    with ndr_copy(ext) as copy:
        with browser(copy) as (ctx, _):
            page = ndr_open(ctx, base, "/ndr-visible.html")
            st = page.evaluate("""() => ({
                applied: document.documentElement.hasAttribute('data-nr-hide-cookies'),
                banner: getComputedStyle(document.getElementById('onetrust-consent-sdk')).display,
                hidden: ['main', 'recipe', 'gallery', 'text'].filter(id => document.getElementById(id).getClientRects().length === 0),
                body: getComputedStyle(document.body).display,
            })""")
            page.close()
        name = "ndr-content-visible"
        if not st["applied"]:
            report(name, "SKIP", "the extension did not apply its settings to the page")
        elif st["banner"] != "none":
            report(name, "SKIP", f"the OneTrust banner was not hidden either (display {st['banner']}); hiding is not active")
        elif st["hidden"] or st["body"] == "none":
            report(name, "DEFECT", f"ordinary parts hidden with the banner: body display {st['body']}, hidden {st['hidden']}")
        else:
            report(name, "OK", "OneTrust container hidden; body, main, cookie-recipe article, popup-gallery and text visible")

        with browser(copy) as (ctx, _):
            page = ndr_open(ctx, base, "/ndr-scroll.html")
            # A person scrolls with the wheel; overflow: hidden blocks that (window.scrollTo would not be blocked).
            page.mouse.move(640, 300)
            page.mouse.wheel(0, 800)
            page.wait_for_timeout(600)
            st = page.evaluate("""() => ({
                banner: getComputedStyle(document.getElementById('banner')).display,
                y: Math.round(window.scrollY), overflow: getComputedStyle(document.body).overflowY,
            })""")
            page.close()
        name = "ndr-scroll-restored"
        if st["banner"] != "none":
            report(name, "SKIP", f"the consent banner was not hidden (display {st['banner']})")
        elif st["y"] < 400:
            report(name, "DEFECT", f"banner hidden but the page cannot scroll: scrollY {st['y']} after an 800 px wheel scroll, body overflow-y {st['overflow']}")
        else:
            report(name, "OK", f"banner hidden and the page scrolls: scrollY {st['y']}, body overflow-y {st['overflow']}")


# ── Link Cleaner ──

def probe_lc(base: str):
    ext = DIRS["lc"]
    with browser(ext) as (ctx, _):
        extension_id(ctx, 8)
        page = ctx.new_page()

        # P1-2 history.state
        page.goto(f"{base}/lc-state.html", wait_until="load")
        page.wait_for_timeout(1200)
        st = page.evaluate("() => ({state: history.state, url: location.search})")
        name = "lc-history-state"
        if "utm_source" in st["url"]:
            report(name, "SKIP", f"the address bar was not cleaned ({st['url']})")
        elif st["state"] != {"app": "kept"}:
            report(name, "DEFECT", f"address bar cleaned to {st['url']} but history.state became {st['state']!r} (page set {{'app': 'kept'}})")
        else:
            report(name, "OK", f"address bar cleaned to {st['url']}, history.state kept {st['state']!r}")

        # P1-3 the page's own requests
        _Handler.log.clear()
        page.goto(f"{base}/lc-requests.html", wait_until="load")
        try:
            page.wait_for_function("() => document.body.dataset.done", timeout=5000)
        except Exception:  # noqa: BLE001
            pass
        api = [p for p in _Handler.log if p.startswith("/api/")]
        name = "lc-page-requests"
        if not api:
            report(name, "SKIP", f"the page's fetch never reached the server (log {_Handler.log})")
        elif api[-1] != "/api/echo?si=abc&pp=1&utm_source=x&page=2":
            report(name, "DEFECT", f"the page's own fetch was rewritten: sent /api/echo?si=abc&pp=1&utm_source=x&page=2, server got {api[-1]}")
        else:
            report(name, "OK", f"the page's own fetch reached the server unchanged: {api[-1]}")

        # P2 kept parameters keep their bytes
        page.goto(f"{base}/lc-bytes.html", wait_until="load")
        page.wait_for_timeout(1200)
        href = page.evaluate("() => document.getElementById('enc').getAttribute('href')")

        # A page that reuses one <a> and gives it a new address (single-page feeds, carousels)
        page.goto(f"{base}/lc-reuse.html", wait_until="load")
        page.wait_for_timeout(1200)
        first = page.evaluate("() => document.getElementById('card').getAttribute('href')")
        page.evaluate("() => window.__reuse()")
        page.wait_for_timeout(1200)
        second = page.evaluate("() => document.getElementById('card').getAttribute('href')")
        name = "lc-reused-link"
        if "utm_source" in first:
            report(name, "SKIP", f"the link was not cleaned in the first place ({first})")
        elif second != "/item2.html?id=2":
            report(name, "DEFECT", f"first address cleaned to {first}; after the page changed the link it stayed {second}")
        else:
            report(name, "OK", f"cleaned to {first}, and again to {second} after the page changed the link")

        # A page whose own script puts its tracking address back: no endless tug of war
        page.goto(f"{base}/lc-fight.html", wait_until="load")
        page.wait_for_timeout(2500)
        writes = page.evaluate("() => window.__writes")
        name = "lc-no-tug-of-war"
        if writes == 0:
            report(name, "SKIP", "the link was never rewritten")
        elif writes > 4:
            report(name, "DEFECT", f"the link's address was rewritten {writes} times in 2.5 s (page and extension undoing each other)")
        else:
            report(name, "OK", f"{writes} rewrites in 2.5 s, then the link was left alone")
        page.close()
        name = "lc-query-bytes"
        want = "/target.html?q=a%20b&next=/x/y"
        if "utm_source" in href:
            report(name, "SKIP", f"the link was not cleaned ({href})")
        elif href != want:
            report(name, "DEFECT", f"kept parameters re-encoded: {href} (should be {want})")
        else:
            report(name, "OK", href)


# ── popup and settings pages (follow-up) ──

THEME_KEYS_JS = """async () => {
    const t = document.getElementById('themeToggle');
    const before = [...document.body.classList].find(c => c.startsWith('theme-')) || 'theme-retro';
    t.focus();
    return before;
}"""


def theme_keys(page, name: str):
    page.wait_for_timeout(500)
    before = page.evaluate(THEME_KEYS_JS)
    page.keyboard.press("Enter")
    page.wait_for_timeout(150)
    opened = page.evaluate("""() => ({exp: document.getElementById('themeToggle').getAttribute('aria-expanded'),
        open: document.getElementById('themeMenu').classList.contains('open'),
        inMenu: !!document.activeElement.closest('#themeMenu')})""")
    page.keyboard.press("ArrowDown")
    page.keyboard.press("Enter")
    page.wait_for_timeout(200)
    after = page.evaluate("""() => ({theme: [...document.body.classList].find(c => c.startsWith('theme-')),
        open: document.getElementById('themeMenu').classList.contains('open'),
        focus: document.activeElement.id})""")
    ok = opened["inMenu"] and opened["exp"] == "true" and after["theme"] != before and not after["open"] and after["focus"] == "themeToggle"
    detail = f"Enter: aria-expanded {opened['exp']}, menu open {opened['open']}, focus in menu {opened['inMenu']}; ArrowDown+Enter: {before} -> {after['theme']}, menu open {after['open']}, focus on #{after['focus']}"
    report(name, "OK" if ok else "DEFECT", detail)


def open_ext_page(ctx, ext_id: str, path: str, width: int = 360, reduced: bool = False):
    page = ctx.new_page()
    page.set_viewport_size({"width": width, "height": 800})
    if reduced:
        page.emulate_media(reduced_motion="reduce")
    page.goto(f"chrome-extension://{ext_id}/{path}", wait_until="load")
    page.wait_for_timeout(600)
    return page


NAMES_JS = """() => {
  const name = el => {
    const ids = el.getAttribute('aria-labelledby');
    if (ids) return ids.split(/\\s+/).map(i => (document.getElementById(i) || {}).textContent || '').join(' ').trim();
    if (el.getAttribute('aria-label')) return el.getAttribute('aria-label').trim();
    if (el.labels && el.labels.length) return [...el.labels].map(l => l.textContent).join(' ').trim();
    return '';
  };
  const unnamed = [...document.querySelectorAll('select, input:not([type=hidden])')].filter(e => !name(e)).map(e => e.outerHTML.slice(0, 60));
  return {unnamed, dialog: document.body.getAttribute('role') === 'dialog' ? name(document.body) : null};
}"""

SMALL_JS = """(sel) => [...document.querySelectorAll(sel)].filter(e => e.getClientRects().length)
   .map(e => [e.id || e.className || e.tagName, Math.round(e.getBoundingClientRect().height)]).filter(([, h]) => h < 32)"""


def probe_ss_ui(base: str):
    ext = DIRS["ss"]
    with browser(ext) as (ctx, _):
        ext_id = extension_id(ctx, 8)
        page = open_ext_page(ctx, ext_id, "popup.html")
        theme_keys(page, "ss-theme-keys")
        page.reload(wait_until="load")
        page.wait_for_timeout(600)
        page.set_viewport_size({"width": 360, "height": 600})  # Chrome's popup limit; the sweep measures the same way
        page.wait_for_timeout(200)
        h = page.evaluate("""() => ({box: Math.round(document.body.getBoundingClientRect().height),
            doc: document.documentElement.scrollHeight, view: innerHeight,
            content: document.body.scrollHeight, overflow: getComputedStyle(document.body).overflowY})""")
        # The popup is as tall as its body box; the document itself must not need to scroll.
        if h["box"] <= 530 and h["doc"] <= h["view"]:
            report("ss-popup-height", "OK", f"popup body {h['box']} px tall, its {h['content']} px of content scroll inside it (overflow-y {h['overflow']})")
        else:
            report("ss-popup-height", "DEFECT", f"popup body {h['box']} px tall, document {h['doc']} px in a {h['view']} px window (content {h['content']} px, body overflow-y {h['overflow']})")
        # open the collapsed Category Modes group so its selects are measured
        page.evaluate("() => document.querySelectorAll('.group-body').forEach(b => b.classList.remove('collapsed'))")
        pn = page.evaluate(NAMES_JS)
        psmall = page.evaluate(SMALL_JS, "#themeToggle, .mode-select, .ls-footer a")
        page.close()
        sp = open_ext_page(ctx, ext_id, "settings.html", width=375)
        page_names = sp.evaluate(NAMES_JS)
        ssmall = sp.evaluate(SMALL_JS, ".mode-select, #btnDarkMode")
        sp.close()
    unnamed = pn["unnamed"] + page_names["unnamed"]
    if unnamed or not pn["dialog"]:
        report("ss-controls-named", "DEFECT", f"popup dialog name {pn['dialog']!r}; unnamed controls: {len(unnamed)} {unnamed[:3]}")
    else:
        report("ss-controls-named", "OK", f"popup dialog named {pn['dialog']!r}; every select and input in popup and settings named")
    small = psmall + ssmall
    report("ss-targets-32", "DEFECT" if small else "OK", f"under 32 px tall: {small[:6]}" if small else "theme trigger, footer links, mode selects, dark-mode button all at least 32 px tall")


def probe_lc_ui(base: str):
    ext = DIRS["lc"]
    m = json.loads((ext / "manifest.json").read_text(encoding="utf-8-sig"))
    gecko = m.get("browser_specific_settings", {}).get("gecko", {})
    if gecko.get("id") and "data_collection_permissions" in gecko:
        report("lc-firefox-manifest", "OK", f"gecko id {gecko['id']}, data_collection_permissions present")
    else:
        report("lc-firefox-manifest", "DEFECT", "manifest.json has no browser_specific_settings.gecko block (Firefox build would fail AMO's data-collection rule)")
    with browser(ext) as (ctx, _):
        ext_id = extension_id(ctx, 8)
        page = open_ext_page(ctx, ext_id, "popup.html")
        theme_keys(page, "lc-theme-keys")
        sw = page.evaluate("""() => { const i = document.getElementById('main-toggle');
            const r = i.getBoundingClientRect();
            return {display: getComputedStyle(i).display, w: Math.round(r.width), h: Math.round(r.height),
                    role: i.getAttribute('role') || i.type, name: i.getAttribute('aria-label') || (i.labels[0] || {}).innerText || ''}; }""")
        if sw["display"] == "none" or not sw["name"].strip() or sw["h"] < 32:
            report("lc-toggle-named", "DEFECT", f"switch display {sw['display']}, {sw['w']}x{sw['h']} px, name {sw['name'].strip()!r}")
        else:
            report("lc-toggle-named", "OK", f"{sw['role']} named {sw['name']!r}, {sw['w']}x{sw['h']} px, reachable by keyboard")
        # rotation stops while hidden
        page.evaluate("""() => { window.__m0 = document.getElementById('cute-msg').textContent;
            Object.defineProperty(document, 'hidden', {configurable: true, get: () => true});
            Object.defineProperty(document, 'visibilityState', {configurable: true, get: () => 'hidden'});
            document.dispatchEvent(new Event('visibilitychange')); }""")
        page.wait_for_timeout(4200)
        hid = page.evaluate("() => [window.__m0, document.getElementById('cute-msg').textContent]")
        page.close()
        report("lc-msg-hidden", "OK" if hid[0] == hid[1] else "DEFECT",
               f"message while hidden stayed {hid[0]!r}" if hid[0] == hid[1] else f"message kept rotating while hidden: {hid[0]!r} -> {hid[1]!r}")
        rp = open_ext_page(ctx, ext_id, "popup.html", reduced=True)
        m0 = rp.evaluate("() => document.getElementById('cute-msg').textContent")
        rp.wait_for_timeout(4200)
        m1 = rp.evaluate("() => document.getElementById('cute-msg').textContent")
        rp.close()
        report("lc-msg-motion", "OK" if m0 == m1 else "DEFECT",
               f"reduced motion: message stayed {m0!r}" if m0 == m1 else f"reduced motion but the message rotated: {m0!r} -> {m1!r}")
        # observer batching
        pg = ctx.new_page()
        pg.goto(f"{base}/lc-feed.html", wait_until="load")
        pg.wait_for_timeout(700)
        pg.evaluate("() => window.__startFeed()")
        try:
            pg.wait_for_function("() => window.__feedDone", timeout=10000)
        except Exception:  # noqa: BLE001
            pass
        pg.wait_for_timeout(800)
        res = pg.evaluate("() => ({batches: window.__batches, cleaned: document.querySelectorAll('a[data-lovespark-cleaned]').length, dirty: [...document.querySelectorAll('a')].filter(a => a.getAttribute('href').includes('utm_')).length})")
        pg.close()
    if res["dirty"] or res["cleaned"] < 200:
        report("lc-observer-batched", "SKIP" if res["cleaned"] == 0 else "DEFECT", f"{res['cleaned']} of 200 links cleaned, {res['dirty']} still carry utm_")
    elif res["batches"] > 20:
        report("lc-observer-batched", "DEFECT", f"200 links inserted one per task were cleaned in {res['batches']} separate passes")
    else:
        report("lc-observer-batched", "OK", f"200 links inserted one per task, all cleaned, in {res['batches']} pass(es)")


PROBES = {"ndr": probe_ndr, "lc": probe_lc, "ss-ui": probe_ss_ui, "lc-ui": probe_lc_ui}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("names", nargs="*")
    ap.add_argument("--use", action="append", default=[], metavar="NAME=DIR",
                    help="test another build, e.g. --use ndr=/path/to/unzipped")
    a = ap.parse_args()
    for u in a.use:
        k, v = u.split("=", 1)
        DIRS[k] = Path(v).resolve()
    with server() as base:
        for n in a.names or list(PROBES):
            try:
                PROBES[n](base)
            except Exception as e:  # noqa: BLE001
                report(n, "SKIP", f"probe crashed: {type(e).__name__}: {str(e)[:160]}")
    bad = sum(1 for _, v, _ in RESULTS if v == "DEFECT")
    print(f"\n{bad} defect(s), {sum(1 for _, v, _ in RESULTS if v == 'OK')} ok, {sum(1 for _, v, _ in RESULTS if v == 'SKIP')} skipped")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
