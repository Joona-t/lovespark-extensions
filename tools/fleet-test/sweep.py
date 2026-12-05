"""Headless smoke and layout sweep over LoveSpark extensions. No window opens.

For every extension folder given (default: every folder in store-items.json):
  1. LOAD     Chromium's own verdict from chrome://extensions: did it load, manifest
              warnings, install warnings, runtime errors.
  2. PAGES    every HTML page the extension ships (popup, options, block pages...),
              opened at popup width (360) and, for full pages, phone (375) and
              desktop (1280): console errors, uncaught exceptions, failed requests,
              broken images, sideways scroll, controls that overlap each other,
              touch targets under 32 px, controls with no accessible name, text cut
              off by its box, the Sparky mascot, the theme selector type.
              A screenshot of each is saved.
  3. CONTENT  for extensions that inject into ordinary pages: the fixture pages are
              loaded with and without the extension and compared: errors, nodes and
              style sheets added, JS heap, main-thread time to load, and main-thread
              use while the page sits idle for 6 s (a polling timer shows up here).

Usage:
  python sweep.py                      # all store items
  python sweep.py privacy/lovespark-adblock neurodivergent/anti-brainrot
  python sweep.py --out out/sweep      # where JSON, report and screenshots go
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from common import REPO, browser, display_name, extension_id, fixture_server, manifest, service_worker

# Storage an extension needs before its pages show what a user sees. Without it
# the page under test closes itself (the Porn Blocker's popup opens onboarding and
# closes until onboarding is done) and the sweep recorded only "could not open".
PRESET_STORAGE = {
    "porn-blocker-rewire-brain": {"onboardingComplete": True},
}

SKIP_DIRS = {"node_modules", "tests", "test", "docs", "screenshots", "store-assets", "store", "assets-src", "_metadata", "promo", "marketing", "cws-shots"}
FIXTURE_PAGES = ["small.html", "article.html", "heavy.html"]

LAYOUT_JS = r"""
() => {
  const vis = (el) => {
    const r = el.getBoundingClientRect();
    const s = getComputedStyle(el);
    if (!(r.width > 0 && r.height > 0 && s.visibility !== 'hidden' && s.display !== 'none' && +s.opacity > 0.01)) return false;
    // An element inside a closed menu or a collapsed section is not on screen even though
    // it has a box: a transparent ancestor hides it, and so does an ancestor that clips it
    // away. (The first sweep counted closed theme-menu items lying "over" the footer links.)
    if (el.checkVisibility && !el.checkVisibility({opacityProperty: true, visibilityProperty: true, contentVisibilityAuto: true})) return false;
    for (let p = el.parentElement; p; p = p.parentElement) {
      const ps = getComputedStyle(p);
      if (+ps.opacity <= 0.01) return false;
      // only a box that cuts its content off counts; one that scrolls keeps it reachable
      const cut = v => v === 'hidden' || v === 'clip';
      const pr = p.getBoundingClientRect();
      if (cut(ps.overflowX) && Math.min(r.right, pr.right) - Math.max(r.left, pr.left) < 1) return false;
      if (cut(ps.overflowY) && Math.min(r.bottom, pr.bottom) - Math.max(r.top, pr.top) < 1) return false;
    }
    return true;
  };
  const sel = 'button, a[href], input:not([type=hidden]), select, textarea, [role=button], [role=switch], [role=tab], summary';
  const els = [...document.querySelectorAll(sel)].filter(vis);
  const name = (el) => (el.getAttribute('aria-label') || el.getAttribute('title') || el.innerText || el.value || el.getAttribute('placeholder') || el.id || el.className || el.tagName).toString().trim().slice(0, 40);
  const box = (el) => { const r = el.getBoundingClientRect(); return {x: r.left, y: r.top, w: r.width, h: r.height}; };
  const overlaps = [];
  for (let i = 0; i < els.length; i++) for (let j = i + 1; j < els.length; j++) {
    const a = els[i], b = els[j];
    if (a.contains(b) || b.contains(a)) continue;
    // a checkbox or radio visually inside its own label/switch is one control
    const la = a.closest('label'), lb = b.closest('label');
    if (la && la === lb) continue;
    const ra = a.getBoundingClientRect(), rb = b.getBoundingClientRect();
    const w = Math.min(ra.right, rb.right) - Math.max(ra.left, rb.left);
    const h = Math.min(ra.bottom, rb.bottom) - Math.max(ra.top, rb.top);
    if (w > 2 && h > 2) overlaps.push(`${name(a)} x ${name(b)} (${Math.round(w)}x${Math.round(h)}px)`);
  }
  const hasAccName = (el) => {
    if (el.getAttribute('aria-label') || el.getAttribute('aria-labelledby') || el.getAttribute('title')) return true;
    if (el.tagName === 'INPUT' || el.tagName === 'SELECT' || el.tagName === 'TEXTAREA') {
      if (el.labels && el.labels.length) return true;
      if (el.closest('label')) return true;
      return ['submit', 'button', 'reset'].includes(el.type) && !!el.value;
    }
    if ((el.innerText || '').trim()) return true;
    const img = el.querySelector('img[alt]'); return !!(img && img.alt.trim());
  };
  const small = els.filter(el => {
    const r = el.getBoundingClientRect();
    if (el.tagName === 'A' && getComputedStyle(el).display === 'inline') return false; // links inside text are exempt
    if (el.tagName === 'INPUT' && ['checkbox', 'radio'].includes(el.type)) {
      const l = el.closest('label') || (el.labels && el.labels[0]);
      if (l) { const lr = l.getBoundingClientRect(); return lr.width < 32 || lr.height < 32; }
    }
    return r.width < 32 || r.height < 32;
  }).map(el => { const r = el.getBoundingClientRect(); return `${name(el)} ${Math.round(r.width)}x${Math.round(r.height)}`; });
  const clipped = [...document.querySelectorAll('body *')].filter(el => {
    if (!vis(el) || !el.childNodes.length) return false;
    const direct = [...el.childNodes].some(n => n.nodeType === 3 && n.textContent.trim().length > 2);
    if (!direct) return false;
    const s = getComputedStyle(el);
    if (s.overflowX === 'visible' && s.overflowY === 'visible') return false;
    if (s.textOverflow === 'ellipsis') return false; // a chosen truncation
    return el.scrollWidth > el.clientWidth + 1 || el.scrollHeight > el.clientHeight + 2;
  }).map(el => (el.innerText || '').trim().slice(0, 40));
  const offscreen = els.filter(el => { const r = el.getBoundingClientRect(); return r.right > innerWidth + 1 || r.left < -1; }).map(name);
  const imgs = [...document.images];
  const theme = (() => {
    const s = [...document.querySelectorAll('select')].find(x => /theme/i.test((x.id || '') + (x.name || '') + (x.getAttribute('aria-label') || '') + ((x.labels && x.labels[0] && x.labels[0].innerText) || '')));
    if (s) return 'select';
    const b = [...document.querySelectorAll('button, [role=button]')].find(x => /theme/i.test((x.id || '') + (x.className || '') + (x.getAttribute('aria-label') || '') + (x.innerText || '')));
    if (b) return b.getAttribute('aria-haspopup') || b.getAttribute('aria-expanded') !== null ? 'menu-button' : 'button (check: cycling?)';
    return document.querySelector('[class*=theme i], [id*=theme i]') ? 'other' : 'none';
  })();
  const de = document.documentElement;
  return {
    title: document.title,
    lang: de.getAttribute('lang'),
    size: [de.scrollWidth, de.scrollHeight],
    doc_box: Math.round(de.getBoundingClientRect().height),  // the height Chrome gives a popup window (it cuts at 600)
    sideways_scroll: de.scrollWidth > de.clientWidth + 1,
    text_len: (document.body ? document.body.innerText.trim().length : 0),
    controls: els.length,
    overlaps, small_targets: small, offscreen_controls: offscreen,
    unnamed_controls: els.filter(el => !hasAccName(el)).map(el => el.outerHTML.slice(0, 80)),
    clipped_text: clipped.slice(0, 10),
    broken_images: imgs.filter(i => i.complete && i.naturalWidth === 0).map(i => i.getAttribute('src')),
    images_without_alt: imgs.filter(i => !i.hasAttribute('alt')).map(i => i.getAttribute('src')),
    mascot: imgs.some(i => /sparky|mascot/i.test((i.getAttribute('src') || '') + (i.alt || ''))),
    theme_control: theme,
    reduced_motion_rule: [...document.styleSheets].some(ss => { try { return [...ss.cssRules].some(r => r.media && /prefers-reduced-motion/.test(r.media.mediaText)); } catch (e) { return false; } }),
    font_families: [...new Set(els.concat([document.body]).filter(Boolean).map(e => getComputedStyle(e).fontFamily.split(',')[0].replace(/["']/g, '').trim()))].slice(0, 6),
  };
}
"""


def html_pages(ext: Path) -> list[str]:
    pages = []
    for p in sorted(ext.rglob("*.html")):
        rel = p.relative_to(ext)
        if any(part in SKIP_DIRS or part.startswith(".") for part in rel.parts[:-1]):
            continue
        pages.append(rel.as_posix())
    return pages


REF_RE = re.compile(r'''(?:src|href)\s*=\s*["']([^"'#?]+)''', re.I)


def asset_case_errors(ext: Path) -> list[str]:
    """Files an HTML page points at whose name differs only by letter case, or is missing.

    macOS and Windows open "Mascot.png" when the page asks for "mascot.png"; Linux and
    ChromeOS do not, so this cannot be seen by loading the page on a Mac.
    """
    bad = []
    for rel in html_pages(ext):
        page = ext / rel
        for ref in REF_RE.findall(page.read_text(encoding="utf-8", errors="replace")):
            if re.match(r"^(?:[a-z][a-z0-9+.-]*:|//)", ref, re.I) or ref.startswith(("{", "$", "<")):
                continue  # http:, data:, chrome-extension:, mailto:, templates
            target = (ext / ref.lstrip("/")) if ref.startswith("/") else (page.parent / ref)
            cur = ext.resolve()
            try:
                parts = target.resolve().relative_to(cur).parts
            except ValueError:
                bad.append(f"{rel}: {ref} (points outside the extension)")
                continue
            for part in parts:
                names = {c.name for c in cur.iterdir()} if cur.is_dir() else set()
                if part not in names:
                    twin = next((n for n in names if n.lower() == part.lower()), None)
                    bad.append(f"{rel}: {ref} " + (f"(file on disk is {twin!r})" if twin else "(missing)"))
                    break
                cur = cur / part
    return sorted(set(bad))


def matches_fixture(m: dict) -> bool:
    for cs in m.get("content_scripts", []):
        for pat in cs.get("matches", []):
            if pat in ("<all_urls>", "*://*/*", "http://*/*") or pat.startswith("http://127.0.0.1") or pat.startswith("*://127.0.0.1"):
                return True
    return False


def chrome_verdict(ctx, ext_name_hint: str) -> dict:
    page = ctx.new_page()
    try:
        page.goto("chrome://extensions")
        infos = page.evaluate(
            "() => new Promise(r => chrome.developerPrivate.getExtensionsInfo({includeDisabled: true, includeTerminated: true}, r))"
        )
    except Exception as e:  # noqa: BLE001
        return {"error": f"could not read chrome://extensions: {e}"}
    finally:
        page.close()
    ours = [i for i in infos if i.get("location") == "UNPACKED"]
    if not ours:
        return {"loaded": False, "error": "Chromium did not load the extension"}
    i = ours[0]
    return {
        "loaded": True,
        "id": i["id"],
        "name": i.get("name"),
        "version": i.get("version"),
        "state": i.get("state"),
        "manifest_errors": [e.get("message") for e in i.get("manifestErrors", [])],
        "install_warnings": i.get("installWarnings", []),
        "runtime_errors": [e.get("message") for e in i.get("runtimeErrors", [])],
        "permission_warnings": [p.get("message") for p in (i.get("permissions", {}).get("simplePermissions") or [])]
        + ([i["permissions"]["runtimeHostPermissions"]["hostAccess"]] if i.get("permissions", {}).get("runtimeHostPermissions") else []),
    }


def perf(cdp) -> dict:
    return {m["name"]: m["value"] for m in cdp.send("Performance.getMetrics")["metrics"]}


def fixture_probe(ctx, base: str, name: str) -> dict:
    page = ctx.new_page()
    errs, exc = [], []
    page.on("console", lambda m: errs.append(m.text[:200]) if m.type == "error" else None)
    page.on("pageerror", lambda e: exc.append(str(e)[:200]))
    cdp = ctx.new_cdp_session(page)
    cdp.send("Performance.enable")
    page.goto(f"{base}/{name}", wait_until="load")
    page.wait_for_timeout(1500)
    m_load = perf(cdp)
    dom = page.evaluate(
        "() => ({nodes: document.querySelectorAll('*').length, styles: document.querySelectorAll('style,link[rel=stylesheet]').length,"
        " shadow_hosts: [...document.querySelectorAll('*')].filter(e => e.shadowRoot).length,"
        " html_attrs: document.documentElement.getAttributeNames().length, body_class: document.body.className.slice(0,120)})"
    )
    t0 = time.perf_counter()
    page.wait_for_timeout(6000)
    wall = time.perf_counter() - t0
    m_idle = perf(cdp)
    page.close()
    return {
        "console_errors": errs,
        "exceptions": exc,
        "dom": dom,
        "load_main_ms": round(m_load["TaskDuration"] * 1000),
        "load_script_ms": round(m_load["ScriptDuration"] * 1000),
        "heap_mb": round(m_load["JSHeapUsedSize"] / 1e6, 2),
        "listeners": int(m_load["JSEventListeners"]),
        "idle_main_pct": round((m_idle["TaskDuration"] - m_load["TaskDuration"]) / wall * 100, 2),
        "idle_script_pct": round((m_idle["ScriptDuration"] - m_load["ScriptDuration"]) / wall * 100, 2),
        "idle_style_recalcs": int(m_idle["RecalcStyleCount"] - m_load["RecalcStyleCount"]),
    }


def commit_gate(ext: Path) -> dict:
    """What the repo's commit hook will say about this folder (`ls-check`).

    The hook refuses a commit that contains a folder with any failure, so the sweep
    reports it too: a folder should never reach commit time red. The shared library
    the gate compares against is this checkout's own, not another checkout's.
    """
    exe = shutil.which("ls-check")
    if not exe:
        return {"available": False}
    env = {**os.environ, "LOVESPARK_SHARED_LIB": str(REPO / "infrastructure" / "lovespark-shared-lib")}
    try:
        out = subprocess.run([exe, str(ext), "--json"], capture_output=True, text=True, env=env, timeout=120).stdout
        d = json.loads(out)
    except Exception as e:  # noqa: BLE001
        return {"available": True, "error": f"{type(e).__name__}: {e}"[:200]}
    failed = [c["id"] for cs in d.get("categories", {}).values() for c in cs
              if not c.get("passed") and c.get("severity", "fail") != "warn"]
    return {"available": True, "tool_version": d.get("tool_version"), "fail": failed,
            "pass": d.get("summary", {}).get("total_pass")}


def shared_scope(ext: Path) -> list[str]:
    """Top-level names declared twice by scripts that share one global scope
    (`shared_scope.cjs`). Such a script stops before it runs, and headless Chromium does
    not show that error on chrome://extensions, so the browser part of the sweep cannot
    see it. Empty list when node is missing (reported as such)."""
    node = shutil.which("node")
    if not node:
        return ["node not installed: shared-scope check not run"]
    r = subprocess.run([node, str(Path(__file__).parent / "shared_scope.cjs"), str(ext)],
                       capture_output=True, text=True, timeout=60, cwd=tempfile.gettempdir())
    return [line.split(" ", 2)[-1] for line in r.stdout.splitlines() if line.startswith("DEFECT")]


def sweep_one(ext: Path, base: str, baseline: dict, shots: Path) -> dict:
    m = manifest(ext)
    slug = ext.name
    res = {"slug": slug, "folder": ext.relative_to(REPO).as_posix() if ext.is_relative_to(REPO) else slug,
           "name": display_name(ext), "version": m.get("version"), "pages": {}, "content": {},
           "asset_case_errors": asset_case_errors(ext), "commit_gate": commit_gate(ext),
           "shared_scope": shared_scope(ext)}
    with browser(ext, viewport=(1280, 800)) as (ctx, _profile):
        ext_id = extension_id(ctx, 6) if m.get("background") else None
        res["chrome"] = chrome_verdict(ctx, res["name"])
        ext_id = ext_id or res["chrome"].get("id")
        if not ext_id:
            res["fatal"] = "extension did not load"
            return res
        preset = PRESET_STORAGE.get(slug)
        if preset:
            sw = service_worker(ctx)
            if sw:
                time.sleep(1.0)  # let onInstalled write its defaults first, or they overwrite the preset
                sw.evaluate("(d) => chrome.storage.local.set(d)", preset)
                res["preset_storage"] = preset
            else:
                res["preset_storage_error"] = "no service worker to set the preset through"
        popup = (m.get("action") or {}).get("default_popup")
        for rel in html_pages(ext)[:12]:
            is_popup = rel == popup or Path(rel).name.startswith("popup")
            widths = [360] if is_popup else [375, 1280]
            for w in widths:
                page = ctx.new_page()
                errs, exc, failed = [], [], []
                page.on("console", lambda msg, errs=errs: errs.append(msg.text[:200]) if msg.type == "error" else None)
                page.on("pageerror", lambda e, exc=exc: exc.append(str(e)[:200]))
                page.on("requestfailed", lambda r, failed=failed: failed.append(r.url[-80:]))
                page.set_viewport_size({"width": w, "height": 600 if is_popup else 800})
                key = f"{rel}@{w}"
                try:
                    page.goto(f"chrome-extension://{ext_id}/{rel}", wait_until="load", timeout=15000)
                    page.wait_for_timeout(900)
                    info = page.evaluate(LAYOUT_JS)
                    shot = shots / f"{slug}__{rel.replace('/', '_')}__{w}.png"
                    page.screenshot(path=str(shot), full_page=True)
                    info.update(console_errors=errs, exceptions=exc, failed_requests=failed, is_popup=is_popup)
                except Exception as e:  # noqa: BLE001
                    info = {"open_error": str(e)[:200], "console_errors": errs, "exceptions": exc}
                res["pages"][key] = info
                page.close()
        if matches_fixture(m):
            for name in FIXTURE_PAGES:
                probe = fixture_probe(ctx, base, name)
                b = baseline[name]
                probe["added_nodes"] = probe["dom"]["nodes"] - b["dom"]["nodes"]
                probe["added_styles"] = probe["dom"]["styles"] - b["dom"]["styles"]
                probe["added_heap_mb"] = round(probe["heap_mb"] - b["heap_mb"], 2)
                probe["added_load_main_ms"] = probe["load_main_ms"] - b["load_main_ms"]
                probe["added_listeners"] = probe["listeners"] - b["listeners"]
                res["content"][name] = probe
        res["chrome_after"] = {k: chrome_verdict(ctx, res["name"]).get(k) for k in ("runtime_errors",)}
    return res


def issue_counts(r: dict) -> dict:
    c = {"assets": len(r.get("asset_case_errors", [])), "console": 0, "exceptions": 0, "failed_req": 0, "overlap": 0, "small": 0, "unnamed": 0, "sideways": 0, "clipped": 0, "broken_img": 0, "tall_popup": 0}
    c["gate_fail"] = len((r.get("commit_gate") or {}).get("fail") or [])
    c["scope_redeclared"] = len(r.get("shared_scope") or [])
    for p in r.get("pages", {}).values():
        c["console"] += len(p.get("console_errors", []))
        c["exceptions"] += len(p.get("exceptions", [])) + (1 if p.get("open_error") else 0)
        c["failed_req"] += len(p.get("failed_requests", []))
        c["overlap"] += len(p.get("overlaps", []))
        c["small"] += len(p.get("small_targets", []))
        c["unnamed"] += len(p.get("unnamed_controls", []))
        c["sideways"] += 1 if p.get("sideways_scroll") else 0
        c["clipped"] += len(p.get("clipped_text", []))
        c["broken_img"] += len(p.get("broken_images", []))
        # A popup whose document box is over 600 px is cut by Chrome and scrolls as a
        # whole. Counted since 2026-12-05: a library sync made every popup 26 px taller
        # and four crossed the limit, which no other count showed.
        c["tall_popup"] += 1 if p.get("is_popup") and (p.get("doc_box") or 0) > 600 else 0
    return c


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("folders", nargs="*")
    ap.add_argument("--out", default="out/sweep")
    a = ap.parse_args()
    out = Path(a.out)
    shots = out / "shots"
    shots.mkdir(parents=True, exist_ok=True)
    if a.folders:
        exts = [Path(f).resolve() if Path(f).exists() else (REPO / f) for f in a.folders]
    else:
        items = json.loads((Path(__file__).parent / "store-items.json").read_text())["items"]
        exts = [REPO / i["folder"] for i in items if i.get("folder")]
    results = []
    with fixture_server() as base:
        with browser(None) as (ctx, _):
            baseline = {n: fixture_probe(ctx, base, n) for n in FIXTURE_PAGES}
        print("baseline (no extension):", {n: (b["dom"]["nodes"], b["heap_mb"], b["load_main_ms"], b["idle_main_pct"]) for n, b in baseline.items()}, flush=True)
        for ext in exts:
            t0 = time.time()
            try:
                r = sweep_one(ext, base, baseline, shots)
            except Exception as e:  # noqa: BLE001
                r = {"slug": ext.name, "fatal": f"{type(e).__name__}: {e}"[:300]}
            results.append(r)
            c = issue_counts(r)
            heavy = r.get("content", {}).get("heavy.html", {})
            print(f"{r['slug']:34s} {time.time()-t0:5.1f}s  pages={len(r.get('pages', {})):2d}  {c}"
                  + (f"  heavy:+{heavy.get('added_nodes')}nodes +{heavy.get('added_heap_mb')}MB idle {heavy.get('idle_main_pct')}%" if heavy else "")
                  + (f"  FATAL {r['fatal']}" if r.get("fatal") else ""), flush=True)
    (out / "sweep.json").write_text(json.dumps({"baseline": baseline, "results": results}, indent=1))
    print("wrote", out / "sweep.json")
    return 0


if __name__ == "__main__":
    sys.exit(main())
