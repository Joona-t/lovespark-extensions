"""Probes for the four 2026-10-02 packages brought into git on 2026-12-05
(Reddit ad blocker, Notes, Aaron, Focus Blossom). Two probes per extension, each for
a behaviour fix the October package brings. Same convention as probes.py:
    DEFECT  the defect is there (exit code 1 overall)
    OK      it is not
    SKIP    it could not be decided, with the reason

Every probe runs offline. Publisher and Reddit pages are fixtures served by Playwright
at the real URL (the content scripts only match those hosts); OpenAlex is answered by a
mock. So these check the extension's own logic, not Reddit's or a publisher's current
markup (that needs a live, logged-out page and is out of scope here).

Usage:  python probe_oct_b.py [name ...] [--use KEY=DIR ...]
        KEY is reddit, notes, aaron or blossom; DIR is another build of that extension,
        e.g. the unmodified code from `git archive HEAD <folder> | tar -x -C <dir>`.
"""
from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from common import REPO, browser, extension_id

RESULTS: list[tuple[str, str, str]] = []
OVERRIDE: dict[str, Path] = {}
FOLDERS = {
    "reddit": "privacy/lovespark-reddit-promoted-block",
    "notes": "productivity/lovespark-notes",
    "aaron": "reading/public-knowledge-unblocker",
    "blossom": "neurodivergent/focus-blossom",
}


def ext_dir(key: str) -> Path:
    return OVERRIDE.get(key, REPO / FOLDERS[key])


def report(name: str, verdict: str, detail: str):
    RESULTS.append((name, verdict, detail))
    print(f"{verdict:7s} {name}: {detail}", flush=True)


def serve(ctx, url_glob: str, html: str):
    ctx.route(url_glob, lambda route: route.fulfill(status=200, content_type="text/html; charset=utf-8", body=html))


# ─── Reddit ───────────────────────────────────────────────────────────────────

REDDIT_PAGE = """<!doctype html><html><head><title>reddit fixture</title></head><body>
<div id="feed">
  <shreddit-post id="normal" class="Post"><span>An ordinary post</span></shreddit-post>
  <div class="thing" id="normal-old"><a>An ordinary old-Reddit link</a></div>
</div></body></html>"""


def _reddit_root_insert(url: str, make_ad_js: str, name: str):
    ext = ext_dir("reddit")
    with browser(ext) as (ctx, _):
        serve(ctx, url + "**", REDDIT_PAGE)
        page = ctx.new_page()
        page.goto(url, wait_until="load")
        page.wait_for_timeout(800)  # content script runs at document_end, then observes
        # Insert the ad as the mutation root itself (one appendChild of the ad element).
        page.evaluate(f"() => {{ const ad = ({make_ad_js})(); ad.id = 'probe-ad'; document.getElementById('feed').appendChild(ad); }}")
        page.wait_for_timeout(600)
        ad = page.evaluate("() => getComputedStyle(document.getElementById('probe-ad')).display")
        normal = page.evaluate("() => [...document.querySelectorAll('#normal, #normal-old')].map(e => getComputedStyle(e).display)")
        page.close()
    if "none" in normal:
        report(name, "DEFECT", f"an ordinary post was hidden ({normal})")
    elif ad != "none":
        report(name, "DEFECT", f"ad inserted as the mutation root is still shown (display: {ad})")
    else:
        report(name, "OK", f"ad inserted as the mutation root hidden; ordinary posts shown ({normal})")


def probe_reddit_new(base=None):
    """findings/lovespark-reddit-promoted-block.md P1-2: sweep() only searched the added
    node's descendants, so a <shreddit-ad-post> inserted as the added node itself stayed
    visible. The October package (1.0.30 rebuild) also matches the root."""
    _reddit_root_insert(
        "https://www.reddit.com/r/probe/",
        "() => { const e = document.createElement('shreddit-ad-post'); e.textContent = 'Sponsored offer'; return e; }",
        "reddit hides an ad inserted as the mutation root (new Reddit)",
    )


def probe_reddit_old(base=None):
    """Same fix, old Reddit path: a promoted `div.thing.promoted` appended directly."""
    _reddit_root_insert(
        "https://old.reddit.com/r/probe/",
        "() => { const e = document.createElement('div'); e.className = 'thing promoted'; e.textContent = 'Sponsored link'; return e; }",
        "reddit hides an ad inserted as the mutation root (old Reddit)",
    )


# ─── Notes ────────────────────────────────────────────────────────────────────

def probe_notes_fonts(base=None):
    """findings/lovespark-notes.md P0-1: popup.html and app.html linked Google Fonts, so
    every open sent a request to fonts.googleapis.com. The October package removed them."""
    name = "notes opens without contacting Google Fonts"
    ext = ext_dir("notes")
    seen: list[str] = []
    with browser(ext) as (ctx, _):
        ctx.route("https://fonts.googleapis.com/**", lambda r: r.abort())
        ctx.route("https://fonts.gstatic.com/**", lambda r: r.abort())
        ext_id = extension_id(ctx, 8)
        if not ext_id:
            report(name, "SKIP", "service worker did not start")
            return
        for path in ("popup/popup.html", "app/app.html"):
            page = ctx.new_page()
            page.on("request", lambda req, p=path: seen.append(f"{p} -> {req.url[:70]}") if "fonts.g" in req.url else None)
            page.goto(f"chrome-extension://{ext_id}/{path}", wait_until="load")
            page.wait_for_timeout(800)
            page.close()
    if seen:
        report(name, "DEFECT", f"{len(seen)} request(s): {seen[:2]}")
    else:
        report(name, "OK", "popup and app made no request to fonts.googleapis.com or fonts.gstatic.com")


def probe_notes_signin(base=None):
    """findings/lovespark-notes.md P0-2/P0-3: the manifest asked for the `identity`
    permission with a placeholder OAuth client id that can never sign in (the sync area
    itself was already hidden at runtime on 1.0.42). The October package dropped
    identity and oauth2. DEFECT when either is still granted or the sync area shows."""
    name = "notes requests no identity permission or placeholder OAuth client"
    ext = ext_dir("notes")
    with browser(ext) as (ctx, _):
        ext_id = extension_id(ctx, 8)
        if not ext_id:
            report(name, "SKIP", "service worker did not start")
            return
        page = ctx.new_page()
        page.goto(f"chrome-extension://{ext_id}/app/app.html", wait_until="load")
        page.wait_for_timeout(1200)
        state = page.evaluate("""() => {
            const a = document.getElementById('syncArea');
            const m = chrome.runtime.getManifest();
            return {identity: typeof chrome.identity !== 'undefined',
                    clientId: (m.oauth2 || {}).client_id || null,
                    syncShown: !!a && getComputedStyle(a).display !== 'none' && a.getBoundingClientRect().height > 0};
        }""")
        page.close()
    if state["identity"] or state["clientId"] or state["syncShown"]:
        report(name, "DEFECT", f"identity API: {state['identity']}, oauth2 client_id: {state['clientId']}, sync area shown: {state['syncShown']}")
    else:
        report(name, "OK", "no identity API, no oauth2 block, sync area hidden")


def _notes_popup(ctx, width=360):
    ext_id = extension_id(ctx, 8)
    if not ext_id:
        return None
    page = ctx.new_page()
    page.set_viewport_size({"width": width, "height": 600})
    page.goto(f"chrome-extension://{ext_id}/popup/popup.html", wait_until="load")
    page.wait_for_timeout(900)
    return page


MENU_STATE_JS = """() => {
    const t = document.getElementById('themeToggle'), m = document.getElementById('themeMenu');
    const a = document.activeElement;
    return {open: !!m && m.classList.contains('open') && getComputedStyle(m).display !== 'none',
            expanded: t && t.getAttribute('aria-expanded'),
            focus: a === t ? 'trigger' : (a && a.classList.contains('theme-option') ? 'option:' + a.dataset.theme : (a ? a.tagName : 'none')),
            theme: [...document.body.classList].find(c => c.startsWith('theme-')) || ''};
}"""


def probe_notes_theme_keyboard(base=None):
    """2026-12-05 (Notes 1.0.45): the popup's own theme script opened the menu on click
    only: no aria-expanded updates, no arrow keys, Escape did nothing, focus stayed on
    the trigger. The shared LoveSpark menu button (lib/lovespark-theme.js, commit
    75c7ca1) replaces it. Same key sequence as probe_sharedlib.py."""
    name = "notes popup theme menu works by keyboard"
    ext = ext_dir("notes")
    with browser(ext) as (ctx, _):
        page = _notes_popup(ctx)
        if page is None:
            report(name, "SKIP", "service worker did not start")
            return
        closed = {"open": None, "expanded": None, "focus": "popup closed", "theme": ""}
        s = lambda: closed if page.is_closed() else page.evaluate(MENU_STATE_JS)  # noqa: E731

        def press(key):
            if not page.is_closed():
                try:
                    page.keyboard.press(key)
                    page.wait_for_timeout(150)
                except Exception:  # noqa: BLE001 (the popup closing itself is the finding)
                    pass

        page.focus("#themeToggle"); press("Enter"); a = s()
        press("ArrowDown"); b = s()
        press("Enter"); c = s()
        if not page.is_closed():
            page.focus("#themeToggle")
        press("ArrowDown"); d = s()
        press("Escape"); e = s()
        if not page.is_closed():
            page.close()
    trail = (f"Enter: open={a['open']} focus={a['focus']}; ArrowDown: focus={b['focus']}; "
             f"Enter: {c['theme']} open={c['open']} focus={c['focus']}; ArrowDown: open={d['open']}; "
             f"Escape: open={e['open']} focus={e['focus']} aria-expanded={e['expanded']}")
    ok = (all(x is not closed for x in (a, b, c, d, e)) and a["open"] and a["focus"].startswith("option:") and a["expanded"] == "true"
          and b["focus"].startswith("option:") and b["focus"] != a["focus"]
          and c["theme"] == "theme-" + b["focus"].split(":", 1)[1] and not c["open"] and c["focus"] == "trigger"
          and d["open"] and d["focus"].startswith("option:")
          and not e["open"] and e["focus"] == "trigger" and e["expanded"] == "false")
    report(name, "OK" if ok else "DEFECT", trail)


def probe_notes_no_sideways(base=None):
    """2026-12-05 (Notes 1.0.45): popup body was 380 px wide, so at the 360 px popup
    width the page scrolled sideways and the header's last button sat off screen
    (sweep: sideways scroll, 'Open full app' offscreen)."""
    name = "notes popup has no sideways scroll at 360 px"
    ext = ext_dir("notes")
    with browser(ext) as (ctx, _):
        page = _notes_popup(ctx)
        if page is None:
            report(name, "SKIP", "service worker did not start")
            return
        r = page.evaluate("""() => {
            const de = document.documentElement;
            const off = [...document.querySelectorAll('button, textarea, input, a[href]')]
              .filter(e => { const b = e.getBoundingClientRect(); return b.width > 0 && (b.right > innerWidth + 0.5 || b.left < -0.5); })
              .map(e => e.id || e.className || e.tagName);
            return {scrollW: de.scrollWidth, clientW: de.clientWidth, off};
        }""")
        page.close()
    if r["scrollW"] > r["clientW"] or r["off"]:
        report(name, "DEFECT", f"content {r['scrollW']} px in a {r['clientW']} px popup; off screen: {r['off'][:4]}")
    else:
        report(name, "OK", f"content {r['scrollW']} px fits {r['clientW']} px; no control off screen")


def probe_notes_markdown(base=None):
    """findings/lovespark-notes.md P1 (markdown bug): highlightCode ran its number rule
    over escaped HTML, so `'hi'` in a js code block showed as `&#39;hi&#39;`. 1.0.45
    builds the preview from DOM nodes and highlights the raw text. Also checks that a
    note's markup stays text (no element is created from note content)."""
    name = "notes markdown preview keeps quotes and never turns note text into markup"
    ext = ext_dir("notes")
    md = "```js\nconst a = 'hi'; // 42\n```\n**bold** <img src=x onerror=alert(1)> [[Page]]"
    with browser(ext) as (ctx, _):
        ext_id = extension_id(ctx, 8)
        if not ext_id:
            report(name, "SKIP", "service worker did not start")
            return
        page = ctx.new_page()
        page.goto(f"chrome-extension://{ext_id}/app/app.html", wait_until="load")
        r = page.evaluate("""async (md) => {
            const { renderMarkdown } = await import(chrome.runtime.getURL('shared/markdown.js'));
            const out = renderMarkdown(md);
            const box = document.createElement('div');
            if (typeof out === 'string') box.innerHTML = out; else box.appendChild(out);
            const code = box.querySelector('pre code');
            return {code: code ? code.textContent.trim() : null,
                    strings: [...box.querySelectorAll('.hl-string')].map(e => e.textContent),
                    img: box.querySelectorAll('img').length,
                    bold: (box.querySelector('strong') || {}).textContent || null,
                    wiki: (box.querySelector('.wiki-link') || {dataset: {}}).dataset.link || null};
        }""", md)
        page.close()
    good = (r["code"] == "const a = 'hi'; // 42" and r["strings"] == ["'hi'"] and r["img"] == 0
            and r["bold"] == "bold" and r["wiki"] == "Page")
    report(name, "OK" if good else "DEFECT", json.dumps(r, ensure_ascii=False)[:200])


def probe_notes_draft_resume(base=None):
    """2026-12-05 (Notes 1.0.46, from open pull request 7): the popup resumed a recent
    draft only while its index entry had no title, but every autosave writes a title
    (the first line of the note). So after the first save a reopened popup started a
    new empty note and the draft could only be found in the full app."""
    name = "notes popup reopens the draft typed a moment ago"
    ext = ext_dir("notes")
    text = "milk and eggs\nsecond line"
    with browser(ext) as (ctx, _):
        page = _notes_popup(ctx)
        if page is None:
            report(name, "SKIP", "service worker did not start")
            return
        page.fill("#noteContent", text)
        page.wait_for_timeout(1500)   # autosave runs 800 ms after the last key
        page.close()
        page = _notes_popup(ctx)
        got = page.evaluate("() => document.getElementById('noteContent').value")
        title_shown = page.evaluate("() => getComputedStyle(document.getElementById('noteTitle')).display !== 'none'")
        # a second line typed into the reopened popup must land in the same note
        page.fill("#noteContent", got + "\nthird line")
        page.wait_for_timeout(1500)
        notes = page.evaluate("""async () => {
            const all = await chrome.storage.local.get(null);
            const idx = Object.values(all).find(v => v && Array.isArray(v.notes));
            return idx ? idx.notes.filter(n => !n.deletedAt).map(n => n.title) : null;
        }""")
        page.close()
    detail = f"reopened popup shows {got!r}; notes in the index: {notes}; title field shown: {title_shown}"
    good = got == text and notes is not None and len(notes) == 1 and not title_shown
    report(name, "OK" if good else "DEFECT", detail[:240])


def probe_notes_empty_reuse(base=None):
    """2026-12-05 (Notes 1.0.46): the popup creates its note the moment it opens. Opened
    and closed without typing, then opened again more than 5 minutes later, it created a
    second empty note, and one more on every later open."""
    name = "notes popup reuses its untouched empty note instead of adding another"
    ext = ext_dir("notes")
    with browser(ext) as (ctx, _):
        page = _notes_popup(ctx)
        if page is None:
            report(name, "SKIP", "service worker did not start")
            return
        aged = page.evaluate("""async () => {
            const all = await chrome.storage.local.get(null);
            const key = Object.keys(all).find(k => all[k] && Array.isArray(all[k].notes));
            if (!key || all[key].notes.length !== 1) return null;
            all[key].notes[0].updatedAt -= 10 * 60 * 1000;
            if (all[key].notes[0].createdAt) all[key].notes[0].createdAt -= 10 * 60 * 1000;
            await chrome.storage.local.set({[key]: all[key]});
            return key;
        }""")
        page.close()
        if not aged:
            report(name, "SKIP", "could not find one note in the index after the first open")
            return
        page = _notes_popup(ctx)
        n = page.evaluate("""async (key) => (await chrome.storage.local.get(key))[key].notes.filter(n => !n.deletedAt).length""", aged)
        page.close()
    report(name, "OK" if n == 1 else "DEFECT", f"{n} note(s) in the index after opening the popup twice, 10 minutes apart, without typing")


# ─── Aaron ────────────────────────────────────────────────────────────────────

def aaron_page(doi: str) -> str:
    return f"""<!doctype html><html><head><title>Probe article</title>
<meta name="citation_doi" content="{doi}"><meta name="citation_title" content="Probe article">
</head><body><h1>Probe article</h1><p>Abstract text.</p></body></html>"""


OPENALEX_OK = {
    "title": "Probe article", "publication_year": 2024, "authorships": [],
    "primary_location": {"is_oa": False},
    "best_oa_location": {"is_oa": True, "pdf_url": "https://arxiv.org/pdf/2401.00001", "version": "submittedVersion",
                         "source": {"display_name": "arXiv"}},
    "locations": [],
}


def _aaron_run(doi: str, status: int, click: bool):
    """Load a publisher fixture page; returns (openalex requests before click, after, panel text, cached)."""
    ext = ext_dir("aaron")
    calls: list[str] = []

    def openalex(route):
        calls.append(route.request.url)
        hdr = {"Access-Control-Allow-Origin": "*"}
        if status == 200:
            route.fulfill(status=200, content_type="application/json", headers=hdr, body=json.dumps(OPENALEX_OK))
        else:
            route.fulfill(status=status, content_type="application/json", headers=hdr, body="{}")

    with browser(ext) as (ctx, _):
        serve(ctx, "https://www.nature.com/articles/**", aaron_page(doi))
        ctx.route("https://api.openalex.org/**", openalex)
        page = ctx.new_page()
        page.goto("https://www.nature.com/articles/probe", wait_until="load")
        page.wait_for_timeout(2500)
        before = len(calls)
        if click:
            btn = page.query_selector("#aaron-panel button.aaron-request-btn")
            if btn:
                btn.click()
            page.wait_for_timeout(1500)
        text = page.evaluate("() => (document.getElementById('aaron-panel') || {}).innerText || ''")
        cached = page.evaluate(f"() => sessionStorage.getItem('aaron:' + {json.dumps(doi)})")
        page.close()
    return before, len(calls), text, cached


def probe_aaron_click(base=None):
    """findings/public-knowledge-unblocker.md P0-1: the DOI of every article viewed was
    sent to OpenAlex on page load. The October package asks first: one request, on click."""
    name = "aaron sends the DOI only after the click"
    before, after, text, _ = _aaron_run("10.5555/probe.click", 200, click=True)
    if before > 0:
        report(name, "DEFECT", f"{before} OpenAlex request(s) before any click")
    elif after != 1 or "arxiv" not in text.lower():
        report(name, "DEFECT", f"after the click: {after} request(s); panel: {text[:80]!r}")
    else:
        report(name, "OK", "0 requests before the click, 1 after, result shown")


def probe_aaron_failure(base=None):
    """October package fix: a failed OpenAlex lookup was cached for the session as
    'No open-access version found', so the paper read as having no copy until the tab
    closed. Now the panel says OpenAlex could not be reached and nothing is cached."""
    name = "aaron does not cache a failed lookup"
    doi = "10.5555/probe.fail"
    _, after, text, cached = _aaron_run(doi, 503, click=True)
    if after == 0:
        report(name, "SKIP", "no lookup was made")
    elif cached:
        report(name, "DEFECT", f"failed lookup cached ({cached[:60]}); panel: {text.splitlines()[-3:] if text else ''}")
    elif "could not be reached" not in text:
        report(name, "DEFECT", f"panel does not say the lookup failed: {text[:80]!r}")
    else:
        report(name, "OK", "nothing cached; panel says OpenAlex could not be reached")


# ─── Focus Blossom ──────────────────────────────────────────────────────────────

# Same exclusions as scripts/build-zips.sh (Claude x LoveSpark/scripts), then its Chrome step.
BUILD_EXCLUDES = [".git/", ".gitignore", ".zipignore", ".claude/", "__pycache__/", "node_modules/", ".DS_Store",
                  "_cws/", "cws-shots/", "BUGS_AND_ITERATIONS.md", "CHANGELOG.md", "SHIP-REPORT-*.md",
                  "generate_icons.py", "generate_mascot.py", "*.md.bak", "*.log"]


def shipped_build(src: Path, dest: Path) -> Path:
    """The Chrome package the build script would make from `src` (honours .zipignore)."""
    args = ["rsync", "-a"] + [f"--exclude={e}" for e in BUILD_EXCLUDES]
    if (src / ".zipignore").is_file():
        args.append(f"--exclude-from={src / '.zipignore'}")
    subprocess.run(args + [f"{src}/", f"{dest}/"], check=True)
    m = json.loads((dest / "manifest.json").read_text(encoding="utf-8-sig"))
    m.pop("browser_specific_settings", None)
    bg = m.get("background", {})
    if "scripts" in bg and "service_worker" in bg:
        bg.pop("scripts")
    (dest / "manifest.json").write_text(json.dumps(m, indent=2))
    return dest


def _blossom_popup():
    """Open the shipped build's popup; returns (failed requests, base.css rules applied, theme.js loaded)."""
    tmp = Path(tempfile.mkdtemp(prefix="ls-oct-b-"))
    try:
        build = shipped_build(ext_dir("blossom"), tmp / "build")
        with browser(build) as (ctx, _):
            ext_id = extension_id(ctx, 8)
            if not ext_id:
                return None
            page = ctx.new_page()
            failed: list[str] = []
            page.on("requestfailed", lambda r: failed.append(r.url.split(ext_id)[-1]))
            page.goto(f"chrome-extension://{ext_id}/popup.html", wait_until="load")
            page.wait_for_timeout(800)
            base_rules = page.evaluate("""() => { for (const s of document.styleSheets) {
                if ((s.href || '').endsWith('lib/lovespark-base.css')) { try { return s.cssRules.length; } catch { return -1; } } }
                return 0; }""")
            theme_loaded = page.evaluate("() => typeof LoveSparkTheme !== 'undefined'")
            page.close()
        return failed, base_rules, theme_loaded
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def probe_blossom_base_css(base=None):
    """READ_ME_FIRST.md of the October packages: 'Repaired package exclusions that omitted
    the referenced base stylesheet and theme script'. The repo's .zipignore still dropped
    lib/lovespark-base.css, so the shipped popup asked for a file that is not there."""
    name = "focus-blossom shipped popup has its base stylesheet"
    r = _blossom_popup()
    if r is None:
        report(name, "SKIP", "service worker did not start")
        return
    failed, base_rules, _ = r
    miss = [f for f in failed if "lovespark-base.css" in f]
    if miss or base_rules <= 0:
        report(name, "DEFECT", f"lib/lovespark-base.css missing from the package (failed: {miss}, rules: {base_rules})")
    else:
        report(name, "OK", f"lib/lovespark-base.css shipped, {base_rules} rules applied; failed requests: {failed or 'none'}")


def probe_blossom_theme_js(base=None):
    """Same package fix: lib/lovespark-theme.js, loaded by popup.html, was excluded too."""
    name = "focus-blossom shipped popup has its theme script"
    r = _blossom_popup()
    if r is None:
        report(name, "SKIP", "service worker did not start")
        return
    failed, _, theme_loaded = r
    miss = [f for f in failed if "lovespark-theme.js" in f]
    if miss or not theme_loaded:
        report(name, "DEFECT", f"lib/lovespark-theme.js missing from the package (failed: {miss}, loaded: {theme_loaded})")
    else:
        report(name, "OK", f"lib/lovespark-theme.js shipped and loaded; failed requests: {failed or 'none'}")


PROBES = {
    "reddit-new": probe_reddit_new,
    "reddit-old": probe_reddit_old,
    "notes-fonts": probe_notes_fonts,
    "notes-signin": probe_notes_signin,
    "notes-theme-keyboard": probe_notes_theme_keyboard,
    "notes-no-sideways": probe_notes_no_sideways,
    "notes-markdown": probe_notes_markdown,
    "notes-draft-resume": probe_notes_draft_resume,
    "notes-empty-reuse": probe_notes_empty_reuse,
    "aaron-click": probe_aaron_click,
    "aaron-failure": probe_aaron_failure,
    "blossom-base-css": probe_blossom_base_css,
    "blossom-theme-js": probe_blossom_theme_js,
}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("names", nargs="*")
    ap.add_argument("--use", action="append", default=[], metavar="KEY=DIR",
                    help="test another build: reddit, notes, aaron or blossom = folder")
    a = ap.parse_args()
    for u in a.use:
        k, v = u.split("=", 1)
        if k not in FOLDERS:
            ap.error(f"unknown key {k}; use one of {sorted(FOLDERS)}")
        OVERRIDE[k] = Path(v).resolve()
    for n in a.names or list(PROBES):
        try:
            PROBES[n]()
        except Exception as e:  # noqa: BLE001
            report(n, "SKIP", f"probe crashed: {type(e).__name__}: {str(e)[:160]}")
    bad = sum(1 for _, v, _ in RESULTS if v == "DEFECT")
    print(f"\n{bad} defect(s), {sum(1 for _, v, _ in RESULTS if v == 'OK')} ok, {sum(1 for _, v, _ in RESULTS if v == 'SKIP')} skipped")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
