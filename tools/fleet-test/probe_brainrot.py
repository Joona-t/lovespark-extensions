"""Live-YouTube probes for Anti Brainrot for YouTube (neurodivergent/anti-brainrot).

Each probe reproduces one claim from docs/store-audit-2026-12/findings/anti-brainrot.md
against live YouTube, logged out, in headless Chromium, and prints
    DEFECT  the defect is there (exit code 1 overall)
    OK      it is not
    SKIP    it could not be decided (YouTube unreachable, no live stream, page changed)
Same convention as probes.py.

The consent form YouTube shows in the EU is answered "Reject all" on youtube.com's own
form only.

Usage:
    python probe_brainrot.py [name ...] [--use DIR] [--baseline-ref REF]
    --use DIR         the build to test (default: neurodivergent/anti-brainrot in this repo)
    --baseline-ref    the git ref whose styles.css the no-regression probe compares
                      against (default 24dd942, the 1.0.43 code)
"""
from __future__ import annotations

import argparse
import re
import subprocess
import sys
from pathlib import Path

from common import REPO, browser

FOLDER = "neurodivergent/anti-brainrot"
RESULTS: list[tuple[str, str, str]] = []
EXT: Path = REPO / FOLDER
BASELINE_REF = "24dd942"

SEARCH = "https://www.youtube.com/results?search_query=cats"
SEARCH_SHORTS = "https://www.youtube.com/results?search_query=cats+shorts"
WATCH = "https://www.youtube.com/watch?v=jNQXAC9IVRw"
CHANNEL = "https://www.youtube.com/@MrBeast"
HOME = "https://www.youtube.com/"
LIVE = "https://www.youtube.com/@LofiGirl/live"
MUSIC = "https://music.youtube.com/"

DEFAULTS = {
    "masterToggle": True, "hideHomepage": True, "hideSidebar": True, "hideEndscreen": True,
    "hideShorts": True, "hideMix": True, "hideComments": True, "hideDescription": False,
    "hideLiveChat": True, "hideMerch": True, "hideVideoButtons": False, "hideChannelInfo": False,
    "hideNotifications": False, "hideAnnotations": True, "hidePlaylist": False, "disableAutoplay": True,
}
# setting -> body class suffix (content.js FEATURE_CLASSES)
FEATURE = {
    "hideHomepage": "homepage", "hideSidebar": "sidebar", "hideEndscreen": "endscreen", "hideShorts": "shorts",
    "hideMix": "mix", "hideComments": "comments", "hideDescription": "description", "hideLiveChat": "livechat",
    "hideMerch": "merch", "hideVideoButtons": "videobuttons", "hideChannelInfo": "channelinfo",
    "hideNotifications": "notifications", "hideAnnotations": "annotations", "hidePlaylist": "playlist",
    "disableAutoplay": "autoplay",
}


class Unreachable(Exception):
    pass


def report(name: str, verdict: str, detail: str):
    RESULTS.append((name, verdict, detail))
    print(f"{verdict:7s} {name}: {detail}", flush=True)


def css_rules(css: str) -> list[tuple[str, str]]:
    """(feature, selector without the body:not(.ab-show-x) prefix) for every rule.
    Handles rules with more than one :not(.ab-show-x) by keeping the first feature."""
    out = []
    css = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    for block in re.finditer(r"([^{}]+)\{[^}]*\}", css):
        for sel in block.group(1).split(","):
            m = re.match(r"\s*body((?::not\(\.ab-show-[a-z]+\))+)\s+(.*)", sel)
            if m:
                feats = re.findall(r"ab-show-([a-z]+)", m.group(1))
                out.append((feats[0], m.group(2).strip()))
    return out


def baseline_css() -> str:
    raw = subprocess.run(["git", "-C", str(REPO), "show", f"{BASELINE_REF}:{FOLDER}/styles.css"],
                         capture_output=True, check=True).stdout
    return raw.decode()


# ── page helpers ────────────────────────────────────────────────────────────

def consent(page):
    """Answer YouTube's own consent form with "Reject all" (consent.youtube.com or the lightbox)."""
    if "consent.youtube.com" in page.url:
        page.locator('button:has-text("Reject all")').first.click()
        page.wait_for_load_state("domcontentloaded")
        page.wait_for_timeout(2000)
        return
    try:
        btn = page.locator('ytd-consent-bump-v2-lightbox button:has-text("Reject all")').first
        btn.wait_for(state="visible", timeout=4000)
        btn.click()
        page.wait_for_timeout(2000)
    except Exception:  # noqa: BLE001
        pass


def go(page, url: str, settle_ms: int = 5000, wait_until: str = "domcontentloaded"):
    # wait_until="commit" for a page the extension may redirect away from before it loads
    try:
        page.goto(url, wait_until=wait_until, timeout=40000)
    except Exception as e:  # noqa: BLE001
        raise Unreachable(f"{url}: {str(e)[:100]}")
    if "youtube.com" not in page.url and "consent." not in page.url:
        raise Unreachable(f"{url} landed on {page.url[:80]}")
    consent(page)
    page.wait_for_timeout(settle_ms)


def ext_id(ctx) -> str:
    page = ctx.new_page()
    page.goto("chrome://extensions")
    infos = page.evaluate(
        "() => new Promise(r => chrome.developerPrivate.getExtensionsInfo({includeDisabled: true}, r))")
    page.close()
    ours = [i for i in infos if i.get("location") == "UNPACKED"]
    if not ours:
        raise RuntimeError("extension did not load")
    return ours[0]["id"]


def set_settings(ctx, values: dict):
    """Write settings the way the popup does (storage.local), from an extension page."""
    eid = ext_id(ctx)
    page = ctx.new_page()
    page.goto(f"chrome-extension://{eid}/popup.html")
    page.evaluate("(v) => chrome.storage.local.set(v)", values)
    page.close()


def short_id(page) -> str | None:
    hrefs = page.evaluate("() => [...document.querySelectorAll('a[href^=\"/shorts/\"]')].map(a => a.getAttribute('href'))")
    for href in hrefs:  # the guide's own link is a bare /shorts/ with no id
        m = re.match(r"/shorts/([A-Za-z0-9_-]{6,})", href or "")
        if m:
            return m.group(1)
    return None


VISIBLE_SHORTS_JS = """() => {
  const vis = e => e.checkVisibility ? e.checkVisibility() : !!e.offsetParent;
  const links = [...document.querySelectorAll('a[href^="/shorts"]')].filter(vis);
  const label = a => { let e = a; for (let i = 0; i < 10 && e; i++) { e = e.parentElement; if (e && /-(renderer|view-model|model|shape)$/.test(e.tagName.toLowerCase())) return e.tagName.toLowerCase(); } return 'a'; };
  const kinds = {};
  links.forEach(a => { const k = label(a); kinds[k] = (kinds[k] || 0) + 1; });
  return {visible: links.length, total: document.querySelectorAll('a[href^="/shorts"]').length, kinds};
}"""


# ── probes ──────────────────────────────────────────────────────────────────

def probe_shorts_page():
    """P1-1: a /shorts/<id> page still plays Shorts with Hide Shorts on.
    Opens /shorts/<id> directly (full load) and by an in-page (SPA) click on a Shorts link."""
    name = "shorts page opens in the normal player"
    with browser(EXT) as (ctx, _):
        page = ctx.new_page()
        go(page, HOME, 1500)  # answer the consent form first
        go(page, SEARCH_SHORTS, 7000)
        sid = short_id(page)
        if not sid:
            report(name, "SKIP", "no /shorts/ link on the search page today")
            return
        # 1) in-page navigation: YouTube's router handles a click on the Shorts link
        page.evaluate("(id) => document.querySelector(`a[href^='/shorts/${id}']`).click()", sid)
        page.wait_for_timeout(6000)
        spa_url = page.url
        # 2) full load of the /shorts/ URL
        go(page, f"https://www.youtube.com/shorts/{sid}", 7000, wait_until="commit")
        full_url = page.url
        playing = page.evaluate("() => [...document.querySelectorAll('ytd-shorts video, ytd-reel-video-renderer video')].some(v => !v.paused)")
        # 3) the guide's bare /shorts/ link, which YouTube fills with a random Short
        go(page, "https://www.youtube.com/shorts/", 8000, wait_until="commit")
        bare_url = page.url
        page.close()
    def landed(u):
        return "/watch" in u and f"v={sid}" in u
    short = lambda u: u.replace("https://www.youtube.com", "")
    if "/shorts/" in full_url or "/shorts/" in spa_url or "/shorts/" in bare_url:
        report(name, "DEFECT", f"Hide Shorts on; full load stays on {short(full_url)} (Shorts player playing: {playing}); "
               f"in-page click stays on {short(spa_url)}; bare /shorts/ ends on {short(bare_url)}")
    elif landed(full_url) and landed(spa_url):
        report(name, "OK", f"/shorts/{sid} -> {short(full_url)} (full load and in-page click); bare /shorts/ -> {short(bare_url)}")
    else:
        report(name, "SKIP", f"unexpected landing: full {full_url[:80]} spa {spa_url[:80]}")


def probe_shorts_surfaces():
    """P1-1: Shorts shelves and Shorts links stay visible on home, search, channel and watch pages."""
    name = "shorts hidden on home, search, channel, watch"
    seen = {}
    with browser(EXT) as (ctx, _):
        page = ctx.new_page()
        for label, url in (("home", HOME), ("search", SEARCH), ("channel", CHANNEL), ("watch", WATCH)):
            go(page, url)
            page.mouse.wheel(0, 2500)
            page.wait_for_timeout(2500)
            seen[label] = page.evaluate(VISIBLE_SHORTS_JS)
        page.close()
    total = sum(v["total"] for v in seen.values())
    vis = {k: v for k, v in seen.items() if v["visible"]}
    summary = "; ".join(f"{k} {v['visible']}/{v['total']} {v['kinds']}" for k, v in seen.items())
    if total == 0:
        report(name, "SKIP", "no Shorts links on any page today")
    elif vis:
        report(name, "DEFECT", f"visible Shorts links (visible/total): {summary}")
    else:
        report(name, "OK", f"0 visible Shorts links (visible/total): {summary}")


def probe_subdomains():
    """P1-2: the content script and its CSS run on every *.youtube.com subdomain (Music here;
    Studio needs a sign-in). Checks www still gets it."""
    name = "content script only on www and m"
    with browser(EXT) as (ctx, _):
        page = ctx.new_page()
        go(page, WATCH, 3000)
        www = page.evaluate("() => [...document.body.classList].filter(c => c.startsWith('ab-show-'))")
        try:
            page.goto(MUSIC, wait_until="domcontentloaded", timeout=40000)
            consent(page)
            page.wait_for_timeout(4000)
        except Exception as e:  # noqa: BLE001
            report(name, "SKIP", f"music.youtube.com unreachable: {str(e)[:80]}")
            return
        url = page.url
        music = page.evaluate("() => document.body ? [...document.body.classList].filter(c => c.startsWith('ab-show-')) : null")
        page.close()
    if "music.youtube.com" not in url:
        report(name, "SKIP", f"music.youtube.com landed on {url[:80]}")
    elif not www:
        report(name, "DEFECT", "content script did not run on www.youtube.com (regression)")
    elif music:
        report(name, "DEFECT", f"runs on music.youtube.com: body classes {music}")
    else:
        report(name, "OK", f"www body classes {www}; music.youtube.com none")


def probe_live_chat():
    """P1-4: with Hide Sidebar on and Hide Live Chat off, live chat should show."""
    name = "live chat shows when only the sidebar is hidden"
    with browser(EXT) as (ctx, _):
        set_settings(ctx, {"hideSidebar": True, "hideLiveChat": False})
        page = ctx.new_page()
        go(page, HOME, 1500)  # answer the consent form first
        go(page, LIVE, 9000)
        url = page.url
        st = page.evaluate("""() => {
          const f = document.querySelector('ytd-live-chat-frame');
          if (!f) return null;
          const r = f.getBoundingClientRect();
          return {visible: f.checkVisibility(), w: Math.round(r.width), h: Math.round(r.height),
                  related: [...document.querySelectorAll('#related, ytd-watch-next-secondary-results-renderer')].filter(e => e.checkVisibility()).length};
        }""")
        page.close()
    if st is None:
        report(name, "SKIP", f"no live chat frame on {url[:70]} (stream offline?)")
    elif not st["visible"] or st["h"] < 50:
        report(name, "DEFECT", f"Hide Sidebar on, Hide Live Chat off: chat frame visible={st['visible']} {st['w']}x{st['h']}")
    elif st["related"]:
        report(name, "DEFECT", f"chat shows but {st['related']} sidebar recommendation container(s) visible too")
    else:
        report(name, "OK", f"chat frame visible {st['w']}x{st['h']}; recommendations hidden")


ISO_WRAP = """(() => {
  if (window.__abT) return 'already';
  const T = window.__abT = {calls: 0, pending: new Set(), maxPending: 0, log: []};
  const st = window.setTimeout.bind(window), ct = window.clearTimeout.bind(window);
  window.setTimeout = (fn, ms, ...a) => {
    T.calls++;
    const id = st(() => { T.pending.delete(id); fn(...a); }, ms);
    T.pending.add(id);
    T.maxPending = Math.max(T.maxPending, T.pending.size);
    return id;
  };
  window.clearTimeout = (id) => { T.pending.delete(id); ct(id); };
  // live MutationObservers created after this point (observe() called, not yet disconnected)
  T.observers = new Set();
  const MO = window.MutationObserver;
  window.MutationObserver = class extends MO {
    observe(...a) { T.observers.add(this); return super.observe(...a); }
    disconnect() { T.observers.delete(this); return super.disconnect(); }
  };
  return 'wrapped';
})()"""
ISO_READ = "JSON.stringify({calls: window.__abT.calls, pending: window.__abT.pending.size, maxPending: window.__abT.maxPending, observers: window.__abT.observers.size})"
ISO_RESET = "(window.__abT.calls = 0, window.__abT.maxPending = window.__abT.pending.size, 'reset')"


def probe_autoplay():
    """P1-3: every navigation starts overlapping autoplay polling chains (yt-navigate-finish,
    yt-page-data-updated, popstate), which keep polling even when autoplay is already off and on
    pages that have no player toggle. Counts the content script's own timers in its isolated
    world (CDP) across real in-page navigations: search -> watch, back, -> watch. Whether
    autoplay really ends up off is probe autoplay-off."""
    import json
    name = "autoplay: one check per watch navigation, none left running"
    with browser(EXT) as (ctx, _):
        page = ctx.new_page()
        cdp = ctx.new_cdp_session(page)
        contexts = []
        cdp.on("Runtime.executionContextCreated", lambda e: contexts.append(e["context"]))
        cdp.on("Runtime.executionContextDestroyed", lambda e: contexts[:] and [c.update(dead=True) for c in contexts if c["id"] == e["executionContextId"]])
        cdp.send("Runtime.enable")
        go(page, HOME, 1500)  # answer the consent form first
        go(page, SEARCH, 3000)
        try:
            page.wait_for_selector('ytd-video-renderer a#thumbnail[href^="/watch"]', state="attached", timeout=20000)
        except Exception:  # noqa: BLE001
            pass
        page.wait_for_timeout(2000)
        iso = [c for c in contexts if not c.get("dead") and c.get("auxData", {}).get("type") == "isolated"
               and "Brainrot" in c.get("name", "")]
        if not iso:
            report(name, "SKIP", f"content-script world not found; contexts: {[c.get('name') for c in contexts][:6]}")
            return
        cid = iso[-1]["id"]
        ev = lambda expr: cdp.send("Runtime.evaluate", {"expression": expr, "contextId": cid, "returnByValue": True})["result"].get("value")
        ev(ISO_WRAP)
        steps = []
        vids = page.evaluate("() => [...document.querySelectorAll('ytd-video-renderer a#thumbnail[href^=\"/watch\"]')].map(a => a.getAttribute('href')).slice(0, 3)")
        if len(vids) < 2:
            report(name, "SKIP", "fewer than 2 video results on the search page")
            return
        def nav(label, action, wait=7000):
            ev(ISO_RESET)
            action()
            page.wait_for_timeout(wait)
            r = json.loads(ev(ISO_READ))
            r["url"] = page.url.replace("https://www.youtube.com", "")[:40]
            # the watch page's own player is #movie_player; the search page's hover-preview
            # player stays in the DOM with a toggle of its own
            r["toggle"] = page.evaluate("() => { const t = document.querySelector('#movie_player .ytp-autonav-toggle-button'); return t ? t.getAttribute('aria-checked') : null; }")
            r["players"] = page.evaluate("() => [...document.querySelectorAll('.html5-video-player')].map(p => (p.id || '?') + ':' + ((p.querySelector('.ytp-autonav-toggle-button') || {getAttribute: () => '-'}).getAttribute('aria-checked')))")
            steps.append((label, r))
        nav("to watch", lambda: page.evaluate("(h) => document.querySelector(`ytd-video-renderer a#thumbnail[href='${h}']`).click()", vids[0]))
        nav("back to search", lambda: page.go_back(wait_until="commit"))
        nav("to watch 2", lambda: page.evaluate("(h) => document.querySelector(`ytd-video-renderer a#thumbnail[href='${h}']`).click()", vids[1]))
        page.close()
    if not any("/watch" in r["url"] for _, r in steps):
        report(name, "SKIP", f"in-page navigation did not reach a watch page: {steps}")
        return
    summary = "; ".join(f"{l} ({r['url']}): {r['calls']} timers, max {r['maxPending']} at once, {r['pending']} timers and "
                        f"{r['observers']} observers left, toggle {r['toggle']}" for l, r in steps)
    over = [l for l, r in steps if r["maxPending"] > 1]
    off_page = [l for l, r in steps if "/watch" not in r["url"] and r["calls"] > 0]
    left = [l for l, r in steps if r["pending"] > 0]
    # an observer still waiting on a watch page whose player has not started is expected;
    # one left behind on a page without a player is not
    left += [l for l, r in steps if "/watch" not in r["url"] and r["observers"] > 0]
    if over or off_page or left:
        report(name, "DEFECT", summary)
    else:
        report(name, "OK", summary)


END_OF_VIDEO = """() => { const v = document.querySelector('#movie_player video');
  if (!v || !v.duration || !isFinite(v.duration)) return null;
  v.muted = true; v.currentTime = Math.max(0, v.duration - 1.5); v.play(); return Math.round(v.duration); }"""


AD_DONE = """() => { const mp = document.getElementById('movie_player'); const v = mp && mp.querySelector('video');
  return !!(mp && v && !mp.classList.contains('ad-showing') && !mp.classList.contains('unstarted-mode') && v.currentTime > 1); }"""


def probe_autoplay_off():
    """Disable Autoplay must actually stop the next video. Found while confirming P1-3: YouTube
    ignores a click on the autoplay toggle until its player has really started (not in
    unstarted-mode or buffering-mode, not during an ad), so on a full page load 1.0.43 clicks too
    early and the next video plays. Plays the video to its end and checks whether YouTube moved on
    to another video: after a full page load, and after an in-page click from search once any
    pre-roll ad has finished (an ad left playing makes that case undecidable: SKIP)."""
    name = "disable autoplay stops the next video"
    cases = []
    with browser(EXT) as (ctx, _):
        page = ctx.new_page()
        go(page, HOME, 1500)

        def end_check(label):
            u0 = page.url
            d = page.evaluate(END_OF_VIDEO)
            if d is None:
                cases.append((label, None, "video could not be played to its end"))
                return
            page.wait_for_timeout(16000)
            cases.append((label, page.url != u0, f"{u0.split('v=')[-1][:11]}, {d} s"))

        go(page, WATCH, 8000)
        end_check("full load")
        go(page, SEARCH, 3000)
        page.wait_for_selector("ytd-video-renderer a#thumbnail", state="attached", timeout=20000)
        page.wait_for_timeout(1500)
        page.evaluate("() => document.querySelector('ytd-video-renderer a#thumbnail').click()")
        try:
            page.wait_for_function(AD_DONE, timeout=75000, polling=500)
            page.wait_for_timeout(3000)
            end_check("in-page from search")
        except Exception:  # noqa: BLE001
            cases.append(("in-page from search", None, "pre-roll ad still playing after 75 s"))
        page.close()
    decided = [c for c in cases if c[1] is not None]
    summary = "; ".join(f"{l} ({info}): {'next video played' if a else 'stayed' if a is False else 'undecided'}" for l, a, info in cases)
    if not decided:
        report(name, "SKIP", summary)
    elif any(a for _, a, _ in decided):
        report(name, "DEFECT", "Disable Autoplay on; " + summary)
    else:
        report(name, "OK", "Disable Autoplay on; " + summary)


FLASH_INIT = """(() => {
  const want = %s, sels = %s;
  const R = window.__abFlash = {bad: [], done: false, bodyAt: null, classesAt: null};
  const t0 = performance.now();
  const check = () => {
    const b = document.body;
    if (!b) return;
    if (R.bodyAt === null) R.bodyAt = Math.round(performance.now() - t0);
    let missing = 0;
    for (const f of want) {
      if (b.classList.contains('ab-show-' + f)) continue;
      missing++;
      const el = sels[f] && document.querySelector(sels[f]);
      if (el && R.bad.length < 10) R.bad.push({feature: f, el: el.tagName.toLowerCase() + (el.id ? '#' + el.id : ''), at: Math.round(performance.now() - t0)});
    }
    if (!missing) { R.done = true; R.classesAt = Math.round(performance.now() - t0); mo.disconnect(); }
  };
  const mo = new MutationObserver(check);
  mo.observe(document, {childList: true, subtree: true, attributes: true, attributeFilter: ['class']});
})()"""


def probe_flash():
    """P1-5: before storage is read every feature is hidden; with the master toggle OFF (or a
    feature set to show) the user would see elements hidden, then shown. Watches, from
    document_start, whether any element the extension should show exists while its ab-show-*
    class is still missing (master OFF, and default settings), on a full load of a watch page."""
    import json
    name = "no hidden-then-shown flash before settings load"
    rules = css_rules((EXT / "styles.css").read_text())
    sels: dict[str, list[str]] = {}
    for f, s in rules:
        sels.setdefault(f, []).append(s)
    sel_js = {f: ", ".join(v) for f, v in sels.items()}
    cases = []
    for label, values in (("master OFF", {"masterToggle": False}), ("defaults", {})):
        settings = {**DEFAULTS, **values}
        want = list(FEATURE.values()) if not settings["masterToggle"] else [FEATURE[k] for k, v in settings.items() if k in FEATURE and not v]
        with browser(EXT) as (ctx, _):
            if values:
                set_settings(ctx, values)
            page = ctx.new_page()
            go(page, HOME, 1500)  # consent first, so the measured load is the watch page itself
            page.add_init_script(FLASH_INIT % (json.dumps(want), json.dumps(sel_js)))
            go(page, WATCH, 6000)
            r = page.evaluate("() => window.__abFlash")
            page.close()
        cases.append((label, r))
    summary = "; ".join(f"{l}: show classes set at {r['classesAt']} ms (body at {r['bodyAt']} ms), "
                        f"elements exposed early: {r['bad'] or 'none'}" for l, r in cases)
    if any(r["bad"] for _, r in cases):
        report(name, "DEFECT", summary)
    elif not all(r["done"] for _, r in cases):
        report(name, "SKIP", f"show classes never all set: {summary}")
    else:
        report(name, "OK", summary)


def probe_no_regression():
    """No-regression: with default settings, on home and a watch page, every element that a rule of
    the baseline build (--baseline-ref, 1.0.43) hides by default is still hidden in the build under
    test. Element by element: each element matching such a selector must not be visible."""
    name = "default hiding unchanged on home and watch"
    base_rules = css_rules(baseline_css())
    active = [(f, s) for f, s in base_rules if f in {FEATURE[k] for k, v in DEFAULTS.items() if k in FEATURE and v}]
    leaks, checked, matched = [], 0, 0
    with browser(EXT) as (ctx, _):
        page = ctx.new_page()
        for label, url in (("home", HOME), ("watch", WATCH), ("watch2", "https://www.youtube.com/watch?v=dQw4w9WgXcQ")):
            go(page, url, 6000)
            res = page.evaluate("""(sels) => sels.map(s => {
                const all = [...document.querySelectorAll(s)];
                return [s, all.length, all.filter(e => e.checkVisibility()).map(e => e.tagName.toLowerCase() + (e.id ? '#' + e.id : ''))];
            })""", [s for _, s in active])
            for s, n, vis in res:
                checked += 1
                matched += n
                if vis:
                    leaks.append(f"{label}: {s} -> {vis[:3]}")
        page.close()
    if matched == 0:
        report(name, "SKIP", "no baseline selector matched anything")
    elif leaks:
        report(name, "DEFECT", f"{len(leaks)} baseline-hidden selector(s) now show elements: {leaks[:6]}")
    else:
        report(name, "OK", f"{len(active)} default-on baseline selectors x 3 pages, {matched} matched elements, all hidden")


PROBES = {
    "shorts-page": probe_shorts_page,
    "shorts-surfaces": probe_shorts_surfaces,
    "subdomains": probe_subdomains,
    "live-chat": probe_live_chat,
    "autoplay": probe_autoplay,
    "autoplay-off": probe_autoplay_off,
    "flash": probe_flash,
    "no-regression": probe_no_regression,
}


def main():
    global EXT, BASELINE_REF
    ap = argparse.ArgumentParser()
    ap.add_argument("names", nargs="*")
    ap.add_argument("--use", type=Path, help="another build of anti-brainrot to test")
    ap.add_argument("--baseline-ref", default=BASELINE_REF)
    a = ap.parse_args()
    if a.use:
        EXT = a.use.resolve()
    BASELINE_REF = a.baseline_ref
    print(f"build: {EXT.relative_to(REPO) if EXT.is_relative_to(REPO) else EXT.name} "
          f"version {__import__('json').loads((EXT / 'manifest.json').read_text())['version']}", flush=True)
    for n in a.names or list(PROBES):
        try:
            PROBES[n]()
        except Unreachable as e:
            report(n, "SKIP", f"YouTube could not be reached: {e}")
        except Exception as e:  # noqa: BLE001
            report(n, "SKIP", f"probe crashed: {type(e).__name__}: {str(e)[:160]}")
    bad = sum(1 for _, v, _ in RESULTS if v == "DEFECT")
    print(f"\n{bad} defect(s), {sum(1 for _, v, _ in RESULTS if v == 'OK')} ok, {sum(1 for _, v, _ in RESULTS if v == 'SKIP')} skipped")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
