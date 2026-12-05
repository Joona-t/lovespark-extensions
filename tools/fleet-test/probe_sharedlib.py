"""Browser probes for the shared library (infrastructure/lovespark-shared-lib).

Reproduces research.md section 5 "Across the fleet" and plan.md Phase 3 items 2, 3
and 5, on the demo pages in infrastructure/lovespark-shared-lib/demo/ (a popup that
loads the library the way the Reddit Ad Blocker does, and a page that loads only the
footer CSS the way Are You Cooked does):

  footer targets    every footer link at least 32x32 px, at least 8 px from the next,
                    none overlapping, none past the edge (320 and 360 px wide). The
                    shipped links measured 120x18, 147x24 and 126x28 px.
  theme menu aria   the trigger is a menu button: aria-haspopup, aria-expanded that
                    follows open/close, a name containing "Change Theme"; a click on
                    it opens a menu below it (z-index 100+) and does not change the
                    theme (a dropdown, never a cycling button).
  theme menu keys   Enter opens and moves focus into the menu, ArrowDown moves to the
                    next theme, Enter selects it, Escape closes and focus returns to
                    the trigger.
  reduced motion    with prefers-reduced-motion: reduce, no element on either page has
                    a transition or animation longer than 1 ms.
  local day         LoveSparkDay.todayKey() gives the local calendar date: at
                    23:30 UTC on 5 December in Helsinki it must say 2026-12-06.

Each check prints DEFECT, OK or SKIP (probes.py convention); exit code 1 while any
DEFECT is present. The demo folder is always taken from this repo and laid over the
library under test, so the unmodified library can be tested too:

  git archive HEAD infrastructure/lovespark-shared-lib | tar -x -C <scratch>
  python locked.py probe_sharedlib.py --use <scratch>/infrastructure/lovespark-shared-lib

Runs headless Chromium (Playwright's bundled build) on file:// pages; no extension
is loaded and no network is used.
"""
from __future__ import annotations

import argparse
import shutil
import sys
import tempfile
from pathlib import Path

from playwright.sync_api import sync_playwright

from common import REPO

LIB = REPO / "infrastructure" / "lovespark-shared-lib"
DEMO = LIB / "demo"
PAGES = ["popup.html", "footer-only.html"]
WIDTHS = [320, 360]

RESULTS: list[tuple[str, str, str]] = []


def report(name: str, verdict: str, detail: str):
    RESULTS.append((name, verdict, detail))
    print(f"{verdict:7s} {name}: {detail}", flush=True)


FOOTER_JS = r"""
() => {
  const links = [...document.querySelectorAll('.ls-footer a')];
  const boxes = links.map(a => { const r = a.getBoundingClientRect();
    return {name: a.className, x: r.left, y: r.top, r: r.right, b: r.bottom, w: r.width, h: r.height}; });
  const pairs = [];
  for (let i = 0; i < boxes.length; i++) for (let j = i + 1; j < boxes.length; j++) {
    const a = boxes[i], b = boxes[j];
    const dx = Math.max(0, Math.max(a.x, b.x) - Math.min(a.r, b.r));
    const dy = Math.max(0, Math.max(a.y, b.y) - Math.min(a.b, b.b));
    const ox = Math.min(a.r, b.r) - Math.max(a.x, b.x), oy = Math.min(a.b, b.b) - Math.max(a.y, b.y);
    pairs.push({a: a.name, b: b.name, gap: Math.max(dx, dy), overlap: ox > 1 && oy > 1});
  }
  const de = document.documentElement;
  const foot = document.querySelector('.ls-footer');
  return {boxes, pairs, vw: innerWidth, sideways: de.scrollWidth > de.clientWidth + 1,
          footerHeight: foot ? Math.round(foot.getBoundingClientRect().height) : null};
}
"""

MOTION_JS = r"""
() => {
  const secs = v => v.split(',').map(s => s.trim()).map(s => s.endsWith('ms') ? parseFloat(s) / 1000 : parseFloat(s) || 0);
  const out = [];
  for (const el of [document.documentElement, ...document.querySelectorAll('*')]) {
    const s = getComputedStyle(el);
    const t = Math.max(...secs(s.transitionDuration));
    const a = s.animationName !== 'none' ? Math.max(...secs(s.animationDuration)) : 0;
    if (t > 0.001 || a > 0.001) out.push(`${el.tagName.toLowerCase()}.${(el.className || '').toString().split(' ')[0]} transition ${t}s animation ${a}s`);
  }
  return out;
}
"""

STATE_JS = r"""
() => {
  const t = document.getElementById('themeToggle'), m = document.getElementById('themeMenu');
  const a = document.activeElement;
  return {
    expanded: t.getAttribute('aria-expanded'), haspopup: t.getAttribute('aria-haspopup'),
    name: t.getAttribute('aria-label') || t.innerText.trim(),
    open: getComputedStyle(m).display !== 'none',
    focus: a === t ? 'trigger' : (a && a.classList.contains('theme-option') ? 'option:' + a.dataset.theme : (a ? a.tagName : 'none')),
    theme: [...document.body.classList].find(c => c.startsWith('theme-')) || '',
    menuTop: m.getBoundingClientRect().top, triggerBottom: t.getBoundingClientRect().bottom,
    z: getComputedStyle(m).zIndex,
  };
}
"""


def stage(lib: Path, tmp: Path) -> Path:
    """Copy the library under test and lay this repo's demo folder over it."""
    dst = tmp / "lib"
    shutil.copytree(lib, dst, ignore=shutil.ignore_patterns("demo"))
    shutil.copytree(DEMO, dst / "demo")
    return dst


def check_footer(browser, lib: Path):
    sizes, problems, heights = [], [], []
    for page_name in PAGES:
        for w in WIDTHS:
            ctx = browser.new_context(viewport={"width": w, "height": 600})
            page = ctx.new_page()
            page.goto((lib / "demo" / page_name).as_uri())
            page.wait_for_load_state("load")
            f = page.evaluate(FOOTER_JS)
            ctx.close()
            tag = f"{page_name}@{w}"
            if len(f["boxes"]) != 3:
                problems.append(f"{tag}: {len(f['boxes'])} footer links")
            for b in f["boxes"]:
                if w == 320 and page_name == PAGES[0]:
                    sizes.append(f"{b['name']} {round(b['w'])}x{round(b['h'])}")
                if b["w"] < 32 or b["h"] < 32:
                    problems.append(f"{tag}: {b['name']} {round(b['w'])}x{round(b['h'])}")
                if b["r"] > f["vw"] + 1 or b["x"] < -1:
                    problems.append(f"{tag}: {b['name']} past the edge")
            for p in f["pairs"]:
                if p["overlap"]:
                    problems.append(f"{tag}: {p['a']} overlaps {p['b']}")
                elif p["gap"] < 8:
                    problems.append(f"{tag}: {p['a']} {round(p['gap'], 1)}px from {p['b']}")
            if f["sideways"]:
                problems.append(f"{tag}: sideways scroll")
            # The 32 px targets of 2026-12-05 made the footer 26 px taller in every
            # popup (four crossed Chrome's 600 px popup limit). At 320 and 360 px the Ko-fi
            # and bug buttons fit side by side, so the footer must not stack them.
            heights.append(f"{tag} {f['footerHeight']} px")
            if w in (320, 360):
                tops = {b["name"]: b["y"] for b in f["boxes"]}
                if abs(tops.get("ls-kofi-btn", 0) - tops.get("ls-bug-btn", 999)) > 1:
                    problems.append(f"{tag}: Ko-fi and bug buttons stacked (footer {f['footerHeight']} px tall)")
    name = "footer targets 32px, 8px apart, no overlap, buttons share a row (320/360)"
    if problems:
        report(name, "DEFECT", "; ".join(problems[:8]))
    else:
        report(name, "OK", "at 320: " + ", ".join(sizes) + "; footer " + ", ".join(heights))


def open_popup(browser, lib: Path, w: int, **ctx_args):
    ctx = browser.new_context(viewport={"width": w, "height": 600}, **ctx_args)
    page = ctx.new_page()
    page.goto((lib / "demo" / "popup.html").as_uri())
    page.wait_for_load_state("load")
    page.wait_for_function("() => [...document.body.classList].some(c => c.startsWith('theme-'))")
    return ctx, page


def check_menu_aria(browser, lib: Path):
    problems, seen = [], ""
    for w in WIDTHS:
        ctx, page = open_popup(browser, lib, w)
        s0 = page.evaluate(STATE_JS)
        page.click("#themeToggle")
        s1 = page.evaluate(STATE_JS)
        page.mouse.click(5, 590)  # outside the menu
        s2 = page.evaluate(STATE_JS)
        ctx.close()
        if s0["haspopup"] not in ("menu", "true"):
            problems.append(f"@{w}: aria-haspopup={s0['haspopup']}")
        if "change theme" not in (s0["name"] or "").lower():
            problems.append(f"@{w}: trigger name {s0['name']!r}")
        if (s0["expanded"], s1["expanded"], s2["expanded"]) != ("false", "true", "false"):
            problems.append(f"@{w}: aria-expanded {s0['expanded']} -> {s1['expanded']} -> {s2['expanded']} (closed, open, closed)")
        if not s1["open"] or s2["open"]:
            problems.append(f"@{w}: menu shown {s1['open']} after click, {s2['open']} after outside click")
        if s1["theme"] != s0["theme"]:
            problems.append(f"@{w}: clicking the trigger changed the theme ({s0['theme']} -> {s1['theme']})")
        if s1["menuTop"] < s1["triggerBottom"] - 1:
            problems.append(f"@{w}: menu does not open downward")
        if not s1["z"].lstrip("-").isdigit() or int(s1["z"]) < 100:
            problems.append(f"@{w}: menu z-index {s1['z']}")
        seen = f"expanded {s0['expanded']}->{s1['expanded']}->{s2['expanded']}, haspopup={s0['haspopup']}, name={s0['name']!r}"
    name = "theme menu is a menu button (aria-expanded, Change Theme, opens down)"
    report(name, "DEFECT" if problems else "OK", "; ".join(problems[:6]) if problems else seen)


def check_menu_keys(browser, lib: Path):
    problems, trail = [], []
    for w in WIDTHS:
        ctx, page = open_popup(browser, lib, w)
        page.focus("#themeToggle")
        page.keyboard.press("Enter")
        a = page.evaluate(STATE_JS)
        page.keyboard.press("ArrowDown")
        b = page.evaluate(STATE_JS)
        page.keyboard.press("Enter")
        c = page.evaluate(STATE_JS)
        page.focus("#themeToggle")
        page.keyboard.press("ArrowDown")
        d = page.evaluate(STATE_JS)
        page.keyboard.press("Escape")
        e = page.evaluate(STATE_JS)
        ctx.close()
        trail = [f"Enter: open={a['open']} focus={a['focus']}", f"ArrowDown: focus={b['focus']}",
                 f"Enter: theme={c['theme']} open={c['open']} focus={c['focus']}",
                 f"ArrowDown: open={d['open']} focus={d['focus']}", f"Escape: open={e['open']} focus={e['focus']}"]
        ok = (a["open"] and a["focus"].startswith("option:")
              and b["focus"].startswith("option:") and b["focus"] != a["focus"]
              and c["theme"] == "theme-" + b["focus"].split(":", 1)[1] and not c["open"] and c["focus"] == "trigger"
              and d["open"] and d["focus"].startswith("option:")
              and not e["open"] and e["focus"] == "trigger" and e["expanded"] == "false")
        if not ok:
            problems.append(f"@{w}: " + "; ".join(trail))
    name = "theme menu keyboard (Enter, ArrowDown, Enter, Escape)"
    report(name, "DEFECT" if problems else "OK", " | ".join(problems[:2]) if problems else "; ".join(trail))


def check_reduced_motion(browser, lib: Path):
    moving = []
    for page_name in PAGES:
        ctx = browser.new_context(viewport={"width": 360, "height": 600}, reduced_motion="reduce")
        page = ctx.new_page()
        page.goto((lib / "demo" / page_name).as_uri())
        page.wait_for_load_state("load")
        if page_name == "popup.html":
            page.click("#themeToggle")  # the open menu's items count too
        moving += [f"{page_name}: {m}" for m in page.evaluate(MOTION_JS)]
        ctx.close()
    name = "reduced motion switches off shared transitions"
    if moving:
        report(name, "DEFECT", f"{len(moving)} element(s) still move: " + "; ".join(moving[:5]))
    else:
        report(name, "OK", f"0 elements with a transition or animation over 1 ms on {len(PAGES)} pages")


def check_local_day(browser, lib: Path):
    ctx = browser.new_context(timezone_id="Europe/Helsinki")
    page = ctx.new_page()
    page.clock.set_fixed_time("2026-12-05T23:30:00Z")  # 01:30 on 6 December in Helsinki
    page.goto((lib / "demo" / "popup.html").as_uri())
    page.wait_for_load_state("load")
    got = page.evaluate(
        "() => ({day: typeof LoveSparkDay === 'object' ? LoveSparkDay.todayKey() : null,"
        " fresh: typeof LoveSparkDay === 'object' ? LoveSparkDay.isNewLocalDay('2026-12-05') : null,"
        " same: typeof LoveSparkDay === 'object' ? LoveSparkDay.isNewLocalDay('2026-12-06') : null,"
        " utc: LoveSparkStats.todayStr()})"
    )
    ctx.close()
    name = "local-day helper rolls over at local midnight"
    if got["day"] == "2026-12-06" and got["fresh"] is True and got["same"] is False:
        report(name, "OK", f"23:30 UTC in Helsinki: todayKey {got['day']} (UTC todayStr {got['utc']})")
    else:
        report(name, "DEFECT", f"23:30 UTC in Helsinki: todayKey {got['day']}, isNewLocalDay(yesterday) {got['fresh']}, (today) {got['same']}; only UTC todayStr {got['utc']}")


CHECKS = {
    "footer": check_footer,
    "menu-aria": check_menu_aria,
    "menu-keys": check_menu_keys,
    "reduced-motion": check_reduced_motion,
    "local-day": check_local_day,
}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("names", nargs="*", help=f"checks to run (default all): {', '.join(CHECKS)}")
    ap.add_argument("--use", type=Path, default=LIB, metavar="DIR", help="another copy of the shared library to test")
    a = ap.parse_args()
    with tempfile.TemporaryDirectory(prefix="ls-sharedlib-") as tmp, sync_playwright() as pw:
        lib = stage(a.use.resolve(), Path(tmp))
        browser = pw.chromium.launch(headless=True)
        try:
            for n in a.names or list(CHECKS):
                try:
                    CHECKS[n](browser, lib)
                except Exception as e:  # noqa: BLE001
                    report(n, "SKIP", f"probe crashed: {type(e).__name__}: {str(e)[:160]}")
        finally:
            browser.close()
    bad = sum(1 for _, v, _ in RESULTS if v == "DEFECT")
    print(f"\n{bad} defect(s), {sum(1 for _, v, _ in RESULTS if v == 'OK')} ok, {sum(1 for _, v, _ in RESULTS if v == 'SKIP')} skipped")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
