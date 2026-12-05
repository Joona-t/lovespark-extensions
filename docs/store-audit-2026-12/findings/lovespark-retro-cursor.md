# Audit: lovespark-retro-cursor ("Aesthetic Pink Retro Cursor Pack by LoveSpark")

1. Cursor is pure CSS `cursor: url()` (PNG frame loops, one pack at a time) injected by a JS content script into every frame of every page, plus one 150 ms timer that swaps a `data-lsc-f` attribute on the hovered element only while the mouse moves; there is no DOM follower, canvas or trail.
2. The CPU story is mostly solved in main (1.1.43/1.1.44, per the repo's own measurements); the store still serves 1.1.41 with SMIL-animated SVG cursors, which is the likely cause of the old-PC reports. Remaining static costs are per-frame JS contexts, a universal `body *` rule and ~19 KB injected per frame; memory from images is negligible.
3. Real defects found: the `!important` universal rule flattens every site cursor (hand over nested link children, `cursor: none` in video players, resize/grab/not-allowed), 55 locale files are the same English text, and ~0.5 MB of fonts plus six lib files ship unused.

Evidence rules: `file:line` + quoted code = proven by reading. Anything about speed, memory or on-screen behaviour is `NEEDS-RUN`. Measurements quoted from `themes/lovespark-retro-cursor/BUGS_AND_ITERATIONS.md` are the earlier author's (headless Chrome for Testing on a MacBook, not a low-end Windows PC) and are marked as such.

## Facts

| Item | Value |
|---|---|
| Version (main) / store | 1.1.44 / 1.1.41 (`themes/lovespark-retro-cursor/manifest.json:4`) |
| Package size (my zip: excludes `screenshots/`, `*.md`, `*.py`, `packs/`, `gen_frames.mjs`, per `.zipignore`) | 2,596,484 B zip, 2,650,336 B raw, 900 files |
| permissions | `storage`, `scripting` (manifest.json:11-14) |
| host_permissions | `<all_urls>` (manifest.json:15-17) |
| content script | `cursor_frames.js` + `content_script.js`, matches `<all_urls>`, `run_at: document_start`, `all_frames: true`, `match_about_blank: true` (manifest.json:29-41) |
| JS injected per frame | 8,654 B (cursor_frames.js 1,301 + content_script.js 7,353); also injected when the feature is OFF (manifest-level; the listener is registered at content_script.js:133 and returns early) |
| CSS generated per frame (computed by running `buildCursorCSS` in node, extension-id-length URLs) | 10,214 B (phone-charm-pointer) to 18,560 B (phone-charm-emoji); default pack `cyworld-dotti-pointer` = 10,330 B. So ~19.0 KB (JS + CSS) per document for the default pack; honey-bunny-emoji generates 30 rules |
| web_accessible_resources | `cursors/*/*.svg`, `cursors/*/frames/*.png`, matches `<all_urls>` (manifest.json:43-52) |
| CSP | `script-src 'self'; object-src 'self'; font-src 'self'` (manifest.json:54-56) |
| Hosts contacted | none in code (`grep` for `fetch(`, `XMLHttpRequest`, `http` in JS: only footer links `https://lovespark.love/`, `https://ko-fi.com/joonat` opened by user click, and a `mailto:`) |
| Storage reads per page load | 1 `chrome.storage.local.get` per frame (content_script.js:167); 0 messages to the service worker (background.js:69-70: "No message relay is needed") |
| Cursor images | 628 PNG (314 at 32x32, 314 at 64x64, 1,301,316 B, largest 4,844 B) + 56 SVG (viewBox 32x32, 141,774 B) = 684 files, 1,443,090 B. Nothing above 64x64, nothing above 32 CSS px |
| Delivery | `chrome.runtime.getURL(...)` URLs inside one injected `<style>`; not data URIs or blobs; only the chosen pack's URLs are in the stylesheet |
| Shared-lib hashes (`lib/`) | `lovespark-base.css` 3c756e4fc8adb1a3455ba34baa0b0854a9e96c2f; `lovespark-theme.js` a139cc97429474d774db9c4af5f8a19cbdb9bce7; `lovespark-tokens.css` a5246e1b502493503af09f6196d81518031289f1 (identical in all three audited extensions); `lovespark-footer.js` d8339701ce42cabff3da6b8d5abf2e79c21e7f87; `lovespark-footer.css` 63fcf99c8ff5a85369eb35e2878fb409a5766f11 |
| Name (`_locales/en/messages.json`) | "Aesthetic Pink Retro Cursor Pack by LoveSpark", 45 chars |
| Description | "14 cute Y2K Korean cursor packs — kawaii bunnies, ribbons, boba and more. Free, no tracking.", 92 chars (limit 132) |
| Locales | 55 directories; all 55 `messages.json` have the same md5 (ff3e0b04954a9b59f028cfd13f4f979c), i.e. English text in every locale |
| API style | `chrome.*` everywhere (background.js:11, content_script.js:23, popup.js:5); `lib/browser-polyfill.min.js` is 10,113 B and is loaded by popup.html:189 but never used |
| Theme selector | dropdown, `aria-label="Change Theme"`, header "Change Theme" (popup.html:21-25); correct |
| Mascot | `<img src="mascot.png" alt="Sparky — LoveSpark mascot" ...>` popup.html:17; mascot.png 24,338 B |
| Fonts shipped | 51 woff2, 1,037,688 B (`lib/fonts/`) |

## How the cursor is applied (quoted)

One `<style id="lovespark-cursors">` is appended to `document.head || document.documentElement` at `document_start` (content_script.js:159-163). Its rules (content_script.js:77-92):

```
html, body, body *, body *::before, body *::after {
  ${frameCursor(pack, "default", 0, defH, "auto")}
}
${POINTER_SEL} { ${frameCursor(pack, "pointer", 0, ptrH, "pointer")} }
${TEXT_SEL} { cursor: url("${txt}") 16 16, text !important; }
${WAIT_SEL} { ${frameCursor(pack, "wait", 0, "16 16", "wait")} }
```

Each `frameCursor` emits a plain `url()` declaration then an `image-set(url(..) 1x, url(..@2x) 2x)` declaration, both `!important` (content_script.js:55-58). So: CSS only. No element follows the mouse, no canvas, no trail or sparkle elements exist anywhere in the code.

## How animation works

- Driver: `setInterval(tick, FRAME_MS)` with `FRAME_MS = 150` (content_script.js:37, 140). Max 6.67 ticks/s per frame-document.
- Started by one `mousemove` listener (content_script.js:133-142): `{ capture: true, passive: true }`, not throttled; per event it does `performance.now()`, an `instanceof Element` test and an assignment. Cheap. It is the only pointer/mouse listener in the extension (`grep -n addEventListener content_script.js` shows 1 mousemove; the rest is `storage.onChanged`).
- `tick()` (content_script.js:112-131) stops itself when the mouse has been idle 400 ms (`IDLE_MS = 400`, line 38), or the feature is off; otherwise it does one `hovered.matches(SKIP_SEL)`, one `hovered.matches(POINTER_SEL)` and one `hovered.setAttribute("data-lsc-f", "p3")`. The frame rules are attribute selectors (`[data-lsc-f="d3"][data-lsc-f], ...::before, ...::after`, lines 68-76), so each step invalidates one element, not the document.
- Frames per loop: 8 to 16 at 150 ms (cursor_frames.js; default pack 8 default + 8 pointer + 1 wait).
- Still mouse: nothing runs (interval is cleared). Hidden tab: no `mousemove` events arrive and the interval is cleared 400 ms after the last move, so nothing runs. Feature off: `live.enabled` is false, listener returns at once, interval never starts.
- Style recalculation rate while moving: at most 6.67 incremental recalcs/s per document (one marked element plus its ::before/::after). A whole-document recalculation happens only when the pack or on/off changes (content_script.js:158 `style.textContent = ...`, one reparse per frame in every open tab). NEEDS-RUN: DevTools Performance, 10 s of mouse movement over a 2,000-element page, count "Recalculate Style" events and their "Elements affected" (expect 1-3 per tick; verify the inherited `cursor` property does not dirty descendants).
- Changing `cursor` on `html`/`*` DOES force a whole-document recalculation (it is a style rewrite); the design avoids doing it per frame. The earlier author measured that rewriting the stylesheet per frame cost "151 recalcs = 5.8 s on 20k elements" and abandoned it (BUGS_AND_ITERATIONS.md, v1.1.43 entry, "Dead ends").

## What "14 light animated packs" means, and what was already optimised

"Light" = pre-rendered PNG loops (`gen_frames.mjs`) stepped on the hovered element only while the mouse moves, replacing SMIL-animated SVG cursors (commit 98e40aa; CHANGELOG 1.1.43). Quoted claims in the repo (author's, headless, MacBook, NEEDS-RUN on a real low-end PC): 900 moves on 2,000 elements, renderer time 4,724 ms (v1.1.41) to 675 ms (cursors off 395 ms, static SVG 822 ms); mouse still for 15 s, Chrome CPU 4.71 s to 0.22 s (off 0.21 s); the old design cost "about 30% of a core per visible tab". Also done: OG PNG packs and 4 Pointer packs removed (21 to 14 packs; zip 3.09 to 2.66 MB), mascot 150 KB to 24 KB, script applies at `document_start`, `host_permissions` added so open tabs get the script on update.
Not optimised: `all_frames`, the `body *` universal selector, one JS context per frame, unused lib/fonts, the shipped-but-unused SVGs.

## Findings

### P0 (broken or policy risk)

None confirmed. The highest-risk policy item is the combination in P1-1.

### P1 (user-visible or performance)

**P1-0. The store still serves 1.1.41; the fix for the lag exists only in main.**
`git show 2099cf6:themes/lovespark-retro-cursor/content_script.js` (the 1.1.41 tree): Y2K packs are `cursor: url("${def}") ...` pointing at `default.svg` that contains `animateTransform` (SMIL). Same tree's default pack: `const DEFAULT_PACK = "retro-pink"` (static 32x32 PNG). So in the store today, users on the default static pack are cheap, users who picked any of the 18 animated Y2K packs get the SMIL cost (author's number: about 30% of a core per visible tab while the mouse is still; NEEDS-RUN on a 4 GB dual-core). Fix: release 1.1.44+. Caveat: after upgrading, `sanitizePack()` maps the removed `retro-pink` to `cyworld-dotti-pointer` (content_script.js:20-25), which is animated, so default-pack users move from static to animated with no prompt (see P1-4). Measure: same harness as the earlier author on an actual Windows dual-core, 4 GB, integrated GPU, headed Chrome, 900 moves, 1.1.41 vs 1.1.44 vs cursors off.

**P1-1. One JS context + one storage read per frame, in every frame, even with the feature off.**
manifest.json:38-40: `"run_at": "document_start", "all_frames": true, "match_about_blank": true`. Every iframe (ads, embeds, srcdoc, about:blank) gets an isolated-world context, 8,654 B of script to compile, ~10-19 KB of CSS to parse, one `chrome.storage.local.get` (content_script.js:167) and a registered listener. Cost scales with tabs x frames, which is where memory is lost on a 4 GB PC. NEEDS-RUN: open 5 ad-heavy news pages, compare Chrome Task Manager "Memory footprint" with the extension on vs off; count frames with `performance.getEntriesByType('navigation')` per page or `chrome://process-internals`.
Fix: put the static state in declarative CSS (`content_scripts[].css`, or `chrome.scripting.registerContentScripts({css:[...]})` per chosen pack, switched with `insertCSS/removeCSS` from the service worker). No JS context per frame, no async storage hop (cursor is there before first paint), immune to pages that replace `<head>`, and off-state costs nothing if the script is unregistered. Keep a small JS file only for the animation, and consider injecting it only into frames larger than ~100x100 px. Do not drive frames with CSS custom properties: the earlier author measured that as slower (BUGS_AND_ITERATIONS.md, "Dead ends").

**P1-2. Universal `!important` rule flattens every semantic cursor.**
content_script.js:78: `html, body, body *, body *::before, body *::after { cursor: url(...) ..., auto !important; }` followed only by pointer, text and wait rules. In 1.1.41 only the OG PNG packs mapped grab/crosshair/not-allowed (the PNG branch, removed in 1.1.42, commit 98e40aa); the Y2K packs never mapped them, so for them this was always the case. Effects, all by cascade (the `!important` author rule beats site rules): `cursor: none` (video players hiding the cursor, games) is overridden; `grab/grabbing`, `col-resize/ew-resize`, `zoom-in`, `not-allowed`, `crosshair`, `move`, `help`, `progress` all show the pack's arrow; disabled buttons look clickable. NEEDS-RUN: a test page with each `cursor` keyword, plus YouTube fullscreen. Fix: set the default cursor on `html` only, without `!important` on the universal part, and let inheritance carry it (author-specified cursors then win naturally); only add explicit rules for elements whose UA default is pointer/text. This also removes `body *::before/::after` matching on every element.

**P1-3. Hand cursor lost over link and button children and over script-made clickables.**
`POINTER_SEL` (content_script.js:40) matches only the interactive element itself; its descendants match `body *` (line 78, `!important`) and therefore get the default arrow instead of inheriting `pointer`. Common cases: `<a><span>text</span></a>`, `<button><svg/></button>`, React `div` cards with site-set `cursor:pointer` (not matched by `[onclick]`, no role). The opposite error also exists: `[tabindex]:not([tabindex="-1"])` (same line) turns any focusable container (modals, `main tabindex=0`) into a big hand zone. `tick()` uses the same `matches(POINTER_SEL)` (line 125), so animation frames agree with the CSS, not with what the user sees natively. NEEDS-RUN on a test page. Fix: same as P1-2 (inheritance), plus `a *, button *, summary *, label[for] *` selectors.

**P1-4. Default-pack upgrade silently changes cursor and adds animation for ~all default users.**
background.js:3 `DEFAULT_PACK = "cyworld-dotti-pointer"`; OG packs (`retro-pink`, `sakura-peach`, `starlight-purple`) are migrated only when the popup is opened (popup.js:115-119, 232-235); the content script just falls back (content_script.js:20-25). Users who never opened the popup keep the stored id `retro-pink` and see a different, animated cursor after update. Fix: migrate in `ensureDefaults()` (background.js:14-30) and add a visible "Animation: on/off" setting (does not exist; `grep -c reduced-motion content_script.js` = 0, so `prefers-reduced-motion` is also ignored by the cursor, only the popup honours it, popup.css). Offer static frame 0 as the low-end mode.

**P1-5. `web_accessible_resources` matches `<all_urls>` with a fixed extension id (fingerprinting).**
manifest.json:43-52. Any website can `fetch('chrome-extension://<id>/cursors/<pack>/text.svg')` (or load it as an image) to detect that the extension is installed and which pack is chosen (only the chosen pack is requested by the page, but all 684 files are probeable). For a "no data collection, privacy-first" suite this matters. Fix: `"use_dynamic_url": true` on the resource entry (Chrome 117+; `getURL` then returns a per-session URL).

**P1-6. Broad access combination draws store review attention.**
`<all_urls>` content script in all frames + `scripting` + `<all_urls>` host permission (manifest.json:11-17, 29-41). All are needed for the current design. If P1-1's declarative CSS is adopted, `scripting` may still be needed for `registerContentScripts`; the `onInstalled` re-injection (background.js:36-62) can be dropped (CSS content scripts do not have the "open tabs stay cursor-less" problem only if registered with `persistAcrossSessions`; verify) which would remove the reason `host_permissions` were added in 1.1.42. NEEDS-RUN: confirm on update that already-open tabs still pick up a registered CSS script; if not, keep re-injection.

**P1-7. Text-selection and editor sites: attribute writes on page DOM.**
content_script.js:128 `hovered.setAttribute(FRAME_ATTR, ...)` mutates page DOM 6.67x/s while moving. Page-side `MutationObserver({attributes:true, subtree:true})` (editors, analytics, extensions such as spell checkers) will fire. The code already skips `contenteditable` and text inputs (SKIP_SEL, line 45) but not CodeMirror/Monaco/ProseMirror hosts that wrap content in plain divs. NEEDS-RUN: Google Docs, GitHub, Notion, Monaco playground with a MutationObserver counter in the page.

### P2 (cleanup, correctness at the edges)

- **No error handling around the async start**: content_script.js:195 `void loadAndApplyState();` and :186 `chrome.storage.local.get(..., cb)` with no `lastError` check; after an extension update the old copy throws "Extension context invalidated" into the page console (unhandled rejection). Add try/catch and bail out.
- **Style node can be lost**: no re-attach if a page replaces `<head>` or the `<html>` content (Turbo/htmx/Hotwire, `document.open`). The README states "no mutation observers" by design. NEEDS-RUN on such a site. Declarative CSS (P1-1) fixes this for free.
- **`onInstalled` fires for every reason**, including browser updates (background.js:64-66): add `details.reason` check; also `chrome.tabs.query({})` (line 45) includes discarded tabs, use `{discarded:false}` to avoid touching tabs Chrome parked under memory pressure (NEEDS-RUN effect).
- **Duplicated constants, drift risk**: `DEFAULT_PACK` x3 (background.js:3, content_script.js:10, popup.js:105), pack name lists x3 (content_script.js:12-18, popup.js:106-112, cursor_frames.js), hotspots x2 (content_script.js:74-75, popup.js:148-149), migration tables x2 that cover disjoint ids (background.js:5-10 vs popup.js:115-119). Extract one `packs.js` loaded by all three.
- **Unused shipped files**: `lib/lovespark-badge.js` 1,156, `-lifecycle.js` 1,096, `-popup.js` 1,499, `-stats.js` 1,458, `-theme.js` 1,727, `-tokens.css` 5,128 (12,064 B total, none referenced by popup.html); `lib/browser-polyfill.min.js` 10,113 B loaded and unused (popup.js uses `chrome.*`); 14 `wait.svg` files (never referenced: page uses `wait-0.png`, popup uses default/pointer only); `.zipignore` does not exclude `BUGS_AND_ITERATIONS.md` (30,940 B), `CHANGELOG.md`, `README.md`.
- **Fonts**: 1,037,688 B in `lib/fonts/`. By name, the popup CSS/HTML reference only Press Start 2P, DM Mono, Comfortaa, Lexend, Atkinson (`grep -l` over `*.css *.html *.js`: Lora, Playfair, Rajdhani, Orbitron appear in 0 files). Unreferenced families: Lora 239,472 B, Playfair 154,516 B, Rajdhani 46,160 B, Orbitron 11,768 B = 451,916 B (44% of the font payload, 17% of the zip). Trim `lib/lovespark-fonts.css` (21,382 B, 54 `@font-face`) to the five used families and subset to latin.
- **Locales are not translated**: all 55 `messages.json` are byte-identical English (md5 ff3e0b04...). The name, `default_title` (manifest.json:23 hardcoded English), `popup.html:6` title and all popup text are English only (`grep -c i18n *.js` = 0). Either translate (the store listing in the user's language is the only place it shows) or ship just `en`.
- **README vs reality**: README/CHANGELOG 1.1.42 say "18 packs" and the 1.1.41 store listing says 21; main has 14. The store listing and screenshots must be refreshed with the release.
- **Popup `role="dialog"` on `<main>`** (popup.html:13) is not a dialog; harmless.
- **Frame-count constants must match `gen_frames.mjs`**: `FRAME_MS = 150` (content_script.js:37) duplicates `STEP = 0.15` (gen_frames.mjs:29); a comment is the only link. Generate `FRAME_MS` into `cursor_frames.js`.

## Why it may lag on an old PC (static cost model; every line NEEDS-RUN)

| Driver | Source | Scales with | Expected on 4 GB dual-core |
|---|---|---|---|
| Custom cursor updates on mouse move (old SVG path re-rasterised each update, "~4.4 ms each", author) | v1.1.41 default.svg SMIL | mouse moves x elements | the only large number measured; gone in 1.1.43+ for PNG |
| Per-frame content-script context + parse | manifest.json:38-40 | tabs x frames | memory, not CPU; probably the biggest remaining item |
| `body *`, `body *::before`, `body *::after` selectors | content_script.js:78 | DOM size | style-resolution time on large pages (author: 2.2 s to 10.7 s per 900 moves over 200 to 20,000 elements with the SVG design) |
| 6.67 Hz attribute write | content_script.js:128 | moving mouse only | tiny |
| New HCURSOR per distinct frame on Windows | n/a (Chrome internals) | frames used | unknown; measure with ETW or Windows Performance Recorder, Chrome CPU while moving over a link for 30 s |
| Decoded cursor bitmaps | PNG 32x32 (4 KB decoded), 64x64 (16 KB decoded) | frames used per renderer | negligible: <= ~0.6 MB even for 16 frames x 2 kinds |

Minimum PC: unknown without a run; the static model says anything that runs Chrome smoothly is fine for 1.1.44 as long as the user is not on 1.1.41 with an animated pack. A fair statement for the store listing waits for the NEEDS-RUN measurements.

## Ranked optimisations for a low-end Windows PC (order of expected gain)

1. **Release 1.1.44+ to the store.** Removes SMIL cursor re-rasterisation (author: still-mouse 4.71 s to 0.22 s per 15 s; 4,724 to 675 ms per 900 moves). Measure: headed Chrome on the target PC, same 900-move script, 1.1.41 vs 1.1.44 vs off; Task Manager CPU while the mouse is still over a tab with an animated pack.
2. **Declarative CSS instead of a JS context per frame (P1-1).** Cuts per-frame V8 context, parse, storage read; fixes lost-style and apply-before-paint. Measure: Task Manager memory footprint with 20 tabs x ad-heavy pages, extension on/off, before/after; `chrome://process-internals`.
3. **Replace the universal `body *` + `!important` with inheritance from `html` (P1-2, P1-3).** Removes a declaration and two pseudo-element rule matches from every element; also fixes the semantic-cursor bugs. Measure: Performance panel "Recalculate Style" total over a scripted scroll + 900 moves on a 20,000-element page.
4. **"Animation" setting, default off when `navigator.hardwareConcurrency <= 2`, `deviceMemory <= 4` or `prefers-reduced-motion` (P1-4).** Removes the mousemove listener, timer, attribute writes and about two thirds of the CSS (frame rules) in the cases that matter. Measure: bytes of injected CSS (30 rules to ~4) and CPU while moving over a link.
5. **Restrict frames**: inject the animation script only in frames that are visible and larger than ~100 px; keep CSS-only elsewhere. Measure: frames per page vs memory.
6. **Dynamic-URL WAR, drop dead weight** (P1-5, P2 list): not CPU, but 0.45 MB fonts + 12 KB lib + unused SVGs cut the install size and the fingerprinting surface.

## Top 3 upgrades

1. Ship 1.1.44+ with an explicit migration (stored `retro-pink` etc. rewritten in `ensureDefaults`), refreshed listing (14 packs), and an "Animation" on/off setting that defaults to static on low-end or reduced-motion.
2. Move the static cursor to declarative CSS and inheritance (`html`-level default, no universal `!important`), keeping JS only for animation; this fixes P1-1, P1-2, P1-3 and lost-style together, and add `use_dynamic_url` to WAR.
3. Clean the package and the fleet gaps: drop unused lib files and 452 KB of fonts, translate or delete the 54 duplicate locales, extract one shared pack/constants module, and add a harness (the earlier author's Playwright script) to the repo so every release prints renderer-ms per 900 moves and bytes injected per frame.
