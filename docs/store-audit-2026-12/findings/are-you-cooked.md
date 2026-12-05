# Audit: Are You Cooked? (`productivity/are-you-cooked`)

1. Small, clean, one-permission (`storage`) tab-counter that pops a warning window at 5 and 10+ tabs; no network calls, no content scripts, no remote code. Security and privacy are good.
2. The real defects are packaging and store-readiness: the mascot file is `Mascot.png` but every reference is `mascot.png` (broken image on case-sensitive installs), there is no listing/promo/screenshot/privacy material in the repo, the badge goes blank after a browser restart, and the zip carries about 1.2 MB of unused shared lib (51 fonts, polyfill, 5 unused files) and 55 identical English locale copies.
3. It overlaps the other focus tools only loosely; it is the only one keyed on open-tab count. Keep it standalone or fold it into a suite-level "tab pressure" feature, not into doomscroll.

## Facts

| Item | Value |
|---|---|
| Version | 2.1.36 (`manifest.json`: `"version": "2.1.36"`); CWS drafts reportedly 2.1.5 |
| Manifest | MV3, `minimum_chrome_version` 102 |
| Folder size | `du -sh .` = 1.8M (lib 1.2M, `_locales` 220K, `Mascot.png` 302,782 B) |
| Own code bytes | background.js 4333, popup.js 3467, warning.js 3184, popup.css 12228, warning.css 9169, popup.html 2393, warning.html 1327 |
| Permissions | `storage` only; no host permissions |
| Content scripts | none; no `web_accessible_resources` |
| CSP | `script-src 'self'; object-src 'self'; font-src 'self'` |
| Bytes injected per web page | 0 (no content scripts). Per popup open: popup.js 3467 + popup.css 12228 + footer.js 1126 + footer.css 1635 + fonts.css 21382 + HTML 2393 = about 41.6 KB plus lazily loaded woff2. SW load: background.js 4333 + stats.js 1458 |
| Hosts contacted by extension code | none (no fetch/XHR/WebSocket). Footer renders links only (user clicks): `https://lovespark.love/`, `https://ko-fi.com/joonat`, `mailto:joona@lovespark.love` (`lib/lovespark-footer.js:10-16`) |
| Shared-lib hashes (12-char) | base.css `3c756e4fc8ad`, theme.js `a139cc974294`, tokens.css `a5246e1b5024`: all three match the fleet values. But none of the three is loaded by any page (see F8) |
| Name | `__MSG_extName__` = "Are You Cooked?" = 15 chars |
| Description | `__MSG_extDescription__` = "counts your tabs and roasts you accordingly 🔥" = 45 code points (46 UTF-16 units), under the 132 limit |
| Locales | 55 folders in `_locales`; every `messages.json` is 149 bytes with one SHA-1 (`6276bac3...`) across all 55, so all are English copies, not translations |
| Theme selector | Dropdown, header "Change Theme", right of header (`popup.html:16-28`); trigger `aria-label="Change theme"` |
| Mascot alt text | Present: "Sparky — LoveSpark mascot" (`popup.html:14,34`, `warning.html:15`) |
| Timers/polling | none in SW; only `setTimeout` 5 s auto-close in `warning.js:91` |

## Findings

### P0: broken or policy risk

**F1. Mascot filename case mismatch (broken image on case-sensitive FS).** `ls` shows `Mascot.png`; HTML references lowercase.
- `popup.html:14`: `<img class="header-mascot" src="mascot.png" alt="Sparky — LoveSpark mascot" />`
- `popup.html:34`, `warning.html:15` same; `generate_icons.py:7`: `SRC = ROOT / "mascot.png"` (script will fail on Linux/CI).
- All 16 sibling extensions use lowercase `mascot.png`; only this one is `Mascot.png`.
- Why: Windows and default macOS hide it; Linux/ChromeOS and any zip built on Linux show a broken Sparky and fail the "mascot in every UI" rule. A reviewer on Linux sees broken images.
- Fix: `git mv Mascot.png mascot.png` (two-step rename on macOS), rebuild zip. NEEDS-RUN: load unpacked on Linux or check zip entry names.

**F2. Store-listing and policy assets are not in the repo.** Siblings ship `CWS-LISTING.json`, `SHIPPING-CHECKLIST.json`, `promo-440x280.png` (e.g. `productivity/lovespark-clipboard-notes/`); this folder has none of them. No screenshots, no promo tile, no single-purpose text, no `storage` justification, no privacy policy URL anywhere (grep for "privacy" only hits README/research). See "What blocks publishing".

**F3. Privacy claims contradict the code.**
- `README.md`: "Zero permissions required" and "Tab counts are calculated in memory and never saved". Code requests `storage` (`manifest.json` `"permissions": ["storage"]`) and saves counts: `background.js:55` `await chrome.storage.local.set({ worstToday: count });` and `background.js:68-71` `mindfulHelpToday` / `mindfulHelpTotal`.
- `background.js:3`: `// Zero permissions: no tabs, no notifications.` is stale.
- `manifest.json` gecko justification says "does not ... store any user data".
- Why: CWS compares the privacy-practices form and policy to behaviour. The data is only local counters, harmless, but the text is wrong. Fix: reword to "stores only your theme choice and two local counters (peak tabs today, mindful saves); never leaves the device".

### P1: user-visible or performance

**F4. Badge is blank after browser/extension restart until a tab opens or closes.** `updateBadge` is only called inside `chrome.tabs.onCreated` (`background.js:82`) and `onRemoved` (`background.js:115`). There is no `runtime.onStartup`/`onInstalled`, and no call at top level. Badge text does not persist across browser restart. Fix: call a `refreshBadge()` at SW top level and on `onStartup`/`onInstalled`. NEEDS-RUN: restart Chrome with 8 tabs restored; icon shows no number.

**F5. Strict mode opens a focused OS-level popup window on every new tab at 10+.** `background.js:90-96` `if (count >= STRICT_THRESHOLD) {... fireWarning(count, tab.id, 'strict');` with `focused: true` (`background.js:37`). Only a 3 s cooldown (`background.js:10`). For a neurodivergent audience this is a hostile, focus-stealing interrupt with no snooze or off switch; there are no settings at all. Session restore or "open all bookmarks" fires `onCreated` per tab, so a burst of windows is possible. Fix: settings for thresholds / strict on-off / snooze, and ignore events during startup restore. NEEDS-RUN: open 12 tabs via "Open all in new tabs", count windows created.

**F6. Service-worker globals are lost on sleep.** `background.js:12-13`: `let mildWarningDelivered = false; let lastWarningTime = 0;`. `mildWarningDelivered` is restored asynchronously at `background.js:16`, so an `onCreated` event that wakes the worker can run before the restore resolves and re-fire the mild warning. `lastWarningTime` is never persisted, so the 3 s cooldown resets on every cold wake. Low frequency but real. Fix: read state inside the handler (`await chrome.storage.session.get(...)`) and persist `lastWarningTime` to session storage. NEEDS-RUN: let worker idle 30+ s at 4 tabs, open a 5th and 6th quickly.

**F7. "Today" is UTC, not local.** `lib/lovespark-stats.js:8`: `return new Date().toISOString().slice(0, 10);` and `popup.js:70`: `const today = new Date().toISOString().slice(0, 10);`. Peak/"mindful today" reset at UTC midnight (e.g. evening in the Americas, early morning in Asia). Fix: local date string (`toLocaleDateString('sv')`) in both places.

**F8. Zip ships large unused shared lib; popup does not use the fleet theme system.**
- Not referenced by any HTML/JS (checked with grep): `lib/browser-polyfill.min.js` (10113 B), `lovespark-base.css` (3166), `lovespark-tokens.css` (5128), `lovespark-theme.js` (1727), `lovespark-badge.js` (1156), `lovespark-lifecycle.js` (1096), `lovespark-popup.js` (1499). The polyfill is not loaded and no `browser.` call exists; code is pure `chrome.*` (`background.js:16`), which is fine for Chrome.
- `lib/fonts/`: 51 woff2 files, 1.1 MB, 54 `@font-face` blocks in `lib/lovespark-fonts.css`; the CSS only uses 'DM Mono' (`popup.css:36`), 'Press Start 2P' (`popup.css:37`), 'Lora' (`popup.css:347`). The other six families (Atkinson, Comfortaa, Lexend, Orbitron, Playfair, Rajdhani) are dead weight.
- Both pages are hand-themed instead (`popup.css:274-351` `body.theme-dark|beige|slate`; `warning.css:303` `:root[data-theme="dark"]`). Theme names are retro/dark/beige/slate (`popup.js:15`), not the fleet's bubblegum/retro/noir/beige. Fleet shared files are byte-identical but unused, so `sync-shared-lib.sh` changes nothing here.
- Fix: delete unused files, subset fonts to the three used (about 100-200 KB), then optionally move popup to `lovespark-tokens.css`.

**F9. Firefox claims are untrue as shipped.** `README.md` documents Firefox install and `manifest.json` has `browser_specific_settings.gecko`, but `"background": {"service_worker": "background.js"}` is not accepted by Firefox (it needs `background.scripts`) [unverified here; check current Firefox MV3 docs]. Also `chrome.storage.session` promise usage is fine in Firefox 115+. Fix: add `"scripts"` fallback or drop Firefox from README. NEEDS-RUN: `about:debugging` load.

### P2: cleanup

**F10. 55 locale folders are English copies.** Every file: `{"extName":{"message":"Are You Cooked?"},"extDescription":{"message":"counts your tabs and roasts you accordingly 🔥"}}`. Non-English store pages will show an English name/description anyway. They also make CWS list 55 languages without real support. Fix: delete all but `en`, or translate; HTML strings are hard-coded English and never use `__MSG_`/`i18n`.

**F11. Duplicate `:root` blocks and hard-coded colours.** `warning.css:1` and `warning.css:195` both `:root`; `popup.css:456-459` swatch colours are literals; `#D63466 / #E8457C / #9E4D6E` badge colours (`background.js:41-43`) hard-coded. Low value.

**F12. Stale/auto-generated docs.** `BUGS_AND_ITERATIONS.md` first four entries have empty headings (`## : |2026-03-02|||...`) and last entry says `**Commit:** TBD`; `plan.md` is the v2.1.0 dark-mode plan, still says `"darkMode: boolean"` (superseded by `theme`) and "Add `storage` ... currently `[]`". `research.md` is research notes only (not open items). Repo-version 2.1.36 vs dashboard 2.1.5 is a 31-patch gap with no changelog link between them.

**F13. Legacy key and unvalidated message.**
- `popup.js:48-49` / `warning.js:53-56` still read legacy `darkMode`; fine but dead for new installs.
- `background.js:124-125`: `chrome.runtime.onMessage.addListener((msg) => { if (msg.action === 'closeTab' && typeof msg.tabId === 'number' ...` does not check `sender`; harmless because there are no content scripts and `warning.html` is not web-accessible, but add `sender.id === chrome.runtime.id` and `sender.url` check as hardening. Also the listener never returns anything, fine.
- `popup.js:56`: `try { tabs = await chrome.tabs.query(...) } catch { return; }` leaves the popup with "—" and "counting..." and no stats if it fails.

**F14. `onCreated` does a full `tabs.query` per event and per removal** (`background.js:79`, `:112`) and writes `worstToday` only if larger (good, `background.js:54`). Cheap in practice; one storage read per tab create. No polling. No action needed beyond F4/F6.

## Security / privacy results (clean)

- No `eval`, `new Function`, remote script, `fetch`, `XMLHttpRequest`, or `WebSocket` (grep over `*.js` outside the polyfill: none).
- `warning.js:44-48` reads `count`, `level`, `tabId` from the query string; `count` goes to `textContent` (`warning.js:61`), `level` only compared, `tabId` coerced with `Number()` and range checked. The blocked URL is never shown; no redirect; no page-controlled data reaches `innerHTML`.
- The only `insertAdjacentHTML` is `popup.js:83` with the static footer string from `lib/lovespark-footer.js`, no dynamic input.
- Permission check: `chrome.tabs.query`, `chrome.tabs.remove`, `chrome.windows.create`, `chrome.action.*` all work without the `tabs` permission when URLs/titles are not read, so `storage` is the only permission needed and it is used (`background.js:16,53,68`, `popup.js:43,71`). No over-broad permission.

## What blocks publishing

Hard blockers:
1. Fix F1 (case-mismatch mascot) and rebuild a clean zip; without it the Linux/ChromeOS UI is broken.
2. Listing assets missing from the repo: icon 128 exists (`icons/icon128.png`), but there are no screenshots (1280x800 or 640x400, at least 1), no small promo tile 440x280, no detailed description, no category and no single-purpose statement. Create `CWS-LISTING.json` and `SHIPPING-CHECKLIST.json` like siblings.
3. Privacy tab text: need a `storage` justification ("saves theme and two local counters"), "no host permissions" note, data-use certification, and a privacy policy URL (README states claims that contradict the code, F3).
4. Reason the manifest in the zip must be 2.1.36 and the draft re-uploaded; a 2.1.5 draft package is outdated.

Soft (CWS review would likely pass): Firefox claims, 55 fake locales, 1.2 MB unused lib.

Why two draft items: not determinable from the repo (no listing record or store ID exists in this folder). Plausible causes, marked [unverified]: (a) a second item created when the name/ID changed and a new upload was started rather than updating the first, (b) one item created from a zip built before and one after the `__MSG_` locale/name change, (c) separate dev account vs publisher group. Check the dashboard: compare each draft's extension ID, the account/publisher group, and uploaded package manifest. Keep the one whose ID is in `docs` or listing, delete the other.

## Overlap

Reading code only: this extension reacts to the number of open tabs (5 = one auto-dismissing mild warning, 10+ = a forced choice popup on every new tab, with an option that closes the offending tab) and shows a daily peak and mindful-save counter. It does not look at page content, time on site, scrolling or focus sessions. I did not open `neurodivergent/lovespark-focus`, focus-blossom or lovespark-doomscroll in this pass, so I cannot say what they overlap; per the brief the doomscroll tool is about scrolling, a different trigger. Recommendation: do not merge now. If a merge is wanted later, fold it into one "focus" extension as a tab-pressure module, but it needs `tabs`-free logic only, so it would not widen that extension's permissions.

## Top 3 upgrades

1. Release hygiene in one pass: rename to `mascot.png`, delete the 7 unused lib files and 6 unused font families, collapse `_locales` to `en`, add `CWS-LISTING.json` + screenshots + promo tile, and fix README/manifest privacy text. (F1, F2, F3, F8, F10)
2. Reliability: refresh the badge on startup, persist cooldown/mild state in `storage.session` read inside handlers, use local date instead of UTC. (F4, F6, F7)
3. Humane controls: a settings page for thresholds, strict on/off and snooze, and no focus-stealing popup during session restore, which suits the neurodivergent audience better. (F5)
