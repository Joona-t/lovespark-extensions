"""Selector inventory for Anti Brainrot on live YouTube (logged out, no extension loaded).

Produced selector-inventory-2026-12-05.md. Prints JSON: per page, per selector, the number
of matching elements and how many of them are visible. Answers YouTube's EU consent form
with "Reject all" on youtube.com's own form only.

Usage (from the repo root, with Playwright installed as in tools/fleet-test/README.md):
    python neurodivergent/anti-brainrot/tests/selector_inventory.py <styles.css> > inventory.json
"""
import json, re, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "tools" / "fleet-test"))
from common import browser

css = Path(sys.argv[1]).read_text()
rules = []  # (feature, selector)
for block in re.finditer(r"([^{}]+)\{[^}]*\}", re.sub(r"/\*.*?\*/", "", css, flags=re.S)):
    for sel in block.group(1).split(","):
        sel = sel.strip()
        m = re.match(r"body((?::not\(\.ab-show-[a-z]+\))+)\s+(.*)", sel)
        if m:
            rules.append((re.findall(r"ab-show-([a-z]+)", m.group(1))[0], m.group(2)))
EXTRA = [  # candidate selectors, not in the extension, to see what Shorts look like today
    ("cand-shorts", 'a[href^="/shorts/"]'),
    ("cand-shorts", 'ytm-shorts-lockup-view-model'),
    ("cand-shorts", 'ytm-shorts-lockup-view-model-v2'),
    ("cand-shorts", 'grid-shelf-view-model'),
    ("cand-shorts", 'ytd-rich-shelf-renderer'),
    ("cand-shorts", 'ytd-reel-shelf-renderer'),
    ("cand-shorts", 'ytd-rich-section-renderer'),
    ("cand-shorts", 'ytd-video-renderer:has(a[href^="/shorts/"])'),
    ("cand-shorts", 'yt-lockup-view-model:has(a[href^="/shorts/"])'),
    ("cand-shorts", 'ytd-guide-entry-renderer:has(a[href="/shorts/"])'),
    ("cand-shorts", 'ytd-guide-entry-renderer:has(a[href^="/shorts"])'),
    ("cand-shorts", 'ytd-mini-guide-entry-renderer:has(a[href^="/shorts"])'),
    ("cand-shorts", 'ytd-reel-video-renderer'),
    ("cand-shorts", 'ytd-shorts'),
    ("cand-shorts", 'yt-chip-cloud-chip-renderer'),
    ("cand-shorts", 'yt-tab-shape'),
    ("cand-shorts", 'ytd-search-header-renderer'),
    ("cand-side", '#secondary #related'),
    ("cand-side", 'ytd-watch-flexy #secondary'),
    ("cand-side", 'ytd-watch-flexy #chat-container'),
    ("cand-side", '#secondary #chat-container'),
    ("cand-side", 'ytd-watch-flexy #chat'),
    ("cand-side", 'yt-lockup-view-model'),
    ("cand-side", 'ytd-compact-video-renderer'),
    ("cand-mix", 'yt-lockup-view-model:has(a[href*="start_radio=1"])'),
    ("cand-mix", 'a[href*="start_radio=1"]'),
    ("cand-buttons", 'segmented-like-dislike-button-view-model'),
    ("cand-buttons", '#actions'),
    ("cand-autoplay", '.ytp-autonav-toggle'),
    ("cand-autoplay", '.ytp-autonav-toggle-button'),
    ("cand-autoplay", 'button[data-tooltip-target-id="ytp-autonav-toggle-button"]'),
    ("cand-home", 'ytd-browse[page-subtype="home"]'),
    ("cand-home", 'ytd-rich-item-renderer'),
    ("cand-home", 'ytd-feed-nudge-renderer'),
]
rules += EXTRA

JS = """(sels) => sels.map(s => { let all; try { all = [...document.querySelectorAll(s)]; } catch (e) { return [s, -1, -1]; }
  const vis = all.filter(e => { const r = e.getBoundingClientRect(); const cs = getComputedStyle(e); return r.width > 0 && r.height > 0 && cs.display !== 'none' && cs.visibility !== 'hidden'; });
  return [s, all.length, vis.length]; })"""

DUMP = """() => ({
  secondaryInner: [...document.querySelectorAll('#secondary-inner > *')].map(e => e.tagName.toLowerCase() + '#' + e.id + (e.hidden ? '[hidden]' : '') + ' ' + Math.round(e.getBoundingClientRect().height)),
  secondaryChildren: [...document.querySelectorAll('#secondary > *')].map(e => e.tagName.toLowerCase() + '#' + e.id),
  chatFrames: [...document.querySelectorAll('ytd-live-chat-frame')].map(e => ({id: e.id, hidden: e.hidden, parent: e.parentElement && (e.parentElement.tagName + '#' + e.parentElement.id), h: Math.round(e.getBoundingClientRect().height)})),
  guideShorts: [...document.querySelectorAll('ytd-guide-entry-renderer a, ytd-mini-guide-entry-renderer a')].filter(a => /short/i.test(a.getAttribute('href') || '') || /short/i.test(a.getAttribute('title') || '')).map(a => a.outerHTML.slice(0, 200)),
  shortsLinksParents: [...new Set([...document.querySelectorAll('a[href^="/shorts/"]')].map(a => { const p = []; let e = a; for (let i = 0; i < 12 && e; i++) { e = e.parentElement; if (e && e.tagName.includes('-')) p.push(e.tagName.toLowerCase()); } return p.slice(0, 6).join('<'); }))].slice(0, 12),
  tabs: [...document.querySelectorAll('yt-tab-shape')].map(t => t.getAttribute('tab-title')),
  autonav: [...document.querySelectorAll('[class*="autonav"]')].map(e => e.className + ' ' + (e.getAttribute('aria-checked') || '')).slice(0, 6),
  ytdApp: !!document.querySelector('ytd-app'), lang: document.documentElement.lang,
})"""

def consent(page):
    # youtube.com's own consent form: either consent.youtube.com or the in-page lightbox
    if "consent.youtube.com" in page.url:
        page.locator('button:has-text("Reject all")').first.click()
        page.wait_for_load_state("domcontentloaded"); page.wait_for_timeout(2000)
        return
    try:
        btn = page.locator('ytd-consent-bump-v2-lightbox button:has-text("Reject all")').first
        btn.wait_for(state="visible", timeout=5000)
        btn.click(); page.wait_for_timeout(2500)
    except Exception:
        pass

out = {}
with browser(None) as (ctx, _):
    page = ctx.new_page()
    def go(url, wait=6000):
        page.goto(url, wait_until="domcontentloaded", timeout=40000)
        consent(page)
        page.wait_for_timeout(wait)
        page.mouse.wheel(0, 1500); page.wait_for_timeout(1500); page.mouse.wheel(0, -1500); page.wait_for_timeout(500)
    try:
        go("https://www.youtube.com/")
    except Exception as e:
        print("SKIP", e); sys.exit(2)
    if "youtube.com" not in page.url:
        print("SKIP landed", page.url); sys.exit(2)
    pages = {"home": "https://www.youtube.com/",
             "search": "https://www.youtube.com/results?search_query=cats",
             "watch": "https://www.youtube.com/watch?v=jNQXAC9IVRw",
             "watch2": "https://www.youtube.com/watch?v=dQw4w9WgXcQ",
             "channel": "https://www.youtube.com/@MrBeast",
             "live": "https://www.youtube.com/@LofiGirl/live"}
    found_short = None
    sels = [s for _, s in rules]
    for name, url in pages.items():
        go(url)
        out[name] = {"url": page.url, "counts": page.evaluate(JS, sels), "dump": page.evaluate(DUMP)}
        if not found_short:
            found_short = page.evaluate("() => { const a = document.querySelector('a[href^=\"/shorts/\"]'); return a && a.getAttribute('href'); }")
    if found_short:
        go("https://www.youtube.com" + found_short.split("?")[0])
        out["shorts"] = {"url": page.url, "counts": page.evaluate(JS, sels),
                         "playing": page.evaluate("() => [...document.querySelectorAll('video')].map(v => ({paused: v.paused, t: v.currentTime, w: v.getBoundingClientRect().width}))")}
    out["_short"] = found_short
    out["_rules"] = rules
print(json.dumps(out))
