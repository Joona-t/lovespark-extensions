"""Text contrast of an extension's own pages, measured in the browser, per theme.

Why this exists: the static contrast audit reads the shared library's colour tokens.
It cannot see colours written straight into a page's own CSS, or which background a
text really ends up on. On 2026-12-05 the Porn Blocker popup's Settings link was the
light theme's plum on the Dark theme's background, 2.05:1 (WCAG AA asks for 4.5:1),
and nothing had flagged it. This check failed on that link before the fix and passes
it after; that is the defect it is calibrated on.

What it does, for every HTML page of a folder (popup at 360 px wide, other pages at
375 px) and every theme the page offers (elements with a data-theme attribute; the
theme is chosen by clicking that option):
  every visible text node's colour is compared with the background behind it. The
  background is built by compositing the background colours up the ancestor chain;
  where an ancestor has a gradient, every colour stop is tried and the worst ratio
  is kept. Gradient text (background-clip: text) is measured with its own stops.
  Needed ratio: 4.5:1, or 3:1 for large text (24 px, or 18.66 px bold).

Not counted: text inside disabled controls (WCAG exempts it), text with no letter or
digit (separators, emoji), placeholder text, images. `opacity` is modelled, on the text's
own element and on every ancestor (added 2026-12-05, calibrated on the Pomodoro 1.1.48
footer: muted text at opacity 0.6 or 0.7, which the check passed in the Dark and Slate
themes and listed at 4.10:1 in Beige; painted with its opacity it is 2.59, 3.01 and
2.16:1 on the settings page). Limits: a background image that is a picture is not
modelled, and on a gradient the worst colour stop is used wherever the text sits, so a
text on the light end of a gradient can be listed although it passes there. The count
is an upper bound on the declared colours, not a measurement of the rendered pixels.

Usage (through the test queue, headless):
  python locked.py contrast.py                       # every folder in store-items.json
  python locked.py contrast.py privacy/lovespark-adblock --out out/contrast-adblock
Prints one line per page and theme with failures, a total per folder, and writes
<out>/contrast.json. Exit code 1 while any text is below its ratio.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

from common import REPO, browser, display_name, extension_id, manifest, service_worker
from sweep import PRESET_STORAGE, chrome_verdict, html_pages

CONTRAST_JS = r"""
() => {
  const parse = (s) => { const m = s && s.match(/rgba?\(([^)]+)\)/); if (!m) return null;
    const p = m[1].split(/[ ,\/]+/).filter(Boolean).map(parseFloat); return {r: p[0], g: p[1], b: p[2], a: p.length > 3 ? p[3] : 1}; };
  const stops = (bg) => (bg.match(/rgba?\([^)]+\)/g) || []).map(parse).filter(Boolean);
  const over = (top, under) => ({r: top.r*top.a + under.r*(1-top.a), g: top.g*top.a + under.g*(1-top.a), b: top.b*top.a + under.b*(1-top.a), a: 1});
  const lum = (c) => { const f = (v) => { v /= 255; return v <= 0.03928 ? v/12.92 : Math.pow((v+0.055)/1.055, 2.4); };
    return 0.2126*f(c.r) + 0.7152*f(c.g) + 0.0722*f(c.b); };
  const ratio = (a, b) => { const l1 = lum(a), l2 = lum(b); return (Math.max(l1, l2) + 0.05) / (Math.min(l1, l2) + 0.05); };
  const WHITE = {r: 255, g: 255, b: 255, a: 1};
  const mix = (c, back, o) => ({r: c.r*o + back.r*(1-o), g: c.g*o + back.g*(1-o), b: c.b*o + back.b*(1-o), a: 1});
  // Worst ratio of the text colours fgs drawn in el. Walks from the page root down to el
  // and paints the way the browser does: each element's background colour, then its
  // gradient (every stop is tried), then its children; an element with opacity below 1 is
  // painted as one group (its backgrounds and the text together) and that group is then
  // blended over what was behind it. So text dimmed with `opacity`, on itself or on any
  // ancestor, is measured as dim as it is drawn.
  const worstRatio = (el, fgs, skipOwnBackground) => {
    const chain = []; for (let e = el; e; e = e.parentElement) chain.unshift(e);
    const paint = (i, back) => {   // -> [[background, text]] as seen from outside chain[i]
      if (i === chain.length) return fgs.map(f => [back, over(f, back)]);
      const cs = getComputedStyle(chain[i]);
      let backs = [back];
      if (!(skipOwnBackground && i === chain.length - 1)) {
        const col = parse(cs.backgroundColor);
        if (col && col.a > 0) backs = backs.map(b => over(col, b));
        const clip = (cs.webkitBackgroundClip || cs.backgroundClip) === 'text';
        const img = cs.backgroundImage;
        if (!clip && img && img !== 'none' && img.includes('gradient')) {
          const st = stops(img);
          if (st.length) backs = backs.flatMap(b => st.map(s => over(s, b)));
        }
      }
      let out = backs.slice(0, 64).flatMap(b => paint(i + 1, b)).slice(0, 64);
      const o = parseFloat(cs.opacity);
      if (o < 1) out = out.map(([bg, fg]) => [mix(bg, back, o), mix(fg, back, o)]);
      return out;
    };
    let worst = 99;
    for (const [bg, fg] of paint(0, WHITE)) worst = Math.min(worst, ratio(fg, bg));
    return worst;
  };
  const out = [], seen = new Set();
  const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  for (let n = walker.nextNode(); n; n = walker.nextNode()) {
    const t = n.textContent.trim();
    if (!t || !/[\p{L}\p{N}]/u.test(t)) continue;
    const el = n.parentElement;
    if (!el || seen.has(el) || ['SCRIPT', 'STYLE', 'NOSCRIPT', 'TEMPLATE', 'OPTION'].includes(el.tagName)) continue;
    seen.add(el);
    const r = el.getBoundingClientRect();
    if (r.width === 0 || r.height === 0) continue;
    let hidden = false;
    for (let e = el; e; e = e.parentElement) { const c = getComputedStyle(e);
      if (c.display === 'none' || c.visibility === 'hidden' || parseFloat(c.opacity) === 0) { hidden = true; break; } }
    if (hidden || el.closest('[disabled], [aria-disabled="true"], [aria-hidden="true"]')) continue;
    const cs = getComputedStyle(el);
    const clipText = (cs.webkitBackgroundClip || cs.backgroundClip) === 'text';
    let fgs = clipText ? stops(cs.backgroundImage) : [];
    if (!fgs.length) { const c = parse(cs.color); if (!c) continue; fgs = [c]; }
    const worst = worstRatio(el, fgs, clipText);
    const px = parseFloat(cs.fontSize), bold = parseInt(cs.fontWeight, 10) >= 700;
    const need = (px >= 24 || (px >= 18.66 && bold)) ? 3 : 4.5;
    if (worst < need - 0.005) out.push({
      text: t.slice(0, 40), ratio: Math.round(worst * 100) / 100, need, color: cs.color,
      sel: el.tagName.toLowerCase() + (el.id ? '#' + el.id : '') +
           (typeof el.className === 'string' && el.className.trim() ? '.' + el.className.trim().split(/\s+/).join('.') : '')});
  }
  return out;
}
"""

THEMES_JS = "() => [...new Set([...document.querySelectorAll('[data-theme]')].map(e => e.dataset.theme).filter(Boolean))]"


def check_folder(ext: Path) -> dict:
    m = manifest(ext)
    res = {"folder": ext.relative_to(REPO).as_posix() if ext.is_relative_to(REPO) else ext.name,
           "version": m.get("version"), "pages": {}, "total": 0}
    popup = (m.get("action") or {}).get("default_popup")
    with browser(ext, viewport=(375, 800)) as (ctx, _profile):
        # Folders without a service worker (the games) get their id from chrome://extensions.
        ext_id = (extension_id(ctx, 8) if m.get("background") else None) or chrome_verdict(ctx, display_name(ext)).get("id")
        if not ext_id:
            res["fatal"] = "extension did not load"
            return res
        preset = PRESET_STORAGE.get(ext.name)
        if preset and service_worker(ctx):
            time.sleep(1.0)  # let onInstalled write its defaults first, or they overwrite the preset
            service_worker(ctx).evaluate("(d) => chrome.storage.local.set(d)", preset)
        for rel in html_pages(ext)[:12]:
            is_popup = rel == popup or Path(rel).name.startswith("popup")
            page = ctx.new_page()
            page.set_viewport_size({"width": 360 if is_popup else 375, "height": 600 if is_popup else 800})
            try:
                page.goto(f"chrome-extension://{ext_id}/{rel}", wait_until="load", timeout=15000)
                page.wait_for_timeout(700)
                themes = page.evaluate(THEMES_JS) or [None]
                for th in themes:
                    if th:
                        page.evaluate("(t) => { const o = document.querySelector(`[data-theme='${t}']`); if (o) o.click(); }", th)
                        page.wait_for_timeout(350)
                    fails = page.evaluate(CONTRAST_JS)
                    res["pages"][f"{rel}|{th or 'default'}"] = fails
                    res["total"] += len(fails)
            except Exception as e:  # noqa: BLE001
                res["pages"][f"{rel}|error"] = [{"error": str(e)[:200]}]
            finally:
                try:
                    page.close()
                except Exception:  # noqa: BLE001
                    pass
    return res


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("folders", nargs="*", help="category/folder (default: every folder in store-items.json)")
    ap.add_argument("--out", default="out/contrast")
    ap.add_argument("--verbose", action="store_true", help="print every failing text")
    a = ap.parse_args()
    if a.folders:
        exts = [Path(f).resolve() if Path(f).exists() else (REPO / f) for f in a.folders]
    else:
        items = json.loads((Path(__file__).parent / "store-items.json").read_text())["items"]
        exts = [REPO / i["folder"] for i in items if i.get("folder")]
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    results, grand = [], 0
    for ext in exts:
        try:
            r = check_folder(ext)
        except Exception as e:  # noqa: BLE001
            r = {"folder": ext.name, "fatal": f"{type(e).__name__}: {e}"[:300], "pages": {}, "total": 0}
        results.append(r)
        grand += r["total"]
        per_theme: dict[str, int] = {}
        for key, fails in r["pages"].items():
            th = key.split("|", 1)[1]
            per_theme[th] = per_theme.get(th, 0) + sum(1 for f in fails if "ratio" in f)
        print(f"{r['folder']:48s} {str(r.get('version')):8s} below ratio: {r['total']:4d}  {per_theme}"
              + (f"  FATAL {r['fatal']}" if r.get("fatal") else ""), flush=True)
        if a.verbose:
            for key, fails in r["pages"].items():
                for f in fails:
                    if "ratio" in f:
                        print(f"    {key:36s} {f['ratio']:5.2f} (needs {f['need']}) {f['sel'][:50]:50s} {f['text']!r}")
                    else:
                        print(f"    {key:36s} could not be opened: {f['error'][:90]}")
    (out / "contrast.json").write_text(json.dumps({"results": results, "total": grand}, indent=1))
    print(f"\n{grand} text(s) below the needed ratio in {len(results)} folder(s); wrote {out / 'contrast.json'}")
    return 1 if grand else 0


if __name__ == "__main__":
    sys.exit(main())
