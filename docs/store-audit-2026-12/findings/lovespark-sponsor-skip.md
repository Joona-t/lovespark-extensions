# Audit: YouTube Sponsor Skip (`productivity/lovespark-sponsor-skip`)

All paths below are relative to `productivity/lovespark-sponsor-skip/` unless stated. Static read only; nothing was run except one 6-line `node:vm` reproduction of script-scope redeclaration (no repo script, no tests). Behavioural claims are marked NEEDS-RUN.

**Summary**
1. Two probable P0 load-time breakages in Chrome: `content.js` and `background.js` re-declare names that `core.js` already declared in the same shared global scope (SyntaxError, reproduced in a `vm` shared context), and the background `onMessage` listener returns a Promise while `lib/browser-polyfill.min.js` is a 473-byte alias stub that does not wrap listeners. Both need one Chrome run to confirm.
2. Rejection is most likely a policy/disclosure cause: PRIVACY.md says "does not share data with third parties" while the SW sends a hash prefix, the category list, and the user's IP to `sponsor.ajay.app`. The "YouTube" trademark in the name, added in the same release that was rejected, is the second candidate.
3. Cleanup: about 1.1 MB of 1.8 MB is fonts, 7 unused shared-lib files, tests/contract/MISSION_PLAN, a WAR-exposed `mascot.png` that content scripts never use, and 55 identical English locale dirs.

Counts: P0 = 3, P1 = 8, P2 = 9.

## Facts table

| Item | Value |
|---|---|
| Version | 2.0.36 (`manifest.json:4`), `minimum_chrome_version` 121 (`:5`), MV3 |
| Size | `du -sk .` = 1820 KB, 153 files; `lib/fonts` = 1108 KB (51 woff2); `_locales` = 220 KB (55 dirs); `mascot.png` 149,896 B |
| Permissions | `["storage"]` only. No `tabs`, `alarms`, `scripting`, `unlimitedStorage` |
| Host permissions | `*://*.youtube.com/*`, `https://sponsor.ajay.app/*` (`manifest.json:11-12`) |
| Content scripts | 2 entries, both `*://*.youtube.com/*`, no `all_frames`: CSS at `document_start` (`:30`), JS at `document_idle` (`:41`) |
| Bytes injected per youtube.com tab (any page: home, studio, music) | JS 28,424 B (polyfill 473 + core.js 7,453 + content.js 20,498) + CSS 1,581 B = **30,005 B** (`wc -c`) |
| WAR | `mascot.png` for `*://*.youtube.com/*` (`:57-64`) |
| CSP | `extension_pages`: `script-src 'self'; object-src 'self'; font-src 'self'` |
| Hosts contacted | `sponsor.ajay.app` only (SponsorBlock). Two other `https://` strings in code are a base URL for `new URL` (`core.js:18`) and footer/settings links opened by the user (ko-fi.com, lovespark.love, mailto, sponsor.ajay.app) |
| Shared-lib hashes (sha1, 12 chars) | base.css `3c756e4fc8ad`, theme.js `a139cc974294`, tokens.css `a5246e1b5024`: all match the fleet values |
| Name | `__MSG_extName__` = "YouTube Sponsor Skip" (20 chars). All 55 locales identical (one distinct name/description tuple) |
| Description | "Auto-skip YouTube sponsors, intros & outros. Three skip modes, progress bar visualization, channel whitelisting. SponsorBlock 💕" = 127 chars (limit 132) |
| API namespace | `browser.*` everywhere, 0 `chrome.` uses in runtime files. Polyfill is the stub (`lib/browser-polyfill.min.js`) |
| Theme selector | popup: dropdown with "Change Theme" header (`popup.html:22`). settings: cycling light/dark button `btnDarkMode` (`settings.html:18`) |
| Mascot | present with alt "Sparky — LoveSpark mascot" (`popup.html:15`, `settings.html:13`) |

### Exact network request (the only one)
`background.js:143-148`:
```js
const prefix = (await sha256(videoID)).slice(0, 4);
const url = `https://sponsor.ajay.app/api/skipSegments/${prefix}?categories=${encodeURIComponent(JSON.stringify(categories))}`;
...
const response = await fetch(url, { signal: controller.signal });
```
- Sent: GET, URL path = first 4 hex chars of SHA-256(full video id); query = JSON array of the currently non-"off" category names. No custom headers, no body, no cookies (cross-origin fetch from SW, default credentials mode), no extension-generated identifier.
- Implicitly visible to the server: IP address, browser User-Agent, an `Origin: chrome-extension://<id>` header (extension ID, same for all users), request timing. The 4-char prefix narrows a viewing event to 1/65,536 of videos; it is derived from browsing activity.
- Response is filtered locally by exact `videoID` (`core.js:64-68`). Full video ID never leaves the device.
- Triggered once per video navigation when the cache (1 h memory, 24 h `storage.local`) misses, plus one retry after 3 s on failure (`content.js:443-450`).

## P0: broken or policy risk

### P0-1. `content.js` re-declares names `core.js` already declares (SyntaxError, content script never runs) — NEEDS-RUN
`manifest.json:35-39` loads `core.js` then `content.js` as classic scripts into one isolated-world global scope. `core.js` declares `function isValidVideoId`, `function parseYouTubeVideoId`, etc. (`core.js:11,15,70,121,155`). `content.js:4-7`:
```js
const {
  isValidVideoId, parseYouTubeVideoId, isInRange,
  createLifecycleController, createVideoBinding
} = globalThis.LoveSparkCore;
```
A `const` that collides with a global function declared by an earlier script throws. I reproduced with `node:vm`, running `core.js` then this exact destructuring statement in the same context: `SyntaxError: Identifier 'isValidVideoId' has already been declared`. If Chrome behaves the same (it does for same-world content scripts per the spec's GlobalDeclarationInstantiation), nothing in `content.js` executes: no skipping, no markers, no toasts.
Why it matters: the extension's core function would be dead on YouTube. `npm run check` only runs `node --check` per file (`tests/check-package.js:58-61`) and `tests/background.test.js:85` runs `background.js` alone in a fresh `vm` context, so neither catches cross-file collisions.
Fix: delete the destructuring and use the globals directly, or wrap each file in an IIFE, or have `core.js` only export `globalThis.LoveSparkCore` with its internals in an IIFE (best; also stops `CATEGORIES`, `MODES` leaking into the page-adjacent scope).
NEEDS-RUN: load unpacked in Chrome, open `youtube.com/watch?v=<any>`, open the content-script console context for the extension, look for "Identifier ... has already been declared" under Errors on `chrome://extensions`.

### P0-2. `background.js` re-declares `CATEGORIES` (service worker fails to start) — NEEDS-RUN
`background-worker.js:7` does `importScripts('lib/browser-polyfill.min.js', 'core.js', 'background.js')`; `importScripts` shares one global scope. `core.js:3` has `const CATEGORIES = Object.freeze([`, `background.js:4-5`:
```js
const {
  CATEGORIES,
```
Same `vm` reproduction: `SyntaxError: Identifier 'CATEGORIES' has already been declared`. The SW would fail registration (Chrome shows "Service worker registration failed. Status code: 15"). `tests/chrome-load-smoke.js:132-135` is designed to catch this, but I did not run it and there is no recorded pass in `BUGS_AND_ITERATIONS.md`; the smoke test also pings from inside the SW itself (`chrome.runtime.sendMessage` from the worker does not reach its own `onMessage`), so I doubt it can pass as written.
Fix: as P0-1. Add a content-script load check to the smoke test (inject core.js + content.js into one context).
NEEDS-RUN: `chrome://extensions` > Errors / "Inspect views: service worker"; then `npm run smoke:chrome` (not run here).

### P0-3. Background `onMessage` returns a Promise but there is no real polyfill — NEEDS-RUN
`background.js:489-494`:
```js
browser.runtime.onMessage.addListener((message, sender) =>
  handleMessage(message, sender).catch(error => { ... })
);
```
`lib/browser-polyfill.min.js` is the 473-byte stub (`globalThis.browser = globalThis.chrome`). Chrome's native contract is `return true` + `sendResponse`; Promise-returning listeners are the Mozilla polyfill's feature. If Chrome does not honour the returned Promise, every `sendMessage` from popup, settings and content script resolves `undefined` or rejects ("message port closed before a response was received"): fetchSegments, stats, whitelists, undo all fail. Firefox handles it natively. `MISSION_PLAN.md` item 8 says "the bundled polyfill is only an alias" and chose `browser.*` anyway.
Same pattern in `content.js:543-594` (`return Promise.resolve(...)` for `getPageState`/`getChannelInfo`), which the popup and the `Alt+Shift+W` command depend on.
Fix: ship the real `webextension-polyfill` (or `browser-polyfill.min.js` from the fleet, which other extensions like Anti-Brainrot already use per memory notes) or switch to `sendResponse` + `return true`.
NEEDS-RUN: after fixing P0-1/2, open popup on a watch page; check `getStats` result is non-undefined (popup would show "Waiting for current video status…" forever if broken, `core.js:107`).

## P1: user-visible or performance

### P1-1. Privacy policy contradicts the code on third-party sharing (SURE)
`PRIVACY.md:54`: "Share data with third parties" is listed under things the extension does **not** do, and `PRIVACY.md:33`: "No other network requests". But `background.js:145` sends a browsing-derived hash prefix plus category list (and the IP) to `sponsor.ajay.app`. PRIVACY.md does disclose the request in "Network Requests", so the document contradicts itself. Fix: replace the bullet with "Share your browsing history; the only third-party transfer is the SponsorBlock lookup described above", and mirror it in the CWS "Privacy practices" tab (declare "Web history"/"Website content" as transmitted, not sold, only for the single purpose).

### P1-2. Hover-preview or any other `<video>` can hijack the player binding — NEEDS-RUN
`content.js:600-604`:
```js
document.addEventListener('loadedmetadata', event => {
  if (event.target?.matches?.(YT.VIDEO) && event.target !== videoEl && isValidVideoId(currentVideoID)) {
    attachVideo(event.target);
```
`YT.VIDEO` is `'video.html5-main-video, video'` (`:14`), so `matches` is true for any `<video>`, including inline hover previews. `attachVideo` detaches the real player's `timeupdate`/`seeking` listeners (`core.js:162-169`), so auto-skip silently stops until the next navigation. `getVideoElement()` (`:60`) also returns the first `video` in DOM order. Fix: use only `video.html5-main-video` (or `#movie_player video`).
NEEDS-RUN: watch a video, hover a sidebar/home thumbnail until its preview plays, then reach a sponsor segment.

### P1-3. No ad detection: skip logic runs against ad playback — NEEDS-RUN
`grep -c "ad-showing\|ad-interrupting" content.js` = 0. YouTube plays pre/mid-roll ads in the same `<video>` element, so `onTimeUpdate` (`content.js:381-402`) compares ad time to the content's segments, can seek the ad, and records a fake skip (`:368-373`); `injectProgressMarkers` (`:319-350`) can size markers from the ad's duration. Fix: bail out in `onTimeUpdate` when `getPlayer()?.classList.contains('ad-showing')` and re-inject markers on `durationchange`.

### P1-4. Channel whitelist uses stale or inconsistent channel info — NEEDS-RUN
`content.js:67-73` reads `#channel-name a, ytd-channel-name a, #owner-name a` and is called in `lookupForVideo` (`:463`) 300 ms after `yt-navigate-finish`, when the owner DOM may still hold the previous video's channel, so a whitelisted channel can be matched to the wrong video. `id` is a handle (`/@x`), a `UC…` id (`/channel/`), or a full href fallback (`: href`), so the same channel stored from two page types never matches. Toast label `Allow from @${channel.name}` (`:233`) prefixes `@` to a display name ("@Linus Tech Tips"). Fix: read the owner link only after its `href` has changed following navigation (retry briefly), normalise to the `UC…` id or handle consistently, and drop the `@` prefix.

### P1-5. `initStorage()` runs on every service-worker wake and reads all of storage
`background.js:551` calls `initStorage()` at top level, and again from `onInstalled`/`onStartup` (`:545-546`). Each wake does `browser.storage.local.get(null)` twice (`:516`, `:193`) over a cache that grows by one key per (video, category-set) with no cap (`writeCache` `:87-96`; purge only removes >7 days old). On a heavy user that is thousands of keys read on every SW wake (~every 30 s of idle then next event), and the three concurrent calls at browser start race on the same `set`. Fix: run init only in `onInstalled`/`onStartup`; move the cache purge to `chrome.alarms` (needs `alarms` permission) or an LRU cap of ~500 entries at write time.

### P1-6. SW state held in globals is lost when the worker sleeps (design)
`background.js:40-43`: `memoryCache`, `tabState`, `tabRequest`, `statsMutationChain` are module globals. After sleep the popup's `getStats` falls back to `tabState.get(...)` (`:414`) which is empty, and the popup only recovers if the content script answers `getPageState` (`popup.js:201`, `:207`). Cache falls back to storage (fine). Fix: keep `tabState` in `storage.session` (no new permission) or rely solely on the content script's state.

### P1-7. Content script and CSS injected on every YouTube page, 30 KB per tab
`manifest.json:24-41`: matches `*://*.youtube.com/*` including `music.youtube.com`, `studio.youtube.com`, `tv.youtube.com` and plain `http://`. On `music.youtube.com`, `music_offtopic` defaults to `auto` (`background.js:35`), so songs can be auto-skipped. The CSS only matters on watch pages. Fix: `matches` to `https://www.youtube.com/*` (+ `https://m.youtube.com/*`), `host_permissions` the same, and inject nothing on the home feed beyond the listener (or register via `scripting` on `yt-navigate-finish`).

### P1-8. Settings page uses a cycling theme button and a different theme system than the popup
`settings.html:18` `btnDarkMode` cycles light/dark (`settings.js:10-17`), violating the fleet rule "dropdown labelled Change Theme". Popup stores `theme` with 4 values (`popup.js:5-34`), settings stores `darkMode`; picking "Slate" in the popup does nothing in settings. Neither page loads `lib/lovespark-theme.js`, `lovespark-tokens.css`, or `lovespark-base.css` (only `lovespark-fonts.css` + `lovespark-footer.css` are linked, `popup.html:7-9`), so the "identical" shared files ship but are dead, while `popup.css:5+` carries its own forked `--ls-*` variables. Fix: link the shared lib and use one dropdown component in both pages.

## P2: cleanup

- **P2-1** Dead files in the zip: `tests/` (4 files), `contract/` (11), `evidence/preexisting-lib.sha256`, `MISSION_PLAN.md`, `BUGS_AND_ITERATIONS.md`, `generate_icons.py`, `package.json`, `.gitignore`. Exclude via the package script. Note `tests/check-package.js:84-92` asserts custody hashes of `lib/` files, so any legitimate shared-lib sync will fail `npm run check`.
- **P2-2** Unused shared-lib files shipped: `lib/lovespark-badge.js` (1156 B), `-lifecycle.js` (1096), `-popup.js` (1499), `-stats.js` (1458), `-theme.js` (1727), `-base.css` (3166), `-tokens.css` (5128) are not referenced by any HTML or manifest entry.
- **P2-3** Fonts: 51 woff2 files (1108 KB) and a 21,382 B `lovespark-fonts.css` for two small pages; popup uses `--ls-font-body/display` only. Ship only the families actually selectable (likely 2 to 3).
- **P2-4** `web_accessible_resources` exposes `mascot.png` (`manifest.json:57-64`) but `grep -n "mascot\|getURL" content.js background.js` finds nothing: the resource is not used by any page. Remove it (reduces extension fingerprinting by sites).
- **P2-5** All 55 `_locales/*/messages.json` contain the identical English strings (single distinct tuple). Either translate or ship only `en` (reduces zip, avoids "localised" listing that is not localised).
- **P2-6** `host_permissions` for `*://*.youtube.com/*` duplicates `content_scripts.matches`; it is only needed for `tabs.query({url})` in `background.js:326`. Replace the broadcast with `chrome.tabs.query({})` filtered by `tab.url` (needs `tabs`) or let each content script listen to `storage.onChanged` and drop the host permission and the broadcast.
- **P2-7** `reportPageState` sends the whole `activeSegments` array including private `_skippedAt/_notifying/_userAllowed/_receiptId/_skipPromise` fields (`content.js:454-457`) for structured-clone; harmless but `_skipPromise` is a Promise on the object (cloned as `{}`). Send only `{segment, category, UUID, mode}` as `getPageState` already does (`:578`).
- **P2-8** `segment._undoRequested` etc. mutate objects used for `reportPageState`; `popup.js:84-106` `animateTo` starts a 18 ms interval per call without cancelling a prior one (`:92`), so rapid `loadStats` calls overlap. Minor.
- **P2-9** Docs/text: README says Chrome Web Store "Coming soon" (`README.md:22`) though listed; description ends with the bare keyword "SponsorBlock 💕" (`_locales/en/messages.json`); `BUGS_AND_ITERATIONS.md` first 4 entries are malformed (`## : |2026-03-05|||...`); PRIVACY contact link points to the repo, not a hosted policy URL.

Considered and fine (verified): no `innerHTML` with page data (only `insertAdjacentHTML` of the static footer string, `popup.js:257`; page-derived channel name goes through `textContent`, `content.js:90`); no `eval`/`new Function`/remote script; no `setInterval` in content/background; the content MutationObserver observes only `<title>` with `childList` (`content.js:606-609`, low cost, never disconnected but page-lifetime); `timeupdate` handler is O(segments) with no storage writes (stats writes only per skip, `background.js:263-289`, serialized by `statsMutationChain`); `yt-navigate-finish` + `popstate` + title observer are handled and debounced 300 ms (`content.js:598-609`); storage is `storage.local` (no sync 8 KB/100 KB quota exposure; whitelist capped at 500, receipts at 100).

## Selectors the extension depends on (test live)

| Selector | Where | Use |
|---|---|---|
| `video.html5-main-video, video` | `content.js:14`, used `:60`, `:600-601` | find player video; also matches ANY video (P1-2) |
| `#movie_player, ytd-player, .html5-video-player` | `content.js:15`, used `:63-65`, `:170` | toast host (appended into player, sets `position: relative` on it, `:174`) |
| `.ytp-progress-list` | `content.js:16`, used `:323` | parent for `.ls-segments` markers |
| `#channel-name a, ytd-channel-name a, #owner-name a` | `content.js:17`, used `:68` | channel id and name for whitelist |
| `title` | `content.js:606` | SPA nav observer |
| Events | `yt-navigate-finish` (`:598`), `popstate` (`:599`), `loadedmetadata` capture (`:600`), `timeupdate` and `seeking` (`core.js:167-168`) | SPA/lifecycle |
| URL shapes | `/watch?v=`, `/shorts/<id>`, `/embed/<id>` | `core.js:19-20` (embed never reached: no `all_frames`) |
| Not used (gap) | `.ad-showing`, `.ytp-ad-*` | see P1-3 |

## Rejection analysis (v2.0.36)

The store listing text and CWS dashboard fields are not in the repo, so every cause below is judged from manifest, code, README, PRIVACY.md and `BUGS_AND_ITERATIONS.md`.

| Candidate | Verdict | Evidence |
|---|---|---|
| User data policy / privacy policy mismatch | **SURE (contradiction in the file)**, GUESS that it triggered the rejection | `PRIVACY.md:54` "does not ... Share data with third parties" vs `background.js:145` sending a browsing-derived prefix + categories + IP to a third party; `manifest.json:88-91` already declares `browsingActivity` for Firefox only |
| Third-party data transmission not disclosed in listing/dashboard | GUESS | PRIVACY.md discloses it in-file; whether the CWS Privacy tab and listing do is unknown. Description (`messages.json`) never says data goes to a third party |
| Privacy policy missing / not hosted at a URL | GUESS | policy is a repo file; contact points to GitHub (`PRIVACY.md` last line); no hosted URL in repo |
| Name uses the "YouTube" trademark / implies affiliation | GUESS (strong) | `BUGS_AND_ITERATIONS.md` entry dated 2026-06-26 renamed "LoveSpark Sponsor Skip" to "YouTube Sponsor Skip" and bumped to 2.0.36, the rejected version; `grep -i "affiliat\|trademark"` over README/PRIVACY/HTML/locales = 0 hits (no non-affiliation notice) |
| Misleading / keyword-stuffed description | GUESS (weak) | ends with bare "SponsorBlock 💕", names a third-party product and an emoji; 127 chars, no repeated-keyword spam. Claims "Three skip modes" are true (auto/notify/highlight, plus off) |
| Unnecessary or broad host permissions | GUESS | `*://*.youtube.com/*` includes http and every subdomain (music, studio, tv) while `*://*.youtube.com/*` is also duplicated in content scripts; `sponsor.ajay.app` is justified. Not a hard violation |
| Single purpose | Unlikely (GUESS) | one purpose (skip segments). Footer links (ko-fi, mailto) are not a second function |
| Excessive permissions | No | only `storage` |
| Remote code / obfuscation / minified | No (SURE) | no remote script, `eval`, `new Function`; no minified code (polyfill is a readable 14-line stub despite the `.min.js` name) |
| Non-functional ("does not work as described") | GUESS, depends on P0-1/2/3 | if the SW or content script fails to load, reviewers testing on a watch page see nothing happen |
| Manifest issues | Low | `background` has both `service_worker` and `scripts` (`:14-20`, valid in Chrome 121+), unknown `browser_specific_settings` is ignored by Chrome (warning only) |

Most likely, in order: (1) functional failure on review (P0), (2) privacy/disclosure contradiction (P1-1), (3) "YouTube" in the name without disclaimer.

## Top 3 upgrades

1. **Make it load and respond in Chrome.** Fix the shared-scope redeclarations (IIFE-wrap `core.js`, drop the destructuring), ship the real `webextension-polyfill`, add a content-script load check and a real popup-to-SW round trip to `tests/chrome-load-smoke.js`, then run it.
2. **Fix the disclosure and the name for store review.** Rewrite `PRIVACY.md:54`, add a "not affiliated with YouTube or SponsorBlock" line to the listing and README, rename to something like "Sponsor Skip for YouTube" (or LoveSpark-prefixed), narrow `matches` and `host_permissions` to `https://www.youtube.com/*`, and set the CWS privacy tab to disclose the hash-prefix lookup.
3. **Harden playback logic and slim the package.** Restrict to `.html5-main-video`, skip during `.ad-showing`, normalise channel ids, replace per-wake `get(null)` with `onInstalled` plus an alarm-based capped cache purge; exclude tests/contract/MISSION_PLAN/unused lib files and 40 of the 51 fonts from the zip (about 1 MB smaller).
