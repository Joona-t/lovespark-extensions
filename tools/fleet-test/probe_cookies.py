"""Browser probes for Cookie Banner Blocker - LoveSpark (privacy/i-dont-want-cookies).

Each probe reproduces one claim from docs/store-audit-2026-12/findings/i-dont-want-cookies.md
(or a defect found while fixing it) on the extension loaded unpacked in headless Chromium,
and prints
    DEFECT  the defect is there (exit code 1 overall)
    OK      it is not
    SKIP    it could not be decided, with the reason
Same convention as probes.py. Test pages are served from a made-up host
(http://cookie-probe.test/) through Playwright routing, so no network is used.

  domain-stats     P0-2: no per-site browsing tally is stored when a banner is hidden
  stats-race       P1-5: 20 "banner hidden" reports sent at once add up to 20
  page-cost        P1-1: a page load does not wake the service worker and does not get
                   the 10 KB browser polyfill injected into its content-script world
  observer-work    P1-2: selector tests per element added to the page (was ~2 per selector,
                   about 200 per element)
  decline-scope    P1-3: auto-decline clicks the reject button inside the consent banner,
                   never an unrelated "No thanks" elsewhere on the page
  overbroad        P1-7: non-consent elements (Reddit app promo bar, X login bar, a
                   [data-gdpr] content block, a hashed Emotion class) are not hidden
  theme-keys       the popup's Change Theme menu works by keyboard (Enter opens and focuses
                   the current theme, ArrowDown moves, Enter selects, Escape closes)
  popup-contrast   popup header title and the Allow button (both states) reach 4.5:1 in
                   all four themes (A11Y-KI001: --ls-pink-accent under white text)
  settings-a11y    settings page has the Sparky mascot with alt text and every control,
                   switches included, has an accessible name
  settings-theme   the settings page's dark switch actually changes the popup theme (it
                   wrote a key the popup ignores once any theme was chosen)
  settings-version the settings footer shows the real version (it said v1.0.0)

Usage:
    python probe_cookies.py [name ...] [--use DIR]
    --use DIR   the build to test (default: privacy/i-dont-want-cookies in this repo),
                e.g. the unzipped live 1.0.39 package for the "before" run
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

from common import REPO, browser, extension_id, manifest, service_worker

FOLDER = "privacy/i-dont-want-cookies"
HOST = "http://cookie-probe.test"
RESULTS: list[tuple[str, str, str]] = []
EXT: Path = REPO / FOLDER


def report(name: str, verdict: str, detail: str):
    RESULTS.append((name, verdict, detail))
    print(f"{verdict:7s} {name}: {detail}", flush=True)


PAGES = {
    "banner.html": """<!doctype html><html lang=en><meta charset=utf-8><title>shop</title>
<p>A shop page.</p>
<div id="onetrust-banner-sdk" style="position:fixed;bottom:0;left:0;right:0;background:#eee;padding:16px">
We use cookies. <button>Accept</button> <button>Reject</button></div></html>""",
    "plain.html": """<!doctype html><html lang=en><meta charset=utf-8><title>plain</title>
<p>Nothing here.</p><div id="host"></div></html>""",
    # A newsletter box with "No thanks" sits before the banner in document order; the
    # banner (Complianz-style #cookie-notice) arrives late, like a real CMP.
    "decline.html": """<!doctype html><html lang=en><meta charset=utf-8><title>news</title>
<div class="newsletter"><p>Get our newsletter?</p>
<button id="newsletter-no" onclick="window.clicked.push('newsletter')">No thanks</button></div>
<p>Article text.</p>
<script>
window.clicked = [];
setTimeout(() => {
  const b = document.createElement('div');
  b.id = 'cookie-notice';
  b.innerHTML = '<p>We use cookies.</p><button id="accept" onclick="window.clicked.push(\\'accept\\')">Accept all</button>' +
                '<button id="reject" onclick="window.clicked.push(\\'reject\\')">Reject all</button>';
  document.body.appendChild(b);
}, 800);
</script></html>""",
    "overbroad.html": """<!doctype html><html lang=en><meta charset=utf-8><title>content</title>
<div class="XPromoBottomBar" id="reddit-promo">Open in the app</div>
<div data-testid="BottomBar" role="dialog" id="x-login">Log in to see more</div>
<div data-gdpr="embed" id="gdpr-embed">An embedded video placeholder</div>
<div class="css-1w7d72r" id="hashed">A product card</div>
<div data-nosnippet aria-modal="true" id="nosnippet-modal">A sign-in dialog</div>
<div id="onetrust-banner-sdk">Real consent banner</div>
</html>""",
}


def route_pages(ctx):
    def handle(route):
        path = route.request.url.split(HOST, 1)[1].lstrip("/").split("?")[0] or "plain.html"
        body = PAGES.get(path)
        if body is None:
            route.fulfill(status=404, body="")
        else:
            route.fulfill(status=200, content_type="text/html; charset=utf-8", body=body)
    ctx.route(f"{HOST}/**", handle)


def start(ctx):
    ext_id = extension_id(ctx, 10)
    sw = service_worker(ctx)
    if not ext_id or sw is None:
        raise RuntimeError("extension did not start")
    # onInstalled writes the defaults; wait until they are there
    for _ in range(40):
        if sw.evaluate("async () => (await chrome.storage.local.get('isEnabled')).isEnabled") is not None:
            break
        ctx.pages[0].wait_for_timeout(100) if ctx.pages else None
    route_pages(ctx)
    return ext_id, sw


def isolated_eval(page, ext_id: str, expression: str):
    """Evaluate in the extension's content-script world of the page's main frame."""
    cdp = page.context.new_cdp_session(page)
    contexts = []
    cdp.on("Runtime.executionContextCreated", lambda e: contexts.append(e["context"]))
    cdp.send("Runtime.enable")
    page.wait_for_timeout(200)
    ids = [c["id"] for c in contexts if ext_id in c.get("origin", "") or ext_id in str(c.get("auxData", {}))
           or (c.get("auxData", {}).get("type") == "isolated" and c.get("name"))]
    if not ids:
        cdp.detach()
        raise RuntimeError("content-script world not found")
    r = cdp.send("Runtime.evaluate", {"expression": expression, "contextId": ids[0],
                                      "returnByValue": True, "awaitPromise": True})
    cdp.detach()
    if "exceptionDetails" in r:
        raise RuntimeError(str(r["exceptionDetails"])[:200])
    return r["result"].get("value")


# ── probes ───────────────────────────────────────────────────────────────────

def probe_domain_stats():
    name = "no per-site tally stored when a banner is hidden"
    with browser(EXT) as (ctx, _):
        ext_id, sw = start(ctx)
        page = ctx.new_page()
        page.goto(f"{HOST}/banner.html", wait_until="load")
        page.wait_for_timeout(2500)  # content.js reports hidden banners after a 1 s batch
        page.close()
        data = sw.evaluate("async () => chrome.storage.local.get(null)")
    found = [k for k, v in data.items() if "cookie-probe.test" in repr(v) or "cookie-probe.test" in k]
    hidden = data.get("bannersHiddenTotal", 0)
    if not hidden:
        report(name, "SKIP", f"no banner was counted (bannersHiddenTotal={hidden})")
    elif found:
        report(name, "DEFECT", f"hostname stored under {found}: {data.get(found[0])}")
    else:
        report(name, "OK", f"bannersHiddenTotal={hidden}, keys {sorted(data)}")


def probe_stats_race():
    name = "20 simultaneous hidden reports add up to 20"
    with browser(EXT) as (ctx, _):
        ext_id, sw = start(ctx)
        page = ctx.new_page()
        page.goto(f"chrome-extension://{ext_id}/popup.html", wait_until="load")
        before = page.evaluate("async () => (await chrome.storage.local.get('bannersHiddenTotal')).bannersHiddenTotal || 0")
        page.evaluate("""async () => {
            await Promise.all(Array.from({length: 20}, () =>
              chrome.runtime.sendMessage({type: 'HIDDEN', count: 1, domain: 'race.test'})));
        }""")
        after = page.evaluate("async () => (await chrome.storage.local.get('bannersHiddenTotal')).bannersHiddenTotal || 0")
        page.close()
    if after - before == 20:
        report(name, "OK", f"total {before} -> {after}")
    else:
        report(name, "DEFECT", f"total {before} -> {after} (lost {20 - (after - before)} of 20)")


def probe_page_cost():
    name = "page load does not wake the service worker or inject the polyfill"
    with browser(EXT) as (ctx, _):
        ext_id, sw = start(ctx)
        sw.evaluate("""() => { globalThis.__probeMsgs = [];
            chrome.runtime.onMessage.addListener((m) => { globalThis.__probeMsgs.push(m && m.type); }); }""")
        page = ctx.new_page()
        # Every script the renderer parses for this page, content scripts included.
        # (Newer Chromium has a native `browser` namespace, so the polyfill cannot be
        # detected by its global; the parsed script list shows what was injected.)
        cdp = ctx.new_cdp_session(page)
        scripts = []
        cdp.on("Debugger.scriptParsed", lambda e: scripts.append(e.get("url", "")))
        cdp.send("Debugger.enable")
        page.goto(f"{HOST}/plain.html", wait_until="load")
        page.wait_for_timeout(1500)
        cdp.detach()
        page.close()
        msgs = sw.evaluate("() => globalThis.__probeMsgs")
    injected = sorted({u.split("/", 3)[-1] for u in scripts if u.startswith(f"chrome-extension://{ext_id}/")})
    problems = []
    if msgs:
        problems.append(f"messages to the service worker on a page with no banner: {msgs}")
    if any("polyfill" in u for u in injected):
        problems.append("browser polyfill injected into the page")
    if not injected:
        report(name, "SKIP", "no content script seen in the page")
        return
    report(name, "DEFECT" if problems else "OK",
           ("; ".join(problems) if problems else "0 messages") + f"; injected: {injected}")


def probe_observer_work():
    name = "selector tests per element added to a page"
    n = 300
    with browser(EXT) as (ctx, _):
        ext_id, sw = start(ctx)
        page = ctx.new_page()
        page.goto(f"{HOST}/plain.html", wait_until="load")
        page.wait_for_timeout(1000)
        isolated_eval(page, ext_id, """(() => { globalThis.__calls = 0;
            for (const proto of [Element.prototype, Document.prototype]) {
              for (const fn of ['matches', 'querySelectorAll', 'querySelector', 'closest']) {
                const orig = proto[fn]; if (!orig) continue;
                proto[fn] = function (...a) { globalThis.__calls++; return orig.apply(this, a); };
              }
            } return true; })()""")
        page.evaluate(f"""() => {{ const host = document.getElementById('host');
            const frag = document.createDocumentFragment();
            for (let i = 0; i < {n}; i++) {{ const d = document.createElement('div'); d.className = 'card';
              d.innerHTML = '<span>item</span>'; frag.appendChild(d); }}
            host.appendChild(frag); }}""")
        page.wait_for_timeout(1000)
        calls = isolated_eval(page, ext_id, "globalThis.__calls")
        page.close()
    per = calls / n
    verdict = "OK" if per <= 4 else "DEFECT"
    report(name, verdict, f"{calls} selector calls for {n} added elements ({per:.1f} per element)")


def probe_decline_scope():
    name = "auto-decline clicks only inside the consent banner"
    with browser(EXT) as (ctx, _):
        ext_id, sw = start(ctx)
        sw.evaluate("async () => chrome.storage.local.set({autoDecline: true})")
        page = ctx.new_page()
        page.goto(f"{HOST}/decline.html", wait_until="load")
        page.wait_for_timeout(3000)
        clicked = page.evaluate("() => window.clicked")
        page.close()
    if "newsletter" in clicked:
        report(name, "DEFECT", f"clicked {clicked}: the unrelated newsletter 'No thanks' was pressed")
    elif clicked == ["reject"]:
        report(name, "OK", f"clicked {clicked}")
    else:
        report(name, "DEFECT", f"clicked {clicked} (expected the banner's Reject all)")


def probe_overbroad():
    name = "non-consent elements stay visible"
    ids = ["reddit-promo", "x-login", "gdpr-embed", "hashed", "nosnippet-modal"]
    with browser(EXT) as (ctx, _):
        ext_id, sw = start(ctx)
        page = ctx.new_page()
        page.goto(f"{HOST}/overbroad.html", wait_until="load")
        page.wait_for_timeout(1500)
        shown = page.evaluate(f"() => Object.fromEntries({ids + ['onetrust-banner-sdk']}.map(id => [id, getComputedStyle(document.getElementById(id)).display]))")
        page.close()
    hidden = [i for i in ids if shown[i] == "none"]
    if shown["onetrust-banner-sdk"] != "none":
        report(name, "SKIP", "the real consent banner was not hidden either; extension inactive?")
    elif hidden:
        report(name, "DEFECT", f"hidden: {hidden}")
    else:
        report(name, "OK", f"{len(ids)} non-consent elements visible, consent banner hidden")


STATE_JS = r"""
() => {
  const t = document.getElementById('themeToggle'), m = document.getElementById('themeMenu');
  const a = document.activeElement;
  return {
    expanded: t.getAttribute('aria-expanded'), haspopup: t.getAttribute('aria-haspopup'),
    open: getComputedStyle(m).display !== 'none',
    focus: a === t ? 'trigger' : (a && a.classList.contains('theme-option') ? 'option:' + a.dataset.theme : (a ? a.tagName : 'none')),
    theme: [...document.body.classList].find(c => c.startsWith('theme-')) || '',
    menuTop: m.getBoundingClientRect().top, triggerBottom: t.getBoundingClientRect().bottom,
  };
}
"""


def probe_theme_keys():
    name = "popup theme menu works by keyboard"
    with browser(EXT, viewport=(320, 600)) as (ctx, _):
        ext_id, sw = start(ctx)
        page = ctx.new_page()
        page.goto(f"chrome-extension://{ext_id}/popup.html", wait_until="load")
        page.wait_for_function("() => [...document.body.classList].some(c => c.startsWith('theme-'))")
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
        stored = sw.evaluate("async () => (await chrome.storage.local.get('theme')).theme")
        page.close()
    trail = (f"Enter: open={a['open']} focus={a['focus']} expanded={a['expanded']}; ArrowDown: focus={b['focus']}; "
             f"Enter: theme={c['theme']} open={c['open']} focus={c['focus']}; ArrowDown: open={d['open']} focus={d['focus']}; "
             f"Escape: open={e['open']} focus={e['focus']}; stored={stored}")
    ok = (a["open"] and a["focus"].startswith("option:") and a["expanded"] == "true" and a["haspopup"] in ("menu", "true")
          and a["menuTop"] >= a["triggerBottom"] - 1
          and b["focus"].startswith("option:") and b["focus"] != a["focus"]
          and c["theme"] == "theme-" + b["focus"].split(":", 1)[1] and not c["open"] and c["focus"] == "trigger"
          and stored == b["focus"].split(":", 1)[1]
          and d["open"] and d["focus"].startswith("option:")
          and not e["open"] and e["focus"] == "trigger" and e["expanded"] == "false")
    report(name, "OK" if ok else "DEFECT", trail)


CONTRAST_JS = r"""
() => {
  const parse = (c) => { const m = c.match(/rgba?\(([^)]+)\)/); if (!m) return null;
    const p = m[1].split(',').map(s => parseFloat(s)); return p.slice(0, 3); };
  const lum = ([r, g, b]) => { const f = v => { v /= 255; return v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4; };
    return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b); };
  const ratio = (a, b) => { const x = lum(a), y = lum(b); return (Math.max(x, y) + 0.05) / (Math.min(x, y) + 0.05); };
  const out = [];
  const header = document.querySelector('header');
  const title = document.querySelector('.logo-text');
  const stops = (getComputedStyle(header).backgroundImage.match(/rgba?\([^)]+\)/g) || [getComputedStyle(header).backgroundColor]).map(parse);
  const fg = parse(getComputedStyle(title).color);
  stops.forEach((s, i) => out.push({what: 'header title on stop ' + i, ratio: ratio(fg, s)}));
  const wl = document.getElementById('whitelist-btn');
  wl.style.transition = 'none';
  wl.classList.remove('active');
  const wi = getComputedStyle(wl);
  // the inactive button is transparent: its text sits on the site card
  const card = getComputedStyle(wl.closest('section'));
  out.push({what: 'inactive Allow button text', ratio: ratio(parse(wi.color), parse(card.backgroundColor))});
  wl.classList.add('active');
  const ws = getComputedStyle(wl);
  out.push({what: 'active Allowed button', ratio: ratio(parse(ws.color), parse(ws.backgroundColor))});
  wl.classList.remove('active');
  return out;
}
"""


def probe_popup_contrast():
    name = "popup header and Allow button reach 4.5:1 in every theme"
    fails, worst = [], {}
    with browser(EXT, viewport=(320, 600)) as (ctx, _):
        ext_id, sw = start(ctx)
        for theme in ["retro", "dark", "beige", "slate"]:
            sw.evaluate(f"async () => chrome.storage.local.set({{theme: '{theme}'}})")
            page = ctx.new_page()
            page.emulate_media(reduced_motion="reduce")
            page.goto(f"chrome-extension://{ext_id}/popup.html", wait_until="load")
            page.wait_for_function(f"() => document.body.classList.contains('theme-{theme}')")
            page.wait_for_timeout(400)  # let the 0.3 s background transition settle
            for r in page.evaluate(CONTRAST_JS):
                worst[theme] = min(worst.get(theme, 99), r["ratio"])
                if r["ratio"] < 4.5:
                    fails.append(f"{theme}: {r['what']} {r['ratio']:.2f}:1")
            page.close()
    lowest = ", ".join(f"{t} {v:.2f}" for t, v in worst.items())
    report(name, "DEFECT" if fails else "OK", "; ".join(fails) if fails else f"lowest per theme: {lowest}")


def probe_settings_a11y():
    name = "settings page: mascot with alt text, every control named"
    with browser(EXT) as (ctx, _):
        ext_id, sw = start(ctx)
        page = ctx.new_page()
        page.goto(f"chrome-extension://{ext_id}/settings.html", wait_until="load")
        page.wait_for_timeout(500)
        mascot = page.evaluate("() => [...document.images].filter(i => /mascot/.test(i.src)).map(i => ({alt: i.alt, ok: i.complete && i.naturalWidth > 0}))")
        cdp = ctx.new_cdp_session(page)
        tree = cdp.send("Accessibility.getFullAXTree")["nodes"]
        cdp.detach()
        page.close()
    roles = {"button", "checkbox", "switch", "textbox", "link", "combobox", "menuitem", "menuitemradio"}
    unnamed = []
    for n in tree:
        role = n.get("role", {}).get("value")
        if role in roles and not n.get("ignored"):
            nm = (n.get("name") or {}).get("value", "").strip()
            if not nm:
                unnamed.append(role)
    problems = []
    if not mascot or not any(m["ok"] and "sparky" in m["alt"].lower() for m in mascot):
        problems.append(f"mascot: {mascot or 'none'}")
    if unnamed:
        problems.append(f"{len(unnamed)} unnamed control(s): {unnamed}")
    report(name, "DEFECT" if problems else "OK", "; ".join(problems) if problems else f"mascot alt {mascot[0]['alt']!r}, 0 unnamed controls")


def probe_settings_theme():
    name = "settings dark switch changes the popup theme"
    with browser(EXT) as (ctx, _):
        ext_id, sw = start(ctx)
        sw.evaluate("async () => chrome.storage.local.set({theme: 'beige'})")
        page = ctx.new_page()
        page.goto(f"chrome-extension://{ext_id}/settings.html", wait_until="load")
        page.wait_for_timeout(500)
        was = page.evaluate("() => document.getElementById('toggle-dark').checked")
        page.click("label:has(#toggle-dark)")
        page.wait_for_timeout(500)
        page.goto(f"chrome-extension://{ext_id}/popup.html", wait_until="load")
        page.wait_for_function("() => [...document.body.classList].some(c => c.startsWith('theme-'))")
        theme = page.evaluate("() => [...document.body.classList].find(c => c.startsWith('theme-'))")
        page.close()
    if not was and theme == "theme-dark":
        report(name, "OK", f"switch off with Beige, after switching on the popup shows {theme}")
    else:
        report(name, "DEFECT", f"switch was {'on' if was else 'off'} with Beige stored; after the click the popup shows {theme}")


def probe_settings_version():
    name = "settings footer shows the real version"
    ver = manifest(EXT)["version"]
    with browser(EXT) as (ctx, _):
        ext_id, sw = start(ctx)
        page = ctx.new_page()
        page.goto(f"chrome-extension://{ext_id}/settings.html", wait_until="load")
        page.wait_for_timeout(300)
        footer = page.evaluate("() => document.querySelector('footer').innerText")
        page.close()
    shown = re.findall(r"v\d+\.\d+\.\d+", footer)
    if shown and shown[0] == "v" + ver:
        report(name, "OK", footer.strip())
    else:
        report(name, "DEFECT", f"footer {footer.strip()!r}, manifest {ver}")


PROBES = {
    "domain-stats": probe_domain_stats,
    "stats-race": probe_stats_race,
    "page-cost": probe_page_cost,
    "observer-work": probe_observer_work,
    "decline-scope": probe_decline_scope,
    "overbroad": probe_overbroad,
    "theme-keys": probe_theme_keys,
    "popup-contrast": probe_popup_contrast,
    "settings-a11y": probe_settings_a11y,
    "settings-theme": probe_settings_theme,
    "settings-version": probe_settings_version,
}


def main():
    global EXT
    ap = argparse.ArgumentParser()
    ap.add_argument("names", nargs="*")
    ap.add_argument("--use", type=Path, help="another build of the extension (unpacked folder)")
    a = ap.parse_args()
    if a.use:
        EXT = a.use.resolve()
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
