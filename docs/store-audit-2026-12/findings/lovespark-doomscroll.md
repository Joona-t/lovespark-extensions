# Audit: Pink Anti-Doomscroll (`neurodivergent/lovespark-doomscroll`)

1. Small, privacy-clean extension (permissions: `storage` only, no network, no background worker) whose code is mostly sound, but it is NOT publishable as-is: no README/LICENSE/PRIVACY/listing/screenshots in the folder, and the Firefox `data_collection_permissions` block looks schema-invalid.
2. Two real runtime bugs: the content script never re-activates after being disabled/snoozed at page load or after a snooze expires (`content.js:387`, `content.js:337-343`), and the SPA `history.pushState` patch runs in the isolated world so it likely never fires on X/Reddit/Facebook.
3. Everything else is P2 cleanup: ~40 KB of unused shipped lib files, 55 identical English "translations", UTC-based "today", light-pink whisper text probably unreadable on light-theme pages.

Counts: P0 = 2, P1 = 6, P2 = 12.

## Facts

| Item | Value |
|---|---|
| Version (manifest) | `0.1.39` (`manifest.json:4`); CWS dashboard draft is 0.1.0 |
| Folder size | `du -sh .` = 1.8M (lib/fonts 1.1M, _locales 220K, mascot.png 148K + media/mascot.png 148K, byte-identical per `cmp`) |
| JS/CSS/HTML bytes (wc -c) | content.js 13007, popup.js 9768, styles.css 3717, popup.css 13374, popup.html 4826, tests/popup-aria.test.js 3428 |
| Lib bytes | lovespark-fonts.css 21382, tokens.css 5128, base.css 3166, theme.js 1727, popup.js 1499, stats.js 1458, footer.css 1635, footer.js 1126, badge.js 1156, lifecycle.js 1096, browser-polyfill.min.js 10113 (not referenced anywhere) |
| Permissions | `["storage"]` (`manifest.json:6-8`). No host_permissions, no background/service worker. |
| Content-script hosts (8 patterns, 2 blocks) | `https://x.com/*`, `https://www.x.com/*`, `https://twitter.com/*`, `https://www.twitter.com/*`, `https://reddit.com/*`, `https://www.reddit.com/*`, `https://facebook.com/*`, `https://www.facebook.com/*` (`manifest.json:9-16` and `27-34`) |
| run_at / all_frames | CSS `document_start` (`manifest.json:24`), JS `document_idle` (`manifest.json:40`); `all_frames` not set (top frame only) |
| Bytes injected per matched tab | styles.css 3717 + content.js 13007 = 16,724 B (no lib files injected) |
| web_accessible_resources | `media/mascot.png` to the same 8 hosts (`manifest.json:56-71`) |
| CSP | `script-src 'self'; object-src 'self'; font-src 'self'` (`manifest.json:74`) |
| Hosts contacted at runtime | None. `grep -n http` over JS/CSS/HTML finds only footer anchor links (`lib/lovespark-footer.js:10,13`: lovespark.love, ko-fi.com/joonat) plus a `mailto:` (`:16`). No fetch/XHR/eval/new Function. |
| Shared-lib hashes (shasum sha1, 12-char) | base.css `3c756e4fc8ad`, theme.js `a139cc974294`, tokens.css `a5246e1b5024` = all match the fleet-known values |
| Name | `__MSG_extName__` -> "Pink Anti-Doomscroll" (20 chars) |
| Description | "Gentle doomscroll awareness for Twitter/X, Reddit, and Facebook — pink tint, whisper nudges, and sparkles 🌸" (107 chars incl. emoji as 1 code point per Python `len`; CWS limit 132) |
| Locales | 55 dirs in `_locales`; `md5 -q _locales/*/messages.json \| sort -u \| wc -l` = 1, i.e. every one is the same English text |
| Storage | `chrome.storage.local` only (not sync); no per-scroll writes |
| Tests | `tests/popup-aria.test.js` has 4 `test(` blocks (`grep -c`), all for popup aria-expanded; nothing for content.js. Not run (per instructions). |
| Site-specific selectors | None. The extension never touches page DOM except its own overlay. (Nothing to live-test for stale selectors.) |

## Findings

### P0 — broken or policy risk

**P0-1. No store-listing package, README, LICENSE or privacy policy in the extension folder.**
`ls` of the folder: `.gitignore BUGS_AND_ITERATIONS.md _locales content.js generate_icons.py icons lib manifest.json mascot.png media popup.* styles.css tests`. Sibling focus-blossom has `CWS-LISTING.md PRIVACY.md STORE-LISTING.md SUBMIT.md cws-shots README.md LICENSE`; this one has none. CWS requires a privacy-policy URL (the dashboard's Privacy tab), a detailed description, at least 1 screenshot (1280x800 or 640x400), a 440x280 small promo tile, single-purpose statement and justification for host access. The global rules also require README + MIT LICENSE per repo. Fix: write CWS-LISTING.md, PRIVACY.md ("collects nothing, storage.local only, no network"), capture 3-5 screenshots incl. the overlay on x.com, add README/LICENSE (or confirm the monorepo root LICENSE covers it).

**P0-2. Firefox `data_collection_permissions` looks schema-invalid.**
`manifest.json:79-82`:
```
"data_collection_permissions": {
  "is_exempt": true,
  "justification": "This extension does not collect, transmit, or store any user data."
}
```
Mozilla's documented shape is `{"required": ["none"]}` (e.g. `required`/`optional` arrays). `is_exempt`/`justification` are not keys I know of [unverified: check against the current AMO manifest docs/web-ext lint]. AMO validation will probably reject or warn; Chrome ignores `browser_specific_settings`, so this does not block CWS but blocks any Firefox/Edge-via-AMO publish. Fix: replace with `"data_collection_permissions": {"required": ["none"]}` and run `web-ext lint`.

### P1 — user-visible or performance

**P1-1. Content script never re-activates if it starts disabled/snoozed/site-off.**
`content.js:387`: `if (!shouldBeActive(state)) return;` happens BEFORE the storage listener (`:392`) and scroll listener (`:391`) are registered. If the page loads while `enabled:false`, a site toggled off, or inside a snooze window, nothing is listening for later changes. Flipping Enabled in the popup does nothing until that tab reloads. Fix: always register `chrome.storage.onChanged` and the scroll listener (or at least the storage listener) and gate on `shouldBeActive` inside. NEEDS-RUN: set Enabled off in popup, open x.com, turn Enabled on, scroll 60 s; expect no nudge (bug) vs nudge (fixed).

**P1-2. Snooze expiry never wakes the tab.**
`content.js:337-343`: on the storage change that sets `snoozeUntilTs`, `shouldBeActive` is false so `removeEventListener('scroll', onScroll)` runs. Expiry is just a timestamp passing, so no storage event fires and the listener is never re-added (`shouldBeActive`'s `Date.now() < s.snoozeUntilTs` at `:76` is only evaluated on events). Tab stays dead until another storage write happens (another tab's nudge bump can accidentally revive it). Fix: set a `setTimeout` for `snoozeUntilTs - Date.now()` to re-run the activation check, or simply never remove the passive scroll listener and early-return inside `onScroll`. NEEDS-RUN: snooze 10 min, wait 10 min on an open x.com tab, scroll continuously 60 s; expect no nudge.

**P1-3. SPA navigation patch is in the wrong JS world.**
`content.js:396-405`: `history.pushState = function(){ _pushState.apply(...); reinit(); }`. Content scripts run in the isolated world; the page's own React/Reddit router calls the MAIN-world `history.pushState`, which this patch does not wrap. So `reinit()` almost certainly never fires on X/Reddit/Facebook route changes; only `popstate` (`:395`, which does cross worlds) works. Effect is small (counters persist across navigations, arguably desirable) but the code is dead and `reinit` also contains a stale-element path. Fix: delete the patch and rely on `popstate` + the persistent overlay, or use `"world":"MAIN"` if reset-on-navigation is really wanted. NEEDS-RUN: on x.com open DevTools, run `history.pushState` in page console vs content-script context and confirm they are different functions; navigate Home -> Explore and check `reinit` via a temporary log.

**P1-4. "Today" stats reset at UTC midnight, not local midnight.**
`content.js:28`: `function todayStr() { return new Date().toISOString().slice(0, 10); }` and `popup.js:250`: `const today = new Date().toISOString().slice(0, 10);`. A user in UTC-8 sees "Nudges today" zero out at 4 pm; in UTC+10 at 10 am. Fix: format local date (`toLocaleDateString('en-CA')`) in one shared function.

**P1-5. Whisper text colour likely unreadable on light pages.**
`styles.css:38`: `color: rgba(255, 182, 193, 0.95);` (light pink) with a pink text-shadow, font-size 14px (`:37`), over a tint capped at `tintOpacity` 0.10-0.15 (`popup.js:55-57`). On X "Light", Reddit light and Facebook (white), contrast is far below WCAG 4.5:1. Also hard-coded `Georgia`. NEEDS-RUN: trigger the nudge on x.com Light and facebook.com and screenshot; measure contrast. Fix: give the whisper a dark translucent pill background (`rgba(26,10,18,.75)`) with light text.

**P1-6. Popup may clip its content.**
`popup.css:44-50`: `html, body { width: 340px; ... overflow: hidden; }` with no max-height or scroll; the popup stacks stats card, message, 4 cards, snooze, footer (popup.html:34-124 + footer). Chrome popups cap at 600 px tall; the design rules say scroll the body, never clip. NEEDS-RUN: open the popup at 100% zoom on a 720p screen and check whether the footer/credit line is cut off. Fix: `overflow-y:auto; max-height:600px` on `body`.

### P2 — cleanup

- **P2-1. Fleet-shared lib files shipped but unused.** `popup.html` loads only `lib/lovespark-footer.js` and `lib/lovespark-theme.js` (`popup.html:129-130`). `lovespark-badge.js`, `-lifecycle.js`, `-stats.js`, `-popup.js`, `browser-polyfill.min.js`, `lovespark-tokens.css` are never referenced (`grep` of popup.html/manifest finds none; `popup.html:7-10` links only fonts, base, popup, footer css). `lovespark-theme.js` is loaded but never `init()`'d (BUGS_AND_ITERATIONS.md says "inert"), and `popup.js:5-38` duplicates it. ~25 KB of dead code plus the 10 KB polyfill (the BUGS file records the polyfill was deliberately removed at commit 9b81222 but a copy came back with the fleet sync). Fix: package only referenced files, or have popup.js use `LoveSparkTheme.init()`.
- **P2-2. 1.1 MB of fonts for a popup that uses two families.** `popup.css:40-41`: `--ls-font-body: 'DM Mono'`, `--ls-font-display: 'Press Start 2P'`; beige/slate set `'Lora'` (`popup.css:359`). `lib/fonts/` holds 51 woff2 files and `lovespark-fonts.css` 54 `@font-face` matches (grep -c), including Playfair, Orbitron, Rajdhani, Comfortaa, Lexend, Atkinson. Fix: subset the bundle to DM Mono, Press Start 2P, Lora (latin only).
- **P2-3. 55 locale folders, all identical English.** `md5 -q _locales/*/messages.json | sort -u | wc -l` = 1. CWS will advertise 55 languages while users see English; the popup/whisper text is not localised at all (`content.js:34-43`, `popup.html` hard-coded strings). Fix: ship only `en` until real translations exist, or localise via `chrome.i18n`.
- **P2-4. Duplicate mascot.** `mascot.png` (root) and `media/mascot.png` are byte-identical (`cmp`); root copy referenced nowhere (`grep mascot.png` finds only `media/mascot.png` at `manifest.json:59`, `popup.html:17`, `content.js:110`). 148 KB for a 400x266 image displayed at 80 px (`styles.css:96`). Fix: delete root copy, downscale to ~160 px wide.
- **P2-5. web_accessible_resources fingerprinting surface.** `manifest.json:56-71` exposes `media/mascot.png` to x.com/reddit/facebook pages, so those sites can probe `chrome-extension://<id>/media/mascot.png` to detect the user has this extension. Fix: inject the mascot as a data URL (fetch inside the isolated world, or inline base64 in CSS) and drop WAR.
- **P2-6. Overlay mascot has empty alt.** `content.js:111`: `mascotEl.alt = '';` The UI rule asks for descriptive alt on every Sparky use. Decorative-empty is defensible for a non-interactive overlay (and the whisper is not in a live region either); document the decision or add `aria-hidden`/alt.
- **P2-7. Non-atomic counter updates and no error handling.** `content.js:136-150` (`bumpNudge`/`bumpPause`) read then write; two tabs nudging at once lose counts. `showOverlay` calls `bumpNudge()` (`:162`) and `hideOverlay` calls `bumpPause()` (`:190`) with no `.catch`; `init` `getState().then(...)` (`:384`) has none either. After an extension update/reload, orphaned content scripts throw "Extension context invalidated" as unhandled rejections on every scroll-driven nudge. Fix: guard with `chrome.runtime?.id`, `.catch(() => {})`, and move counts to a single debounced accumulator (the shipped `lovespark-stats.js` `createAccumulator` already does this and is unused).
- **P2-8. rAF loop runs every frame while the overlay is visible.** `content.js:229-280`: `decayTick` re-queues `requestAnimationFrame` at ~60 Hz for the whole time the nudge is up, even while the user is actively scrolling (when it does nothing) and then writes 3 style properties per frame during decay (`:263-265`). A 1 Hz timer or CSS transition would do. Also `onScroll` itself uses a second rAF (`:288`); both are fine on a fast machine, worth trimming on a slow PC. NEEDS-RUN: Chrome Performance panel while the overlay is visible on a throttled CPU (6x).
- **P2-9. Scroll tracking only watches `window`.** `content.js:391` + `:290` use `window.scrollY`. Inner scroll containers (Facebook modals/Reels viewer, Reddit shreddit post overlays, X dialogs) never fire a window scroll, so time in them is not counted. NEEDS-RUN: scroll 60 s inside a Facebook Reels viewer / Reddit expanded post; expect no nudge. Fix: capture-phase `scroll` listener (`addEventListener('scroll', onScroll, {capture:true, passive:true})`) and compute delta from `e.target.scrollTop`.
- **P2-10. Narrow host coverage.** `manifest.json:9-16` omits `mobile.twitter.com`, `m.facebook.com`, `old.reddit.com`/`sh.reddit.com`; `rawHostname` strips only `www.` (`content.js:30`) so a subdomain would not match `sites` even if matched. Acceptable for v1, state in listing. Also no Instagram/TikTok/YouTube Shorts, where doomscrolling is common (feature, not defect).
- **P2-11. Popup friction and a11y gaps.** No way to cancel an active snooze (`popup.js:159-172` just disables the button); theme trigger button text is the current theme name, not the rule's "Change Theme" label, and it lacks `aria-haspopup`/`aria-label` (`popup.html:20-22`; "Change Theme" appears only as the menu header at `:24`); no Escape/arrow-key handling (`popup.js:22-32`); theme set is retro/dark/beige/slate, not the fleet's bubblegum/retro/noir/beige. Fleet-consistency note only; the shared `lovespark-theme.js` has the same list. The dropdown is a dropdown (not a cycling button), top-right, so the main rule is met.
- **P2-12. Duplicated defaults and stale comments.** `DEFAULT_STATE` is copy-pasted in `content.js:10-20` and `popup.js:42-52`, and `MODE_PRESETS` lives only in popup (`popup.js:54-58`) so content script trusts the stored numbers; the header comment (`content.js:2-3`) still talks about "Sync storage" although the code uses `storage.local`. Packaging also ships dev-only `generate_icons.py`, `tests/`, `BUGS_AND_ITERATIONS.md`. Fix: build script that zips an allowlist (note `.gitignore` already excludes `*.zip`).

Checked and fine: no `innerHTML` with page data (only `insertAdjacentHTML` with the static shared footer, `popup.js:260`); no timers beyond popup UI ones (`setInterval` only in popup, `popup.js:108,167`, both cleared); no MutationObserver anywhere; the scroll listener is passive and rAF-throttled (`content.js:391,284-288`); no storage writes per scroll tick; storage.local so 8 KB/item and sync write-rate limits do not apply; `getState()` deep-merges the nested `sites` object (`content.js:24`); overlay is `pointer-events:none` and reduced-motion is honoured (`styles.css:112-121`); no service worker so no SW state loss.

## What blocks publishing

1. Listing assets and text: no screenshots, promo tile, detailed description or single-purpose statement (P0-1). Draft is at 0.1.0 in the dashboard; the 0.1.39 package must be re-uploaded.
2. Privacy: no privacy-policy URL or PRIVACY.md (P0-1). The truth is simple (no collection, no network), so write it and fill the Privacy practices tab as "no data collected".
3. Permission justification: `storage` only; the real review surface is the host access to four sites via content scripts ("Read and change your data on x.com, twitter.com, reddit.com, facebook.com"). Justification: reads only `window.scrollY` and adds an overlay; says so in the dashboard field.
4. Manifest issues: none block CWS. The Firefox `data_collection_permissions` shape (P0-2) blocks AMO.
5. Bugs: P1-1 and P1-2 (the extension stops nudging after a snooze or a disabled start) would make early reviews bad; fix before shipping.
6. Package hygiene: strip unused lib files, duplicate mascot, 54 font faces and 54 duplicate locales (P2-1..4) so the zip is small and the listing does not claim 55 languages.
7. Trademark: description names Twitter/X, Reddit, Facebook. Referential use is normal; add a "not affiliated" line to the listing.
8. Name: "Pink Anti-Doomscroll" is fine (20 chars) but popup title says "Anti-Doomscroll" (`popup.html:6,18`); align.

## Overlap with the other focus tools

- **Pink Anti-Doomscroll (this):** passive, time-based awareness of continuous scrolling on X/Twitter, Reddit, Facebook. Gentle nudge (tint, whisper, mascot, gauge), no blocking, no timers the user starts, no background worker, one permission. It is the only one of the three that detects behaviour rather than blocking sites or timing sessions.
- **lovespark-focus** (v1.1.45): Pomodoro timer plus site blocker, permissions `storage, alarms, declarativeNetRequest, notifications`, `<all_urls>`, background worker.
- **focus-blossom** (v1.0.48): site blocker plus flower garden reward, same permission set, `<all_urls>`.

lovespark-focus and focus-blossom overlap heavily with each other (both are declarativeNetRequest blockers with gamification); doomscroll does not overlap with either on behaviour: it needs no `<all_urls>`, no alarms, no notifications. Recommendation: do NOT merge doomscroll into a blocker (it would force a much heavier permission set on a very lightweight store listing). Publish it as its own simple "scroll awareness" extension, or fold it later into the Pomodoro tool as an optional "scroll-awareness" module only if a combined, less-scary-permissions variant is ever built. The real merge candidate is lovespark-focus + focus-blossom, not this one.

## Top 3 upgrades

1. **Fix the activation lifecycle** (P1-1, P1-2, P1-3): always register listeners, gate inside the handlers, schedule a timer for snooze expiry, drop the dead history patch, add `.catch` and the `chrome.runtime?.id` guard. Add a content.js regression test next to the existing popup test.
2. **Ship a publishable package**: CWS-LISTING.md, PRIVACY.md, screenshots, README/LICENSE, fix Firefox `data_collection_permissions`, and an allowlist zip that drops unused lib files, duplicate mascot, unused fonts and the 54 duplicate locales (target well under 300 KB).
3. **Make the nudge readable and robust everywhere**: legible whisper on light and dark pages (P1-5), local-time daily stats (P1-4), capture-phase scroll for inner containers (P2-9), popup scrolling (P1-6), and then run the NEEDS-RUN checks on live x.com, reddit.com, facebook.com.
