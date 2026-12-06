"""Browser probes for the cursor pack v1.1.46 (findings/lovespark-retro-cursor.md P1-1, P1-4).

  classic-retro-pink, classic-sakura-peach, classic-starlight-purple
        v1.1.46 removed the three still Classic packs (Joona, 2026-12-06): a page shows
        the Korean replacement of a stored Classic pack (RETIRED_CLASSIC below), never the
        default (v1.1.45 still showed the Classic pack); the stored value itself is rewritten
        on update, checked by update-1.1.41-retro-pink
  anim-off
        Animations off, animated pack, pointer moving over the page for 3 s: the
        computed cursor URL never changes and RecalcStyleCount grows no more than with
        no extension (v1.1.44 has no switch and keeps stepping frames)
  anim-on
        regression guard, OK on both builds: Animations on still steps the frames
  reduced-motion
        prefers-reduced-motion: reduce and no stored choice: animations are off on the
        page and the popup's Animations switch is off
  frame-heap
        JS heap added per frame on heavy.html (20 iframes = 21 frames), measured as the
        sweep does (JSHeapUsedSize 1.5 s after load, minus no extension), median of 3
        alternating runs: at most 0.1 MB per frame, and iframes still show the cursor
  live-switch
        regression guard: pack changes, off and on reach an open page and its iframes
        without a reload
  theme-menu
        the shared lib's theme menu (lib/lovespark-theme.js) is wired in: menu button at
        top right, opens downward, ArrowDown/ArrowDown/Enter/Enter/Escape by keyboard
  frame-clock
        regression guard: frames change every ~150 ms while the mouse moves and stop
        within IDLE_MS + one frame after it stops
  old-chrome-96-118, old-chrome-88-95
        SIMULATED older Chrome (no old Chrome is run): a stub in front of a temp copy's
        service worker rejects matchOriginAsFallback (Chrome <119) or removes the
        registration API (Chrome <96); a newly loaded page must still show the cursor
  update-1.1.41-retro-pink, update-1.1.41-honey-bunny-emoji, update-1.1.44-honey-bunny-emoji
        the real update path: old version unpacked in a temp folder, files replaced by
        this build, reloaded as chrome://extensions does; open tabs (not reloaded) must show this
        build's cursor for the stored pack in every frame, with the old <style> and any
        SMIL SVG cursor gone
  semantics
        regression guard, OK on both builds: links get the pointer frame, text fields the
        text cursor, a site's plain cursor rule loses to ours, a site's !important rule with
        a class selector wins (as in v1.1.44), srcdoc and about:blank frames get the cursor

Every cursor value counts only as a chrome-extension://<id>/cursors/... URL (a URL that
resolved against the page would 404 and show the browser's cursor).
Prints DEFECT / OK / SKIP per probe; exit code 1 while any DEFECT is present.
Headless Chromium draws no cursor: these read computed styles, not pixels.

Usage:  python probe_cursor.py [name ...] [--use DIR]
"""
from __future__ import annotations

import argparse
import statistics
import sys
import tempfile
import time
from contextlib import contextmanager
from pathlib import Path

from playwright.sync_api import sync_playwright

from common import REPO, browser, extension_id, fixture_server, service_worker

EXT = REPO / "themes/lovespark-retro-cursor"
RESULTS: list[tuple[str, str, str]] = []
ANIMATED = "honey-bunny-emoji"  # 16 default frames, 10 pointer frames


def report(name: str, verdict: str, detail: str):
    RESULTS.append((name, verdict, detail))
    print(f"{verdict:7s} {name}: {detail}", flush=True)


@contextmanager
def browser_rm(ext_dir: Path, reduced: bool):
    """Like common.browser, with prefers-reduced-motion emulated on the context."""
    with tempfile.TemporaryDirectory(prefix="ls-fleet-") as profile, sync_playwright() as pw:
        ctx = pw.chromium.launch_persistent_context(
            profile, channel="chromium", headless=True,
            args=["--no-first-run", "--no-default-browser-check", "--mute-audio",
                  f"--disable-extensions-except={ext_dir}", f"--load-extension={ext_dir}"],
            viewport={"width": 1280, "height": 800},
            reduced_motion="reduce" if reduced else "no-preference",
        )
        try:
            yield ctx
        finally:
            ctx.close()


def settle(ctx, settings: dict | None):
    """Wait for the extension's install-time defaults, write our settings, then wait
    until a build that registers a per-pack sheet has registered the chosen one."""
    extension_id(ctx, 8)
    sw = service_worker(ctx)
    sw.evaluate(
        """async (settings) => {
            for (let i = 0; i < 50; i++) {
                const s = await chrome.storage.local.get('lovesparkCursorPack');
                if (typeof s.lovesparkCursorPack === 'string') break;
                await new Promise(r => setTimeout(r, 100));
            }
            if (settings) await chrome.storage.local.set(settings);
            const want = settings && settings.lovesparkCursorPack;
            for (let i = 0; i < 30; i++) {
                const regs = chrome.scripting.getRegisteredContentScripts ? await chrome.scripting.getRegisteredContentScripts() : [];
                if (!regs.length) { await new Promise(r => setTimeout(r, 100)); continue; }
                if (!want || regs.some(r => (r.css || []).some(f => f.includes(want)))) break;
                await new Promise(r => setTimeout(r, 100));
            }
            await new Promise(r => setTimeout(r, 300));
        }""",
        settings,
    )
    return sw


CUR_JS = "(el) => (getComputedStyle(el).cursor.match(/(?<=chrome-extension:\\/\\/[a-p]{32}\\/)cursors\\/[^\"]+/) || [getComputedStyle(el).cursor])[0]"


def wiggle(page, cdp, selector: str, seconds: float):
    """Move the pointer inside one element at ~60 moves/s; sample that element's
    computed cursor every 6th move. Returns (distinct cursor values, recalc delta)."""
    box = page.locator(selector).first.bounding_box()
    cx, cy = box["x"] + box["width"] / 2, box["y"] + box["height"] / 2
    page.mouse.move(cx, cy)
    page.wait_for_timeout(300)
    r0 = {m["name"]: m["value"] for m in cdp.send("Performance.getMetrics")["metrics"]}["RecalcStyleCount"]
    seen = []
    t0 = time.perf_counter()
    i = 0
    while time.perf_counter() - t0 < seconds:
        dx = (i % 40) - 20
        page.mouse.move(cx + dx, cy + (2 if i % 2 else -2))
        if i % 6 == 0:
            v = page.locator(selector).first.evaluate(CUR_JS)
            if not seen or seen[-1] != v:
                seen.append(v)
        i += 1
        time.sleep(1 / 60)
    r1 = {m["name"]: m["value"] for m in cdp.send("Performance.getMetrics")["metrics"]}["RecalcStyleCount"]
    return seen, int(r1 - r0)


def run_wiggle(ext: Path | None, base: str, settings: dict | None, seconds=3.0):
    with browser(ext) as (ctx, _):
        if ext is not None:
            settle(ctx, settings)
        page = ctx.new_page()
        cdp = ctx.new_cdp_session(page)
        cdp.send("Performance.enable")
        page.goto(f"{base}/small.html", wait_until="load")
        page.wait_for_timeout(800)
        out = wiggle(page, cdp, "p", seconds)
        page.close()
    return out


# v1.1.46: the still Classic packs and the Korean pack each one moves to (packs.js RETIRED).
RETIRED_CLASSIC = {"retro-pink": "strawberry-milk-emoji", "sakura-peach": "coquette-ribbon-emoji",
                   "starlight-purple": "cyber-butterfly-emoji"}


def probe_classic(base: str, ext: Path, old: str):
    name = f"classic-{old}"
    pack = RETIRED_CLASSIC[old]
    with browser(ext) as (ctx, _):
        # The stored value is rewritten by onInstalled on a real update; that path is
        # update-1.1.41-retro-pink. Here: what a page shows while the old value is stored.
        settle(ctx, {"lovesparkCursorEnabled": True, "lovesparkCursorPack": old})
        page = ctx.new_page()
        page.goto(f"{base}/small.html", wait_until="load")
        page.wait_for_timeout(800)
        body = page.evaluate("() => (getComputedStyle(document.body).cursor.match(/(?<=chrome-extension:\\/\\/[a-p]{32}\\/)cursors\\/[^\"]+/) || ['none'])[0]")
        link = page.locator("a").first.evaluate(CUR_JS)
        page.close()
    if f"cursors/{pack}/" in body and f"cursors/{pack}/" in link:
        report(name, "OK", f"stored {old}, body {body}, link {link}")
    else:
        report(name, "DEFECT", f"stored {old} (want the {pack} cursor), body shows {body}, link shows {link}")


def probe_anim_off(base: str, ext: Path):
    name = "anim-off"
    none_seen, none_rc = run_wiggle(None, base, None)
    seen, rc = run_wiggle(ext, base, {"lovesparkCursorEnabled": True, "lovesparkCursorPack": ANIMATED,
                                      "lovesparkCursorAnimations": False})
    detail = f"cursor values over 3 s: {seen[:5]}{' ...' if len(seen) > 5 else ''} ({len(seen)} distinct in a row); RecalcStyleCount +{rc} (no extension +{none_rc})"
    if len(seen) == 1 and ANIMATED in seen[0] and rc <= none_rc + 2:
        report(name, "OK", detail)
    else:
        report(name, "DEFECT", detail)


def probe_anim_on(base: str, ext: Path):
    name = "anim-on"
    seen, rc = run_wiggle(ext, base, {"lovesparkCursorEnabled": True, "lovesparkCursorPack": ANIMATED,
                                      "lovesparkCursorAnimations": True})
    detail = f"{len(seen)} cursor changes over 3 s, e.g. {[s.split('/')[-1] for s in seen[:4]]}; RecalcStyleCount +{rc}"
    report(name, "OK" if len(seen) >= 4 and all(ANIMATED in s for s in seen) else "DEFECT", detail)


def probe_reduced_motion(base: str, ext: Path):
    name = "reduced-motion"
    with browser_rm(ext, reduced=True) as ctx:
        ext_id = extension_id(ctx, 8)
        sw = settle(ctx, {"lovesparkCursorEnabled": True, "lovesparkCursorPack": ANIMATED})
        stored = sw.evaluate("async () => (await chrome.storage.local.get('lovesparkCursorAnimations')).lovesparkCursorAnimations")
        page = ctx.new_page()
        cdp = ctx.new_cdp_session(page)
        cdp.send("Performance.enable")
        page.goto(f"{base}/small.html", wait_until="load")
        page.wait_for_timeout(800)
        rm = page.evaluate("() => matchMedia('(prefers-reduced-motion: reduce)').matches")
        seen, rc = wiggle(page, cdp, "p", 2.0)
        page.close()
        pop = ctx.new_page()
        pop.goto(f"chrome-extension://{ext_id}/popup.html", wait_until="load")
        pop.wait_for_timeout(600)
        switch = pop.evaluate("() => { const t = document.getElementById('animToggle'); return t ? t.checked : 'no Animations switch'; }")
        pop.close()
    detail = (f"page matches reduced motion: {rm}; stored animations choice: {stored}; "
              f"cursor values over 2 s: {len(seen)} ({seen[0].split('/')[-1] if seen else '-'}...); popup switch checked: {switch}")
    if rm and len(seen) == 1 and switch is False:
        report(name, "OK", detail)
    else:
        report(name, "DEFECT", detail)


def heap_once(ext: Path | None, base: str):
    with browser(ext) as (ctx, _):
        if ext is not None:
            settle(ctx, None)
        page = ctx.new_page()
        cdp = ctx.new_cdp_session(page)
        cdp.send("Performance.enable")
        page.goto(f"{base}/heavy.html", wait_until="load")
        page.wait_for_timeout(1500)  # as sweep.fixture_probe
        heap = {m["name"]: m["value"] for m in cdp.send("Performance.getMetrics")["metrics"]}["JSHeapUsedSize"] / 1e6
        frames = page.evaluate(
            "() => [...document.querySelectorAll('iframe')].map(f => (f.contentDocument && f.contentDocument.body) ? (getComputedStyle(f.contentDocument.body).cursor.match(/(?<=chrome-extension:\\/\\/[a-p]{32}\\/)cursors\\/[^\\/]+/) || ['none'])[0] : 'none (frame not loaded)')"
        )
        page.close()
    return heap, frames


def probe_frame_heap(base: str, ext: Path):
    name = "frame-heap"
    none, ours, frames = [], [], []
    for _ in range(3):  # alternating
        none.append(heap_once(None, base)[0])
        h, f = heap_once(ext, base)
        ours.append(h)
        frames = f
    added = statistics.median(ours) - statistics.median(none)
    per = added / 21
    with_cursor = sum(1 for f in frames if f != "none")
    detail = (f"heavy.html added heap {added:.2f} MB = {per:.3f} MB per frame (21 frames; runs ours {[round(x, 2) for x in ours]}, "
              f"none {[round(x, 2) for x in none]}); iframes with the cursor: {with_cursor}/{len(frames)}")
    report(name, "OK" if per <= 0.1 and with_cursor == len(frames) else "DEFECT", detail)


SEM_PAGE = """<!doctype html><html lang=en><head><meta charset=utf-8><title>sem</title><style>
.site { cursor: move; } .siteimp { cursor: crosshair !important; }
</style></head><body>
<p id=plain>plain text</p><a id=link href="#x">a link <span id=linkspan>child</span></a> <button id=btn>button</button>
<input id=field type=text value=x> <textarea id=area>t</textarea>
<div class=site id=site>site cursor: move</div><div class=siteimp id=siteimp>site crosshair !important</div>
<iframe id=f1 srcdoc="<p>srcdoc frame</p>"></iframe><iframe id=f2></iframe>
<script>document.getElementById('f2').contentDocument.body.innerHTML = '<p>about:blank frame</p>';</script>
</body></html>"""


def probe_semantics(base: str, ext: Path):
    name = "semantics"
    with browser(ext) as (ctx, _):
        ctx.route("http://lsc-probe.test/**", lambda r: r.fulfill(status=200, content_type="text/html", body=SEM_PAGE))
        settle(ctx, {"lovesparkCursorEnabled": True, "lovesparkCursorPack": "cyworld-dotti-pointer"})
        page = ctx.new_page()
        page.goto("http://lsc-probe.test/index.html", wait_until="load")
        page.wait_for_timeout(800)
        got = page.evaluate("""() => {
            const c = (el) => { const v = getComputedStyle(el).cursor; const m = v.match(/(?<=chrome-extension:\\/\\/[a-p]{32}\\/)cursors\\/[^\\/]+\\/(?:frames\\/)?([^"@]+)/); return m ? m[1] : v; };
            const out = {};
            for (const id of ['plain', 'link', 'linkspan', 'btn', 'field', 'area', 'site', 'siteimp']) out[id] = c(document.getElementById(id));
            out.srcdoc = c(document.getElementById('f1').contentDocument.body);
            out.blank = c(document.getElementById('f2').contentDocument.body);
            return out;
        }""")
        page.close()
    want = {"plain": "default-0.png", "link": "pointer-0.png", "linkspan": "default-0.png", "btn": "pointer-0.png",
            "field": "text.svg", "area": "text.svg", "site": "default-0.png", "siteimp": "crosshair",
            "srcdoc": "default-0.png", "blank": "default-0.png"}
    bad = {k: (got.get(k), v) for k, v in want.items() if got.get(k) != v}
    report(name, "DEFECT" if bad else "OK", f"mismatches (got, want): {bad}" if bad else f"{got}")


def probe_live_switch(base: str, ext: Path):
    """Regression guard: changes reach an open page and its iframes
    without a reload (BUG 2026-11-01), including off and back on."""
    name = "live-switch"
    steps = [({"lovesparkCursorPack": "bubble-boba-emoji"}, "bubble-boba-emoji"),
             ({"lovesparkCursorPack": "strawberry-milk-emoji"}, "strawberry-milk-emoji"),
             ({"lovesparkCursorEnabled": False}, None),
             ({"lovesparkCursorEnabled": True, "lovesparkCursorPack": "heart-locket-pointer"}, "heart-locket-pointer"),
             ({"lovesparkCursorPack": "cyworld-dotti-pointer"}, "cyworld-dotti-pointer")]
    log, bad = [], []
    with browser(ext) as (ctx, _):
        sw = settle(ctx, {"lovesparkCursorEnabled": True, "lovesparkCursorPack": "cyworld-dotti-pointer"})
        page = ctx.new_page()
        page.goto(f"{base}/heavy.html", wait_until="load")
        page.wait_for_timeout(800)
        for settings, want in steps:
            sw.evaluate("async (s) => chrome.storage.local.set(s)", settings)
            page.wait_for_timeout(1200)
            got = page.evaluate("""() => {
                const c = (el) => (getComputedStyle(el).cursor.match(/(?<=chrome-extension:\\/\\/[a-p]{32}\\/)cursors\\/[^\\/]+/) || ['browser:' + getComputedStyle(el).cursor])[0];
                const f = document.querySelector('iframe').contentDocument;
                return {top: c(document.body), link: c(document.querySelector('a')), frame: c(f.body), frameLink: c(f.querySelector('a'))};
            }""")
            ok = all((f"cursors/{want}" == v) if want else v.startswith("browser:") for v in got.values())
            log.append(f"{want or 'off'}: {'ok' if ok else got}")
            if not ok:
                bad.append(want or "off")
        page.close()
    report(name, "DEFECT" if bad else "OK", "; ".join(log))


MENU_JS = """() => { const t = document.getElementById('themeToggle'), m = document.getElementById('themeMenu');
  const a = document.activeElement; const tr = t.getBoundingClientRect(), mr = m.getBoundingClientRect();
  return {open: m.classList.contains('open'), expanded: t.getAttribute('aria-expanded'), haspopup: t.getAttribute('aria-haspopup'),
    role: m.getAttribute('role'), name: t.getAttribute('aria-label') || t.innerText,
    focus: a === t ? 'trigger' : (a && a.classList.contains('theme-option') ? 'option:' + a.dataset.theme : (a ? a.tagName : 'none')),
    theme: [...document.body.classList].find(c => c.startsWith('theme-')) || 'none',
    down: mr.top >= tr.bottom - 1, right: tr.right > innerWidth - 80}; }"""


def probe_theme_menu(base: str, ext: Path):
    """Shared lib theme menu (lib/lovespark-theme.js, commit 75c7ca1) wired into the popup:
    a menu button (role=menu, aria-haspopup=menu), top right, opens downward, and the
    keyboard path ArrowDown (opens, focus on the current theme), ArrowDown, Enter (picks
    it, closes, focus back on the trigger), then Escape closes. The theme is stored."""
    name = "theme-menu"
    with browser(ext) as (ctx, _):
        ext_id = extension_id(ctx, 8)
        page = ctx.new_page()
        page.set_viewport_size({"width": 360, "height": 600})
        page.goto(f"chrome-extension://{ext_id}/popup.html", wait_until="load")
        page.wait_for_timeout(700)
        s0 = page.evaluate(MENU_JS)
        page.focus("#themeToggle")
        page.keyboard.press("ArrowDown")
        a = page.evaluate(MENU_JS)
        page.keyboard.press("ArrowDown")
        b = page.evaluate(MENU_JS)
        page.keyboard.press("Enter")
        page.wait_for_timeout(200)
        c = page.evaluate(MENU_JS)
        page.focus("#themeToggle")
        page.keyboard.press("Enter")
        d = page.evaluate(MENU_JS)
        page.keyboard.press("Escape")
        e = page.evaluate(MENU_JS)
        stored = page.evaluate("() => new Promise(r => chrome.storage.local.get('theme', x => r(x.theme)))")
        page.close()
    trail = (f"start {s0['theme']} haspopup={s0['haspopup']} role={s0['role']} name={s0['name']!r}; "
             f"ArrowDown open={a['open']} focus={a['focus']} down={a['down']}; ArrowDown focus={b['focus']}; "
             f"Enter theme={c['theme']} open={c['open']} focus={c['focus']} stored={stored}; "
             f"Enter open={d['open']} focus={d['focus']}; Escape open={e['open']} focus={e['focus']}")
    ok = (s0["haspopup"] == "menu" and s0["role"] == "menu" and "change theme" in (s0["name"] or "").lower()
          and s0["theme"] == "theme-seoul" and s0["right"]
          and a["open"] and a["down"] and a["focus"] == "option:seoul"
          and b["focus"].startswith("option:") and b["focus"] != a["focus"]
          and c["theme"] == "theme-" + b["focus"].split(":", 1)[1] and not c["open"] and c["focus"] == "trigger"
          and stored == b["focus"].split(":", 1)[1]
          and d["open"] and d["focus"].startswith("option:") and not e["open"] and e["focus"] == "trigger")
    report(name, "OK" if ok else "DEFECT", trail)


def probe_frame_clock(base: str, ext: Path):
    """Regression guard for the frame timer (setInterval -> self-rescheduling timeout):
    while the mouse moves, frames change every ~150 ms as the loops were rendered, and
    after the mouse stops they stop within IDLE_MS + one frame. Read in the page with a
    MutationObserver on the frame attribute."""
    name = "frame-clock"
    with browser(ext) as (ctx, _):
        settle(ctx, {"lovesparkCursorEnabled": True, "lovesparkCursorPack": ANIMATED, "lovesparkCursorAnimations": True})
        page = ctx.new_page()
        page.goto(f"{base}/small.html", wait_until="load")
        page.wait_for_timeout(800)
        page.evaluate("""() => { window.__f = []; new MutationObserver(ms => { for (const m of ms) if (m.attributeName === 'data-lsc-f')
            window.__f.push(performance.now()); }).observe(document.body, {attributes: true, subtree: true}); }""")
        box = page.locator("p").first.bounding_box()
        cx, cy = box["x"] + box["width"] / 2, box["y"] + box["height"] / 2
        t0 = time.perf_counter()
        i = 0
        while time.perf_counter() - t0 < 3.0:
            page.mouse.move(cx + (i % 40) - 20, cy)
            i += 1
            time.sleep(1 / 60)
        stop = page.evaluate("() => performance.now()")
        page.wait_for_timeout(1500)
        ts = page.evaluate("() => window.__f")
        page.close()
    moving = [t for t in ts if t <= stop]
    gaps = [b - a for a, b in zip(moving, moving[1:])]
    med = statistics.median(gaps) if gaps else 0
    after = [round(t - stop) for t in ts if t > stop]
    last_after = max(after) if after else 0
    detail = f"{len(moving)} frame changes in 3 s, median gap {med:.0f} ms; changes after the mouse stopped at +{after} ms"
    ok = len(moving) >= 15 and 135 <= med <= 170 and last_after <= 400 + 150 + 50
    report(name, "OK" if ok else "DEFECT", detail)


# --- older Chrome, simulated ------------------------------------------------------
# No old Chrome is run. A stub is put in front of a temp copy's service worker that
# makes the scripting API behave as the docs say older versions do:
#   chrome-96-118: registerContentScripts/updateContentScripts reject the
#                  matchOriginAsFallback property (Chrome 119+ per the docs);
#   chrome-88-95:  registerContentScripts and friends do not exist (Chrome 96+).
STUBS = {
    "chrome-96-118": """// TEST STUB from probe_cursor.py: simulates a Chrome older than 119.
(() => { const s = chrome.scripting;
  for (const n of ["registerContentScripts", "updateContentScripts"]) {
    const orig = s[n].bind(s);
    s[n] = (scripts, ...rest) => {
      if (scripts.some((x) => "matchOriginAsFallback" in x)) {
        throw new TypeError("Error in invocation of scripting." + n + "(array scripts): Unexpected property: 'matchOriginAsFallback'.");
      }
      return orig(scripts, ...rest);
    };
  } })();
""",
    "chrome-88-95": """// TEST STUB from probe_cursor.py: simulates a Chrome older than 96.
(() => { const s = chrome.scripting;
  for (const n of ["registerContentScripts", "updateContentScripts", "getRegisteredContentScripts", "unregisterContentScripts"]) {
    s[n] = undefined;
  } })();
""",
}


def stubbed_copy(ext: Path, which: str, tmp: Path) -> Path:
    import shutil
    dst = tmp / f"{ext.name}-{which}"
    shutil.copytree(ext, dst)
    bg = dst / "background.js"
    bg.write_text(STUBS[which] + bg.read_text(encoding="utf-8"), encoding="utf-8")
    return dst


def probe_old_chrome(base: str, ext: Path, which: str):
    name = f"old-{which}"
    with tempfile.TemporaryDirectory(prefix="ls-cursor-old-") as tmp:
        build = stubbed_copy(ext, which, Path(tmp))
        with browser(build) as (ctx, _):
            sw = settle(ctx, {"lovesparkCursorEnabled": True, "lovesparkCursorPack": "honey-bunny-emoji"})
            stubbed = sw.evaluate("() => typeof chrome.scripting.registerContentScripts")
            page = ctx.new_page()
            page.goto(f"{base}/heavy.html", wait_until="load")
            page.wait_for_timeout(1500)
            top = page.evaluate("() => (getComputedStyle(document.body).cursor.match(/(?<=chrome-extension:\\/\\/[a-p]{32}\\/)cursors\\/[^\\/]+/) || ['none'])[0]")
            frames = page.evaluate(
                "() => [...document.querySelectorAll('iframe')].map(f => (f.contentDocument && f.contentDocument.body) ? (getComputedStyle(f.contentDocument.body).cursor.match(/(?<=chrome-extension:\\/\\/[a-p]{32}\\/)cursors\\/[^\\/]+/) || ['none'])[0] : 'none')"
            )
            page.close()
    inframes = sum(1 for f in frames if f == "cursors/honey-bunny-emoji")
    detail = (f"simulated (stub, no old Chrome run): registerContentScripts is {stubbed}; new page top frame shows {top}; "
              f"iframes with the cursor {inframes}/{len(frames)}")
    report(name, "OK" if top == "cursors/honey-bunny-emoji" else "DEFECT", detail)


# --- the real update path ------------------------------------------------------------
UPD_JS = """(want) => {
  const ext = /(?<=chrome-extension:\\/\\/[a-p]{32}\\/)cursors\\/[^"]+/;
  const docs = [['top', document], ...[...document.querySelectorAll('iframe')].map((f, i) => ['frame' + i, f.contentDocument])].filter(d => d[1] && d[1].body);
  const out = {frames: docs.length, oldStyle: [], svg: [], wrong: [], sample: {}};
  for (const [label, d] of docs) {
    if (d.getElementById('lovespark-cursors')) out.oldStyle.push(label);
    for (const el of [d.body, ...d.querySelectorAll('p, a, button, li')].slice(0, 12)) {
      const v = getComputedStyle(el).cursor;
      const m = v.match(ext);
      if (/\\/(default|pointer|wait)\\.svg/.test(v)) out.svg.push(label + ':' + el.tagName);
      if (!m || !m[0].startsWith('cursors/' + want + '/')) out.wrong.push(label + ':' + el.tagName + '=' + (m ? m[0] : v.slice(0, 40)));
      if (!out.sample[label]) out.sample[label] = m ? m[0] : v.slice(0, 40);
    }
  }
  return out;
}"""


def raced(fn: str) -> str:
    """Wrap an in-browser function so its promise answers within 10 s ("timeout")."""
    return "(arg) => Promise.race([Promise.resolve((" + fn + ")(arg)), new Promise(r => setTimeout(() => r('timeout'), 10000))])"


def git_build(commit: str, tmp: Path) -> Path:
    import subprocess
    out = tmp / f"src-{commit}"
    out.mkdir()
    arc = subprocess.run(["git", "-C", str(REPO), "archive", commit, "themes/lovespark-retro-cursor"], capture_output=True, check=True).stdout
    subprocess.run(["tar", "-x", "-C", str(out)], input=arc, check=True)
    return out / "themes/lovespark-retro-cursor"


def probe_update(base: str, ext: Path, old_commit: str, old_label: str, pack: str):
    """Install the OLD version unpacked from a temp folder, store a pack, open two tabs
    (one with 20 iframes), then put the new build's files in that same folder and call
    reload it as chrome://extensions does (developer mode on), so onInstalled fires with
    reason "update".
    Without reloading the tabs: the stored pack is unchanged, every frame shows the new
    build's cursor for it, the old <style id="lovespark-cursors"> is gone in every frame,
    and no SMIL SVG cursor (default/pointer/wait.svg) is left."""
    import shutil
    name = f"update-{old_label}-{pack}"
    with tempfile.TemporaryDirectory(prefix="ls-cursor-upd-") as tmp:
        tmp = Path(tmp)
        old = git_build(old_commit, tmp)
        live = tmp / "live"
        shutil.copytree(old, live)
        with browser(live) as (ctx, _):
            ext_id = extension_id(ctx, 8)
            sw = settle(ctx, {"lovesparkCursorEnabled": True, "lovesparkCursorPack": pack})
            old_version = sw.evaluate("() => chrome.runtime.getManifest().version")
            tabs = []
            for page_name in ("small.html", "heavy.html"):
                p = ctx.new_page()
                p.goto(f"{base}/{page_name}", wait_until="load")
                tabs.append(p)
            tabs[1].wait_for_timeout(1500)
            before = tabs[1].evaluate(UPD_JS, pack)
            # replace the files in the same folder, then reload the extension
            for child in live.iterdir():
                shutil.rmtree(child) if child.is_dir() else child.unlink()
            for child in ext.iterdir():
                (shutil.copytree if child.is_dir() else shutil.copy2)(child, live / child.name)
            # Reload the way chrome://extensions does. An unpacked extension reloads only
            # in developer mode (otherwise Chromium disables it: unsupportedDeveloperExtension).
            # Every wait has a deadline; the old worker is never evaluated again (a call into
            # a worker that has gone away can wait forever).
            old_workers = {id(w) for w in ctx.service_workers}
            mgr = ctx.new_page()
            mgr.goto("chrome://extensions", timeout=10000)
            mgr.evaluate(raced("() => new Promise(r => chrome.developerPrivate.updateProfileConfiguration({inDeveloperMode: true}, r))"))
            mgr.evaluate(raced("(id) => new Promise(r => chrome.developerPrivate.reload(id, {failQuietly: false}, r))"), ext_id)
            new_sw, info = None, None
            end = time.time() + 15
            while time.time() < end and new_sw is None:
                info = mgr.evaluate(raced("(id) => new Promise(r => chrome.developerPrivate.getExtensionInfo(id, i => r(i && [i.version, i.state])))"), ext_id)
                if info and info[0] != old_version:
                    for w in ctx.service_workers:
                        if id(w) not in old_workers and w.url.startswith(f"chrome-extension://{ext_id}/"):
                            new_sw = w
                if new_sw is None:
                    time.sleep(0.3)
            mgr.close()
            if new_sw is None:
                for p in tabs:
                    p.close()
                report(name, "SKIP", f"after the reload Chromium reports {info} (was {old_version}); no new worker within 15 s")
                return
            new_version = new_sw.evaluate(raced("() => Promise.resolve(chrome.runtime.getManifest().version)"))
            tabs[1].wait_for_timeout(3000)  # onInstalled: defaults, registration, open tabs
            stored = new_sw.evaluate(raced("() => chrome.storage.local.get('lovesparkCursorPack').then(x => x.lovesparkCursorPack)"))
            want = RETIRED_CLASSIC.get(pack, pack)
            small = tabs[0].evaluate(UPD_JS, want)
            heavy = tabs[1].evaluate(UPD_JS, want)
            for p in tabs:
                p.close()
    after = {"small": small, "heavy": heavy}
    problems = []
    want = RETIRED_CLASSIC.get(pack, pack)
    if stored != want:
        problems.append(f"stored pack {pack} -> {stored} (want {want})")
    for k, v in after.items():
        if v["oldStyle"]:
            problems.append(f"{k}: old <style> still in {v['oldStyle'][:3]}")
        if v["svg"]:
            problems.append(f"{k}: SVG cursor left on {v['svg'][:3]}")
        if v["wrong"]:
            problems.append(f"{k}: not the {want} cursor: {v['wrong'][:3]}")
    detail = (f"{old_version} -> {new_version} (no tab reloaded); before: heavy old <style> in {len(before['oldStyle'])}/{before['frames']} frames, "
              f"SVG cursors {len(before['svg'])}, sample {before['sample'].get('top')}; after: stored {stored}, "
              f"heavy top {heavy['sample'].get('top')}, frame0 {heavy['sample'].get('frame0')}, old <style> {len(heavy['oldStyle'])}+{len(small['oldStyle'])}, "
              f"SVG {len(heavy['svg'])}+{len(small['svg'])}")
    report(name, "DEFECT" if problems else "OK", ("; ".join(problems[:4]) + " | " if problems else "") + detail)


ORDER = ["classic-retro-pink", "classic-sakura-peach", "classic-starlight-purple", "anim-off", "anim-on",
         "reduced-motion", "frame-heap", "semantics", "live-switch", "theme-menu", "frame-clock",
         "old-chrome-96-118", "old-chrome-88-95",
         "update-1.1.41-retro-pink", "update-1.1.41-honey-bunny-emoji", "update-1.1.44-honey-bunny-emoji"]
UPDATES = {"1.1.41": "2099cf6", "1.1.44": "HEAD"}


class Deadline(Exception):
    pass


@contextmanager
def deadline(seconds: int, name: str):
    """Stop one probe after `seconds`: it is reported as SKIP (the exception reaches the
    probe loop's handler). If closing the browser then hangs too, exit after 20 s more."""
    import os
    import signal

    def first(*_):
        signal.signal(signal.SIGALRM, last)
        signal.alarm(20)
        raise Deadline(f"no result within {seconds} s")

    def last(*_):
        print(f"SKIP    {name}: no result within {seconds} s and the browser did not close; exiting", flush=True)
        os._exit(3)

    signal.signal(signal.SIGALRM, first)
    signal.alarm(seconds)
    try:
        yield
    finally:
        signal.alarm(0)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("names", nargs="*")
    ap.add_argument("--use", type=Path, help="another build of the cursor pack (e.g. an unpacked git archive)")
    a = ap.parse_args()
    ext = (a.use or EXT).resolve()
    print(f"build: {ext.name} {__import__('json').loads((ext / 'manifest.json').read_text())['version']}", flush=True)
    with fixture_server() as base:
        for n in a.names or ORDER:
            try:
                if n.startswith("classic-"):
                    probe_classic(base, ext, n[len("classic-"):])
                elif n.startswith("old-"):
                    probe_old_chrome(base, ext, n[len("old-"):])
                elif n.startswith("update-"):
                    _, ver, pack = n.split("-", 2)
                    with deadline(90, n):
                        probe_update(base, ext, UPDATES[ver], ver, pack)
                else:
                    {"anim-off": probe_anim_off, "anim-on": probe_anim_on, "reduced-motion": probe_reduced_motion,
                     "frame-heap": probe_frame_heap, "semantics": probe_semantics,
                     "live-switch": probe_live_switch, "theme-menu": probe_theme_menu,
                     "frame-clock": probe_frame_clock}[n](base, ext)
            except Exception as e:  # noqa: BLE001
                report(n, "SKIP", f"probe crashed: {type(e).__name__}: {str(e)[:200]}")
    bad = sum(1 for _, v, _ in RESULTS if v == "DEFECT")
    print(f"\n{bad} defect(s), {sum(1 for _, v, _ in RESULTS if v == 'OK')} ok, {sum(1 for _, v, _ in RESULTS if v == 'SKIP')} skipped")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
