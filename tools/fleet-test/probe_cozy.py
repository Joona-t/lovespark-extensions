"""Browser probes for Cozy's read-aloud (Accessibility/cozy-toolkit), plan.md Phase 4 Tier 0.

Reproduces findings/cozy-toolkit.md P1-1 ("Robotic voice": no voice is ever chosen,
one utterance per selection, no highlight) and the sweep's popup findings:

  voice choice      with a stubbed voice list, the natural LOCAL voice for the page
                    language is chosen; a remote (network) voice and a voice for
                    another language are never used, and the reader's voice picker
                    does not list the remote ones. The stub gives an empty list first
                    and the voices 300 ms later through voiceschanged (late arrival).
  sentence queue    a long selection (8 sentences, about 1,050 characters) is spoken
                    as several queued utterances, and Stop ends it at once: no
                    utterance is started after the click.
  sentence highlight the sentence being spoken is highlighted (CSS Custom Highlight
                    API) and the highlight holds exactly that sentence's text.
  explicit local voice every utterance in the main reading run names a local voice
                    (never unset: an unset voice lets the browser choose, and it can
                    choose a network voice).
  remote voices only only Google's network voices installed (Linux desktop Chrome
                    without a speech engine): no utterance reaches speak(), and the
                    reading bar says why (no voice of its own; online voices not used).
  other-language local voice  a local French voice and a remote US English voice on
                    an English page: every utterance carries the French local voice,
                    the picker lists no remote voice, and the bar says it is a voice
                    for another language.
  reading bar layout the bar in 6 states (light and dark theme, forced colours, the
                    other-language note, the no-voice message, the picker focused) at
                    1280x800 and 375x700: sweep-style layout checks on the bar, and
                    the sentence being read never under it. --shots DIR saves PNGs.
  sentence fallback with Intl.Segmenter switched off, the fallback splitter gives the
                    expected sentences (abbreviation, quotes, line break, CJK stops).
  popup size        the popup page is no taller than 600 px and anything past its
                    height scrolls (nothing is cut off), and with every section open
                    no control is under 32x32 px (checkboxes are measured by their label).

What the stub proves, and what it cannot: headless Chromium has no real voices, so
a fake speechSynthesis (voices, speak, cancel, end and boundary events) is placed in
the extension's content-script world before Cozy's own scripts (the test copies the
build and adds one stub file at the head of the injected file list; nothing else
changes). It proves which voice Cozy asks for, how it queues and stops, and what it
highlights. It cannot prove how any voice sounds, which voices Windows, macOS or
ChromeOS list, or whether their localService flags are right: those stay
[unverified] until heard on those systems.

Each check prints DEFECT, OK or SKIP (probes.py convention); exit code 1 while any
DEFECT is present. Test another build with --use DIR, for example the committed one:

  git archive HEAD Accessibility/cozy-toolkit | tar -x -C <scratch>
  python locked.py probe_cozy.py --use <scratch>/Accessibility/cozy-toolkit

Runs headless Chromium (Playwright's bundled build) on the local fixture server; no
network is used.
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
import sys
import tempfile
import time
from pathlib import Path

from common import REPO, browser, extension_id, fixture_server, service_worker

DEFAULT = REPO / "Accessibility" / "cozy-toolkit"
RESULTS: list[tuple[str, str, str]] = []

NATURAL_LOCAL = "Ava (Premium)"
FULL_VOICES = [
    {"name": "Fred", "lang": "en-US", "localService": True, "default": True, "voiceURI": "Fred"},
    {"name": "Microsoft David - English (United States)", "lang": "en-US", "localService": True, "default": False, "voiceURI": "David"},
    {"name": "Ava (Premium)", "lang": "en-US", "localService": True, "default": False, "voiceURI": "com.apple.voice.premium.en-US.Ava"},
    {"name": "Google US English", "lang": "en-US", "localService": False, "default": False, "voiceURI": "Google US English"},
    {"name": "Microsoft Jenny Online (Natural) - English (United States)", "lang": "en-US", "localService": False, "default": False, "voiceURI": "Jenny Online"},
    {"name": "Thomas (Enhanced)", "lang": "fr-FR", "localService": True, "default": False, "voiceURI": "Thomas"},
    {"name": "Anna (Premium)", "lang": "de-DE", "localService": True, "default": False, "voiceURI": "Anna"},
]
# Linux desktop Chrome with no speech engine: only Google's network voices
REMOTE_ONLY = [v for v in FULL_VOICES if not v["localService"]]
# a local voice for another language, a remote one for the page language
OTHER_ONLY = [v for v in FULL_VOICES if v["name"] in ("Thomas (Enhanced)", "Google US English")]
LOCAL_NAMES = {v["name"] for v in FULL_VOICES if v["localService"] and "Online" not in v["name"]}
REMOTE = {"Google US English", "Microsoft Jenny Online (Natural) - English (United States)"}
OTHER_LANG = {"Thomas (Enhanced)", "Anna (Premium)"}


def report(name: str, verdict: str, detail: str):
    RESULTS.append((name, verdict, detail))
    print(f"{verdict:7s} {name}: {detail}", flush=True)


STUB_JS = r"""
(() => {
  if (window.__cozyProbeStub) return;
  window.__cozyProbeStub = true;
  const VOICES = /*VOICES*/;
  const log = { speak: [], cancels: [], speaking: false };
  const write = () => document.documentElement.setAttribute('data-probe-tts', JSON.stringify(log));
  let ready = false, scheduled = false, current = null, timer = null;
  const queue = [], listeners = [];
  class FakeUtterance { constructor(text) { this.text = text; this.voice = null; this.rate = 1; this.pitch = 1; this.lang = ''; } }
  function next() {
    current = queue.shift() || null;
    log.speaking = !!current; write();
    if (!current) return;
    const u = current;
    if (u.onstart) u.onstart({});
    setTimeout(() => { if (current === u && u.onboundary) u.onboundary({ name: 'word', charIndex: 0, charLength: 3 }); }, 50);
    timer = setTimeout(() => { if (current !== u) return; current = null; if (u.onend) u.onend({}); next(); }, /*DUR*/);
  }
  const synth = {
    get speaking() { return !!current; }, paused: false, pending: false, onvoiceschanged: null,
    getVoices() {
      if (!ready) {
        if (!scheduled) {
          scheduled = true;
          setTimeout(() => { ready = true; listeners.slice().forEach(f => f({ type: 'voiceschanged' })); if (synth.onvoiceschanged) synth.onvoiceschanged({}); }, 300);
        }
        return [];
      }
      return VOICES.slice();
    },
    addEventListener(t, f) { if (t === 'voiceschanged') listeners.push(f); },
    removeEventListener(t, f) { const i = listeners.indexOf(f); if (i >= 0) listeners.splice(i, 1); },
    speak(u) {
      log.speak.push({ text: u.text, voice: u.voice ? u.voice.name : null, rate: u.rate, lang: u.lang, t: Date.now() });
      queue.push(u); write();
      if (!current) next();
    },
    cancel() {
      log.cancels.push(Date.now());
      queue.splice(0); clearTimeout(timer);
      const c = current; current = null; log.speaking = false; write();
      if (c && c.onend) c.onend({}); // Chrome may report a cancelled utterance as ended
    },
    pause() { this.paused = true; }, resume() { this.paused = false; },
  };
  Object.defineProperty(window, 'speechSynthesis', { value: synth, configurable: true });
  if (/*OPENSHADOW*/) {
    // test only: open the reader's shadow root so the page can measure the bar
    const attach = Element.prototype.attachShadow;
    Element.prototype.attachShadow = function (init) { return attach.call(this, Object.assign({}, init, { mode: 'open' })); };
  }
  window.SpeechSynthesisUtterance = FakeUtterance;
  write();
})();
"""


def stage(ext: Path, tmp: Path, voices=None, dur_ms: int = 600, open_shadow: bool = False) -> Path:
    """Copy the build and put the stub at the head of the injected content-script list."""
    dst = tmp / "ext"
    shutil.copytree(ext, dst)
    stub = (STUB_JS.replace("/*VOICES*/", json.dumps(voices if voices is not None else FULL_VOICES))
            .replace("/*DUR*/", str(dur_ms)).replace("/*OPENSHADOW*/", "true" if open_shadow else "false"))
    (dst / "__probe_stub.js").write_text(stub, encoding="utf-8")
    sw = dst / "service-worker.js"
    src = sw.read_text(encoding="utf-8")
    anchor = "'lib/browser-polyfill.min.js',"
    if anchor not in src:
        raise RuntimeError("injected file list not found in service-worker.js")
    sw.write_text(src.replace(anchor, "'__probe_stub.js', " + anchor, 1), encoding="utf-8")
    return dst


def walk(node):
    yield node
    for k in ("children", "shadowRoots"):
        for c in node.get(k, []) or []:
            yield from walk(c)
    if "contentDocument" in node:
        yield from walk(node["contentDocument"])


def attrs(node) -> dict:
    a = node.get("attributes", []) or []
    return dict(zip(a[::2], a[1::2]))


def pierce_find(cdp, pred):
    """Nodes (including inside closed shadow roots) for which pred(node, attrs) is true."""
    doc = cdp.send("DOM.getDocument", {"depth": -1, "pierce": True})
    return [n for n in walk(doc["root"]) if n.get("nodeType") == 1 and pred(n, attrs(n))]


def box_center(cdp, node):
    try:
        q = cdp.send("DOM.getBoxModel", {"nodeId": node["nodeId"]})["model"]["border"]
    except Exception:  # noqa: BLE001 (display: none has no box)
        return None
    xs, ys = q[0::2], q[1::2]
    if max(xs) - min(xs) < 1 or max(ys) - min(ys) < 1:
        return None
    return (sum(xs) / 4, sum(ys) / 4)


def by_label(*labels):
    return lambda n, a: n.get("nodeName") == "BUTTON" and (a.get("aria-label") in labels or a.get("title") in labels)


def wait_for(fn, timeout_s: float, step_ms: int, page):
    """Re-check fn() until it returns something truthy or the time is up."""
    end = time.time() + timeout_s
    while True:
        v = fn()
        if v or time.time() > end:
            return v
        page.wait_for_timeout(step_ms)


def tts_log(page) -> dict:
    raw = page.evaluate("() => document.documentElement.getAttribute('data-probe-tts')")
    return json.loads(raw) if raw else {}


SELECT_JS = r"""
() => {
  const ps = document.querySelectorAll('article p');
  const r = document.createRange();
  r.setStart(ps[0].firstChild, 0);
  r.setEnd(ps[1].firstChild, ps[1].firstChild.length);
  const s = getSelection(); s.removeAllRanges(); s.addRange(r);
  return r.toString().length;
}
"""

HIGHLIGHT_JS = r"""
() => {
  if (typeof CSS === 'undefined' || !CSS.highlights) return {supported: false};
  const h = CSS.highlights.get('cozy-tts-sentence');
  const names = [...CSS.highlights.keys()];
  if (!h) return {supported: true, names, text: null};
  const ranges = [...h];
  return {supported: true, names, text: ranges.map(r => r.toString()).join(' | ')};
}
"""


def picker_options(cdp) -> list[str]:
    out = []
    for sel in pierce_find(cdp, lambda n, a: n.get("nodeName") == "SELECT" and a.get("aria-label") == "Voice"):
        for o in walk(sel):
            if o.get("nodeName") == "OPTION":
                out.append("".join(c.get("nodeValue", "") for c in o.get("children", []) or []))
    return out


def note_text(cdp) -> str:
    for n in pierce_find(cdp, lambda n, a: "cozy-tts-note" in (a.get("class") or "")):
        return "".join(c.get("nodeValue", "") for c in walk(n) if c.get("nodeType") == 3).strip()
    return ""


def explicit_local(log: dict) -> tuple[bool, list]:
    """Every utterance that reached speak() carries a named local voice."""
    used = [s["voice"] for s in log.get("speak", [])]
    bad = [v for v in used if v not in LOCAL_NAMES]
    return (not bad, bad)


def start_reading(ctx, base, low: bool = False, theme: str | None = None):
    """Turn the reader on, select two paragraphs, press Read aloud. Returns (page, cdp, chars) or an error."""
    if not extension_id(ctx, 10):
        return "the extension's service worker did not start"
    service_worker(ctx).evaluate("""() => chrome.storage.local.set({globalSettings: {_version: 2, enabled: true,
        tts: {enabled: true, speed: 1.0, voice: '', highlightMode: 'sentence'}}})""")
    if theme:
        service_worker(ctx).evaluate("(t) => chrome.storage.local.set({theme: t})", theme)
    page = ctx.new_page()
    page.goto(f"{base}/article.html", wait_until="load")
    if not wait_for(lambda: page.evaluate("() => !!document.querySelector('[data-cozy-agent=\"TTSAgent\"]')"), 10, 100, page):
        return "Cozy's reader did not appear on the page"
    chars = page.evaluate(SELECT_LOW_JS if low else SELECT_JS)
    cdp = ctx.new_cdp_session(page)
    fab = wait_for(lambda: next((c for c in (box_center(cdp, n) for n in pierce_find(cdp, by_label("Read aloud"))) if c), None), 3, 100, page)
    if not fab:
        return "the Read aloud button did not show for the selection"
    page.mouse.click(*fab)
    return page, cdp, chars


def check_remote_only(ext: Path, base: str):
    """Fable's review: with no local voice the browser must not be left to pick one
    (it can pick a network voice). Only remote voices installed: nothing is spoken."""
    name = "remote voices only"
    with tempfile.TemporaryDirectory(prefix="cozy-probe-") as tmp:
        with browser(stage(ext, Path(tmp), REMOTE_ONLY)) as (ctx, _):
            got = start_reading(ctx, base)
            if isinstance(got, str):
                report(name, "SKIP", got)
                return
            page, cdp, chars = got
            # voices arrive after 300 ms; allow well past that for any utterance to appear
            wait_for(lambda: len(tts_log(page).get("speak", [])) >= 1, 3, 100, page)
            log = tts_log(page)
            note = note_text(cdp)
    spoken = [s["voice"] for s in log.get("speak", [])]
    told = "online voices" in note.lower() and "no voice" in note.lower()
    if not spoken and told:
        report(name, "OK", f"0 utterances for {chars} chars; the bar says: '{note[:150]}...'")
    else:
        report(name, "DEFECT", f"{len(spoken)} utterances reached speak() with voices {sorted(set(map(str, spoken)))} "
               f"(unset lets the browser pick, possibly a network voice); bar note: '{note[:120]}'")


def check_other_language(ext: Path, base: str):
    """Fable's review: a local voice for another language plus a remote one for the page
    language: every utterance carries the local voice, and the bar says so."""
    name = "other-language local voice"
    with tempfile.TemporaryDirectory(prefix="cozy-probe-") as tmp:
        with browser(stage(ext, Path(tmp), OTHER_ONLY)) as (ctx, _):
            got = start_reading(ctx, base)
            if isinstance(got, str):
                report(name, "SKIP", got)
                return
            page, cdp, chars = got
            wait_for(lambda: len(tts_log(page).get("speak", [])) >= 2, 5, 100, page)
            log = tts_log(page)
            note = note_text(cdp)
            options = picker_options(cdp)
            stop = next((c for c in (box_center(cdp, n) for n in pierce_find(cdp, by_label("Stop reading", "Stop"))) if c), None)
            if stop:
                page.mouse.click(*stop)
    used = [s["voice"] for s in log.get("speak", [])]
    told = "Thomas (Enhanced)" in note and "another language" in note
    if used and all(v == "Thomas (Enhanced)" for v in used) and told and not any("Google" in o for o in options):
        report(name, "OK", f"{len(used)} utterances, all with 'Thomas (Enhanced)'; picker {options}; the bar says: '{note[:140]}...'")
    else:
        report(name, "DEFECT", f"voices asked for: {sorted(set(map(str, used)))}; picker {options}; bar note: '{note[:120]}'")


# A paragraph in the middle of the article, scrolled so it starts near the bottom of
# the window: the first sentence read sits where a bottom-fixed bar would cover it.
SELECT_LOW_JS = r"""
() => {
  const p = document.querySelectorAll('article p')[10];
  window.scrollTo(0, p.getBoundingClientRect().top + scrollY - (innerHeight - 60));
  const r = document.createRange();
  r.selectNodeContents(p);
  const s = getSelection(); s.removeAllRanges(); s.addRange(r);
  return r.toString().length;
}
"""

BAR_JS = r"""
() => {
  const host = document.querySelector('[data-cozy-agent="TTSAgent"]');
  const root = host && host.shadowRoot;
  const bar = root && root.querySelector('[role=toolbar]');
  if (!bar || getComputedStyle(bar).display === 'none') return {bar: false};
  const br = bar.getBoundingClientRect();
  const vis = el => { const r = el.getBoundingClientRect(), s = getComputedStyle(el);
    return r.width > 0 && r.height > 0 && s.display !== 'none' && s.visibility !== 'hidden'; };
  const els = [...bar.querySelectorAll('button, select, input, a[href]')].filter(vis);
  const name = el => (el.getAttribute('aria-label') || el.getAttribute('title') || el.innerText || '').trim();
  const overlaps = [];
  for (let i = 0; i < els.length; i++) for (let j = i + 1; j < els.length; j++) {
    const a = els[i].getBoundingClientRect(), b = els[j].getBoundingClientRect();
    const w = Math.min(a.right, b.right) - Math.max(a.left, b.left), h = Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top);
    if (w > 2 && h > 2) overlaps.push(`${name(els[i])} x ${name(els[j])}`);
  }
  const small = els.filter(el => { const r = el.getBoundingClientRect(); return r.width < 32 || r.height < 32; })
    .map(el => { const r = el.getBoundingClientRect(); return `${name(el) || el.tagName} ${Math.round(r.width)}x${Math.round(r.height)}`; });
  const unnamed = els.filter(el => !name(el)).map(el => el.outerHTML.slice(0, 60));
  const clipped = [...bar.querySelectorAll('*')].filter(vis).filter(el => {
    const r = el.getBoundingClientRect();
    const out = r.left < br.left - 1 || r.right > br.right + 1 || r.top < br.top - 1 || r.bottom > br.bottom + 1;
    const cut = el.scrollWidth > el.clientWidth + 1 && getComputedStyle(el).overflowX !== 'visible' && el.tagName !== 'SELECT';
    return out || cut;
  }).map(el => (name(el) || el.textContent || el.tagName).slice(0, 40));
  const wide = br.left < 0 || br.right > innerWidth + 0.5;
  // squeezed: the bar is narrower than both its one-row width and the window allow,
  // so its controls and note wrap for no reason (a left: 50% box gets half the window)
  const prevW = bar.style.width;
  bar.style.width = 'max-content';
  const natural = bar.getBoundingClientRect().width;
  bar.style.width = prevW;
  const room = Math.min(innerWidth - 16, natural);
  const squeezed = br.width < room - 2 ? `bar ${Math.round(br.width)} px wide, ${Math.round(room)} px available for its content` : null;
  const lines = el => el && el.textContent ? Math.round(el.getBoundingClientRect().height / parseFloat(getComputedStyle(el).lineHeight || 16)) : 0;
  let covered = null;
  if (typeof CSS !== 'undefined' && CSS.highlights) {
    const h = CSS.highlights.get('cozy-tts-sentence');
    if (h) for (const rg of h) for (const r of rg.getClientRects()) {
      const w = Math.min(r.right, br.right) - Math.max(r.left, br.left), hh = Math.min(r.bottom, br.bottom) - Math.max(r.top, br.top);
      if (w > 1 && hh > 1) covered = `line at y=${Math.round(r.top)}-${Math.round(r.bottom)} under the bar at y=${Math.round(br.top)}-${Math.round(br.bottom)}`;
      if (!covered && (r.bottom > innerHeight || r.top < 0)) covered = `line at y=${Math.round(r.top)} outside the window`;
    }
  }
  const note = root.querySelector('.cozy-tts-note');
  return {bar: true, box: [Math.round(br.left), Math.round(br.top), Math.round(br.width), Math.round(br.height)],
          controls: els.length, overlaps, small, unnamed, clipped, wide, covered, squeezed,
          note: note ? note.textContent : '', noteLines: lines(note)};
}
"""

SETTLED_JS = "() => { const y = scrollY; return new Promise(r => requestAnimationFrame(() => requestAnimationFrame(() => r(scrollY === y)))); }"

BAR_STATES = [
    # (file stem, voices, theme, forced colours, low selection, focus the picker, note expected)
    ("a-reading-retro", None, "retro", False, True, False, ""),
    ("b-reading-dark", None, "dark", False, True, False, ""),
    ("c-forced-colors", None, "retro", True, True, False, ""),
    ("d-other-language", "other", "retro", False, True, False, "another language"),
    ("e-no-voice", "remote", "retro", False, False, False, "no voice of its own"),
    ("f-picker-focused", None, "dark", False, False, True, ""),
]
BAR_VIEWPORTS = [(1280, 800), (375, 700)]


def check_bar(ext: Path, base: str, shots: Path | None):
    """Coordinator's review: the reading bar is new UI on the page. In each state and at
    1280x800 and 375x700: no overlapping controls, none under 32 px, all named, no text
    cut off or out of the bar, the bar inside the window, and the sentence being read
    not under the bar (nor outside the window). Cozy has no high-contrast setting of its
    own; state c emulates the system's forced-colours (Windows high contrast) mode.
    The stub opens the reader's shadow root (test only) so the page can measure it."""
    name = "reading bar layout"
    if shots:
        shots.mkdir(parents=True, exist_ok=True)
    problems, seen = [], 0
    for stem, vset, theme, forced, low, focus, expect in BAR_STATES:
        voices = {"other": OTHER_ONLY, "remote": REMOTE_ONLY}.get(vset)
        for w, h in BAR_VIEWPORTS:
            tag = f"{stem}@{w}"
            m = {}
            with tempfile.TemporaryDirectory(prefix="cozy-probe-") as tmp:
                with browser(stage(ext, Path(tmp), voices, dur_ms=4000, open_shadow=True), viewport=(w, h)) as (ctx, _):
                    got = start_reading(ctx, base, low=low, theme=theme)
                    if isinstance(got, str):
                        problems.append(f"{tag}: {got}")
                        continue
                    page, cdp, _chars = got
                    if forced:
                        page.emulate_media(forced_colors="active")
                    if voices is REMOTE_ONLY:
                        wait_for(lambda: "no voice" in (page.evaluate(BAR_JS).get("note") or "").lower(), 4, 100, page)
                    else:
                        wait_for(lambda: len(tts_log(page).get("speak", [])) >= 1, 5, 100, page)
                    if focus:
                        for n in pierce_find(cdp, lambda n, a: n.get("nodeName") == "SELECT" and a.get("aria-label") == "Voice"):
                            cdp.send("DOM.focus", {"nodeId": n["nodeId"]})
                    wait_for(lambda: page.evaluate(SETTLED_JS), 3, 100, page)  # a smooth scroll has stopped
                    m = page.evaluate(BAR_JS)
                    if shots:
                        page.screenshot(path=str(shots / f"{stem}-{w}x{h}.png"))
            if not m.get("bar"):
                problems.append(f"{tag}: reading bar not shown")
                continue
            seen += 1
            for k in ("overlaps", "small", "unnamed", "clipped"):
                if m[k]:
                    problems.append(f"{tag}: {k} {m[k][:4]}")
            if m["wide"]:
                problems.append(f"{tag}: bar {m['box']} wider than the {w} px window")
            if m["squeezed"]:
                problems.append(f"{tag}: squeezed: {m['squeezed']} (note {m['noteLines']} lines)")
            if m["covered"]:
                problems.append(f"{tag}: sentence {m['covered']}")
            if expect and expect not in m["note"].lower():
                problems.append(f"{tag}: note missing '{expect}' (got '{m['note'][:60]}')")
    if problems:
        report(name, "DEFECT", f"{len(problems)} problems in {seen} bar views: {problems[:10]}")
    else:
        report(name, "OK", f"{seen} bar views (6 states at 1280x800 and 375x700): no overlap, no target under 32 px, "
               f"all controls named, no text cut off, bar inside the window and not squeezed, sentence never under the bar")


def check_reader(ext: Path, base: str):
    with tempfile.TemporaryDirectory(prefix="cozy-probe-") as tmp:
        built = stage(ext, Path(tmp))
        with browser(built) as (ctx, _):
            if not extension_id(ctx, 10):
                for n in ("voice choice", "sentence queue", "sentence highlight"):
                    report(n, "SKIP", "the extension's service worker did not start")
                return
            sw = service_worker(ctx)
            sw.evaluate("""() => chrome.storage.local.set({globalSettings: {_version: 2, enabled: true,
                tts: {enabled: true, speed: 1.0, voice: '', highlightMode: 'sentence'}}})""")
            page = ctx.new_page()
            page.goto(f"{base}/article.html", wait_until="load")
            injected = wait_for(lambda: page.evaluate(
                "() => !!document.querySelector('[data-cozy-agent=\"TTSAgent\"]')"), 10, 100, page)
            if not injected:
                for n in ("voice choice", "sentence queue", "sentence highlight"):
                    report(n, "SKIP", "Cozy's reader did not appear on the page")
                return
            chars = page.evaluate(SELECT_JS)
            cdp = ctx.new_cdp_session(page)
            fab = wait_for(lambda: next((c for c in (box_center(cdp, n) for n in pierce_find(cdp, by_label("Read aloud"))) if c), None), 3, 100, page)
            if not fab:
                for n in ("voice choice", "sentence queue", "sentence highlight"):
                    report(n, "SKIP", "the Read aloud button did not show for the selection")
                return
            page.mouse.click(*fab)
            # first utterance (voices arrive 300 ms late), then the second sentence
            wait_for(lambda: len(tts_log(page).get("speak", [])) >= 1, 5, 100, page)
            started2 = wait_for(lambda: len(tts_log(page).get("speak", [])) >= 2, 3, 100, page)
            log = tts_log(page)
            hl = page.evaluate(HIGHLIGHT_JS)
            options = picker_options(cdp)

            # (a) voice choice
            used = [s["voice"] for s in log.get("speak", [])]
            bad = [v for v in used if v in REMOTE or v in OTHER_LANG]
            listed_remote = [o for o in options if any(r in o for r in REMOTE)]
            if used and all(v == NATURAL_LOCAL for v in used) and not listed_remote:
                report("voice choice", "OK", f"{len(used)} utterances, all with '{NATURAL_LOCAL}'; picker lists {len(options)} voices, no remote: {options}")
            else:
                report("voice choice", "DEFECT", f"voices asked for: {sorted(set(map(str, used)))} (remote or other language: {bad}); "
                       f"remote voices in the picker: {listed_remote}; expected '{NATURAL_LOCAL}'")

            ok_local, bad_local = explicit_local(log)
            if ok_local and log.get("speak"):
                report("explicit local voice", "OK", f"all {len(log['speak'])} utterances so far name a local voice (re-checked after Stop)")
            else:
                report("explicit local voice", "DEFECT", f"utterances without a named local voice: {bad_local}")

            # (c) highlight of the sentence being spoken
            cur = log["speak"][-1]["text"] if log.get("speak") else ""
            norm = lambda t: re.sub(r"\s+", " ", t or "").strip()
            if not hl.get("supported"):
                report("sentence highlight", "SKIP", "this Chromium has no CSS Custom Highlight API")
            elif hl.get("text") is not None and norm(hl["text"]) == norm(cur) and cur:
                report("sentence highlight", "OK", f"highlight holds the spoken sentence ({len(cur)} chars): '{norm(cur)[:60]}...'")
            else:
                report("sentence highlight", "DEFECT", f"highlights {hl.get('names')}; highlighted '{norm(hl.get('text'))[:60]}' vs spoken '{norm(cur)[:60]}'")

            # (b) queue and stop
            n_before = len(log.get("speak", []))
            stop = next((c for c in (box_center(cdp, n) for n in pierce_find(cdp, by_label("Stop reading", "Stop"))) if c), None)
            if not stop:
                report("sentence queue", "DEFECT" if not started2 else "SKIP",
                       f"{n_before} utterance(s) for {chars} characters; no visible Stop button")
                return
            t_click = page.evaluate("() => Date.now()")
            page.mouse.click(*stop)
            page.wait_for_timeout(1500)  # longer than two stub utterances (600 ms each)
            after = tts_log(page)
            late = [s for s in after.get("speak", []) if s["t"] >= t_click]
            cancels = [c for c in after.get("cancels", []) if c >= t_click]
            ok_local, bad_local = explicit_local(after)
            if not ok_local:
                report("explicit local voice", "DEFECT", f"after Stop, utterances without a named local voice: {bad_local}")
            if started2 and not late and cancels and not after.get("speaking"):
                report("sentence queue", "OK", f"{n_before} queued utterances by the time Stop was pressed ({chars} chars); "
                       f"cancel {cancels[0] - t_click} ms after the click, nothing spoken after it")
            else:
                report("sentence queue", "DEFECT", f"{n_before} utterance(s) for {chars} characters before Stop; "
                       f"utterances started after Stop: {len(late)}; cancel calls after Stop: {len(cancels)}; still speaking: {after.get('speaking')}")


FALLBACK_JS = r"""
() => {
  if (!window.LSSpeech) return null;
  const t = 'Hello there, Mr. Smith! How are you?\nA heading\nShe said "yes." Then left… 終わり。次';
  return {
    fallback: LSSpeech.splitSentences(t, 'en', {segmenter: false}).map(s => s.text),
    segmenter: LSSpeech.splitSentences(t, 'en').map(s => s.text),
    offsets: LSSpeech.splitSentences(t, 'en', {segmenter: false}).every(s => t.slice(s.start, s.end) === s.text),
  };
}
"""
EXPECT_FALLBACK = ["Hello there, Mr. Smith!", "How are you?", "A heading", 'She said "yes."', "Then left…",
                   "終わり。", "次"]


def check_fallback(ext: Path):
    with browser(ext) as (ctx, _):
        eid = extension_id(ctx, 10)
        if not eid:
            report("sentence fallback", "SKIP", "the extension's service worker did not start")
            return
        page = ctx.new_page()
        page.goto(f"chrome-extension://{eid}/popup/popup.html", wait_until="load")
        if not (ext / "content" / "speech-core.js").exists():
            report("sentence fallback", "DEFECT", "no speech module (content/speech-core.js): the whole selection is one utterance")
            return
        page.add_script_tag(url=f"chrome-extension://{eid}/content/speech-core.js")
        got = page.evaluate(FALLBACK_JS)
    if got and got["fallback"] == EXPECT_FALLBACK and got["offsets"]:
        report("sentence fallback", "OK", f"fallback gives {len(got['fallback'])} expected sentences with exact offsets; Intl.Segmenter gives {len(got['segmenter'])}")
    else:
        report("sentence fallback", "DEFECT", f"fallback gave {got and got['fallback']}; expected {EXPECT_FALLBACK}")


POPUP_JS = r"""
() => {
  const de = document.documentElement, b = document.body;
  const sb = getComputedStyle(b);
  const size = {html: de.scrollHeight, bodyBox: Math.round(b.getBoundingClientRect().height),
                bodyContent: b.scrollHeight, bodyOverflowY: sb.overflowY};
  // open every tab panel and every section, and the theme menu
  document.querySelectorAll('.tab-panel').forEach(p => p.classList.add('active'));
  document.querySelectorAll('.sub-controls').forEach(p => p.classList.add('open'));
  const menu = document.getElementById('themeMenu'); if (menu) menu.classList.add('open');
  const sel = 'button, a[href], input:not([type=hidden]), select, textarea, [role=button], [role=tab]';
  const small = [];
  for (const el of document.querySelectorAll(sel)) {
    const s = getComputedStyle(el);
    if (s.display === 'none' || s.visibility === 'hidden') continue;
    let r = el.getBoundingClientRect();
    if (el.tagName === 'INPUT' && ['checkbox', 'radio'].includes(el.type)) {
      const l = el.closest('label'); if (!l) continue; r = l.getBoundingClientRect();
    } else if (r.width === 0 && r.height === 0) continue;
    if (r.width < 32 || r.height < 32) {
      const name = (el.getAttribute('aria-label') || el.innerText || el.id || el.className || el.tagName).toString().trim().slice(0, 30);
      small.push(`${name} ${Math.round(r.width)}x${Math.round(r.height)}`);
    }
  }
  return {size, small};
}
"""


def check_popup(ext: Path):
    with browser(ext, viewport=(360, 600)) as (ctx, _):
        eid = extension_id(ctx, 10)
        if not eid:
            report("popup size", "SKIP", "the extension's service worker did not start")
            return
        page = ctx.new_page()
        page.goto(f"chrome-extension://{eid}/popup/popup.html", wait_until="load")
        got = page.evaluate(POPUP_JS)
    s = got["size"]
    clipped = s["bodyContent"] > s["bodyBox"] + 1 and s["bodyOverflowY"] not in ("auto", "scroll")
    too_tall = s["html"] > 600
    detail = (f"page {s['html']} px tall, body box {s['bodyBox']} px holding {s['bodyContent']} px (overflow-y {s['bodyOverflowY']}); "
              f"{len(got['small'])} controls under 32 px: {got['small'][:14]}")
    report("popup size", "DEFECT" if (too_tall or clipped or got["small"]) else "OK", detail)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("checks", nargs="*", help="reader, remote-only, other-language, bar, fallback, popup (default: all)")
    ap.add_argument("--use", default=str(DEFAULT), help="another build of Cozy to test")
    ap.add_argument("--shots", default=None, help="save reading-bar screenshots here (bar check only)")
    a = ap.parse_args()
    ext = Path(a.use).resolve()
    todo = a.checks or ["reader", "remote-only", "other-language", "bar", "fallback", "popup"]
    print(f"testing {ext.name} {json.loads((ext / 'manifest.json').read_text())['version']}", flush=True)
    with fixture_server() as base:
        if "reader" in todo:
            check_reader(ext, base)
        if "remote-only" in todo:
            check_remote_only(ext, base)
        if "other-language" in todo:
            check_other_language(ext, base)
        if "bar" in todo:
            check_bar(ext, base, Path(a.shots).resolve() if a.shots else None)
    if "fallback" in todo:
        check_fallback(ext)
    if "popup" in todo:
        check_popup(ext)
    return 1 if any(v == "DEFECT" for _, v, _ in RESULTS) else 0


if __name__ == "__main__":
    sys.exit(main())
