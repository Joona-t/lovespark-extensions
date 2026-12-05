# Audit: privacy/lovespark-popup-blocker (store: "LoveSpark Popup Blocker", 3 users)

Summary
1. Popup blocking is a JS-only heuristic that runs in the top frame only and can be switched off by any page with one `postMessage`; the 125 network rules were last touched 2026-02-20 (288 days before this audit) and exclude `main_frame`, so "redirects" are not blocked.
2. The global ad-hiding stylesheet uses substring class selectors (`[class*="ad-container"]`, `[class*="ad-wrapper"]`) that match ordinary names such as `thread-container`, `read-container`, `head-wrapper`, and it ignores the "Disabled" switch.
3. Cheap fixes: declare `all_frames`, use `navigator.userActivation`, stop leaking 15 `var` globals into every page, and drop the unused permission and stub polyfill.

## Facts

| Item | Value |
|---|---|
| Version | `manifest.json:4` `"version": "1.0.38"` |
| Folder size | 1,319,283 bytes in files; `du` 1.6M; no `.zipignore` |
| Permissions | `declarativeNetRequest`, `storage` (`manifest.json:6-9`); `host_permissions: ["<all_urls>"]` (`:10-12`) |
| Content scripts | 5 entries (`manifest.json:16-63`): CSS + isolated JS + MAIN-world JS on `<all_urls>` at `document_start`; CSS + JS on `*://*.youtube.com/*`. None sets `all_frames` (default false = top frame only) |
| Bytes injected per page | 14,934 on every page (content-main.js 9,351 + content-general.js 1,548 + content-styles.css 4,035); +10,934 on YouTube (content-youtube.js 7,573 + youtube-styles.css 3,361) = 25,868 total on YouTube (`wc -c`) |
| DNR | 1 ruleset, 125 block rules (`rules.json`), 0 regex, priorities all 1, ids unique; 83 rules use `["script","sub_frame","xmlhttprequest"]`; no rule lists `main_frame`. Limits: 125 of 30,000 |
| Hosts contacted | None (no `fetch`/`XMLHttpRequest`/`WebSocket` in non-vendor JS). UI links on click: `lovespark.love`, `ko-fi.com/joonat` (`lib/lovespark-footer.js:10-13`) |
| API style | `chrome.*` only. `lib/browser-polyfill.min.js` is a 473-byte stub (`globalThis.browser = globalThis.chrome`), referenced by no html/manifest; it is not the real Mozilla polyfill |
| Storage | `storage.local` only; counters `popupsBlocked*`, `ytAdsSkipped*`, `adsHidden*` (the last pair is never incremented: `grep adsHidden` hits only background.js defaults/reads) |
| Shared-lib shasum (first 12 hex) | `lovespark-base.css` 3c756e4fc8ad; `lovespark-theme.js` a139cc974294; `lovespark-tokens.css` a5246e1b5024 (identical across all five audited extensions); popup loads only `lib/lovespark-footer.js` (`popup.html:60`) |
| Name (en) | "LoveSpark Popup Blocker", 23 chars |
| Description (en) | "Block popups, redirects & YouTube ads. Browse in peace.", 55 chars |
| Block-list dates | `rules.json` last commit 2026-02-20 (8c60510, "Initial release"); `content-styles.css` and `youtube-styles.css` 2026-02-20; `content-main.js` 2026-03-04; `content-youtube.js` 2026-10-08; manifest 2026-06-26 |
| Theme selector | Dropdown, header "Change Theme" (`popup.html:20-24`); trigger has no `aria-haspopup`/`aria-expanded` |
| Mascot | `popup.html:14` `alt="Sparky — LoveSpark mascot"` |
| gecko | `strict_min_version` absent (`manifest.json:89-97`) although a `world: "MAIN"` script is used (`:34`) |

## P0 (broken or policy risk)

### P0-1 Any page can disable the blocker and inflate or spam its stats
The MAIN-world listener trusts any same-window message:
`content-main.js:235-239`
```
window.addEventListener('message', function (event) {
  if (event.source !== window || !event.data) return;
  if (event.data.__ls === 'setEnabled') {
    window.__loveSparkEnabled = !!event.data.enabled;
```
`event.source === window` is true for messages posted by the page's own scripts, so a page (or an ad script) can run `postMessage({__ls:'setEnabled',enabled:false},'*')` or simply set `window.__loveSparkEnabled = false` (`content-main.js:9`) before opening its popups. The isolated-world bridge has the same hole in the other direction: `content-general.js:11-21` forwards every `{__ls:'popupBlocked'}` message to the background, which does two storage reads and a write per message (`background.js:100-105`, `incrementStat`), so a page can inflate the counter or hammer storage. For a blocker that targets hostile pages, the off-switch must not be reachable from the page.
Fix: do not use `window.postMessage` for control; use a per-page random-name `CustomEvent` created by the isolated script and read once (or the `world: ISOLATED` + `scripting.executeScript` handshake), keep the enabled flag in a closure rather than on `window`, and rate-limit reports in `content-general.js`.
NEEDS-RUN: open a local page with `<script>postMessage({__ls:'setEnabled',enabled:false},'*'); setTimeout(()=>window.open('https://example.com'),0)</script>` plus a click handler that opens a popup; confirm the popup is no longer blocked.

## P1 (user-visible or performance)

### P1-1 Top-frame only: popups from iframes are never intercepted
`manifest.json:26-35` (MAIN-world script) has no `all_frames`, so `window.open` is overridden only in the top document (`content-main.js:172`). Ad iframes (cross-origin, usually sandboxed with `allow-popups`) call their own, un-wrapped `window.open`. Since the webNavigation fallback was deleted (`BUGS_AND_ITERATIONS.md` entry 2026-02-25, "Popup blocking now relies solely on the content-script window.open override"), nothing else covers them.
Fix: add `"all_frames": true` and `"match_about_blank": true` to the MAIN and isolated popup scripts (extra injected bytes per frame: see Facts), keep per-frame gesture state.
NEEDS-RUN: local page with a cross-origin `<iframe srcdoc>` that calls `window.open` on click; confirm it opens.

### P1-2 Redirect blocking is claimed but not implemented; the network list cannot stop navigations
`_locales/en/messages.json` description: "Block popups, redirects & YouTube ads." No code touches `location.assign/replace/href` or `beforeunload` (`grep -n "location\.\(href\|assign\|replace\)" content-*.js` finds only `new URL(url, location.href)` calls). In `rules.json` every rule restricts `resourceTypes`, e.g. rule 1
```
{"id": 1, "priority": 1, "action": {"type": "block"}, "condition": {"urlFilter": "||popads.net^", "resourceTypes": ["script", "sub_frame", "xmlhttprequest"]}}
```
none includes `main_frame`, so a navigation or popup landing on those hosts loads. Also `window.open` to an ad domain is allowed whenever the click target scores 2 (an invisible overlay `<a>` or `<button>`): `content-main.js:159-160` `if (quality === 2) return true;`.
Fix: add `main_frame` to the type list of the pure-popup-network entries (`popads.net`, `popcash.net`, `propellerads.com`, `adcash.com`, `exoclick.com`, ...) so landing is blocked; remove "redirects" from the description until a redirect guard exists; consider blocking `window.open` to hosts on that list regardless of gesture.
NEEDS-RUN: navigate to `https://popads.net/` with the extension on and off.

### P1-3 Global ad-hiding CSS matches ordinary class names and ignores the "Disabled" switch
`content-styles.css:22-24`
```
[class*="ad-container" i]:not([class*="upload" i])...,
[class*="ad-wrapper" i]:not([class*="upload" i]):not([class*="address" i]),
[class*="ad-banner" i]:not([class*="upload" i]),
```
Substring matches hit `thread-container`, `read-container`, `load-container`, `head-wrapper`, `broad-banner`, `head-banner` (each contains `ad-container`, `ad-wrapper` or `ad-banner`; derived by string search, the guards only exclude upload/address/download/add). Line 84 `[class*="content-ad" i]` also matches `content-admin`, `content-address`, `content-advanced`. All of these become `display: none !important` on every site at `document_start`. Forum thread containers, readers and admin layouts are plausible casualties.
The stylesheet is injected by the manifest unconditionally (`manifest.json:21-24`), so toggling "Disabled" in the popup (`popup.js:88-101`) does not restore any hidden element; only the JS paths consult `isEnabled`.
Fix: use word-boundary-safe matching (`[class~="ad-container"]`, or `[class^="ad-"], [class*=" ad-"]`), drop the generic `*=` families, and gate every rule with an `html[data-ls-popup-off]`-style attribute (or inject/remove the CSS via `scripting` per enabled state). Compare with EasyList's generic hiding list, which is curated against false positives.
NEEDS-RUN: static page with `<div class="thread-container">hello</div><div class="head-wrapper">hi</div>`; check `getComputedStyle(...).display` with the extension on and with the popup switch off.

### P1-4 Page-global variable leak from the MAIN-world script (15 globals)
`content-main.js:7` wraps everything in `if (!window.__loveSparkInstalled) { ... }` but declares with `var`, e.g. `:13` `var INTERACTION_WINDOW = 400;`, `:21` `var POPUP_ALLOWLIST = [...]`, `:48` `var _gesture = {...}`, `:57` `var INTERACTIVE_TAGS`, `:100` `var _recentPopups`, `:168` `var _originalOpen`. In a classic script, `var` inside a block is hoisted to the global scope, so these become `window` properties in every page (`grep -c "^  var " content-main.js` = 15). Page scripts that define the same names collide, and the names are a fingerprint a site can use to detect and evade the blocker.
Fix: wrap in an IIFE (`(function () { ... })()`), keep `__loveSparkInstalled` as a non-enumerable property.

### P1-5 Time-window gesture check is stricter than the browser's and silently breaks async sign-in popups
`content-main.js:13` `var INTERACTION_WINDOW = 400;` and `:147` `if (Date.now() - _gesture.timestamp >= INTERACTION_WINDOW) return false;`. Chrome grants transient user activation for several seconds, and many login or payment flows do `await fetch(...)` before `window.open` (more than 400 ms on a slow connection). Those calls are blocked and `window.open` returns `null` (`:185`), which breaks pages that expect a handle. The allowlist (`:21-35`) covers some providers but not custom SSO, bank, or SAML domains.
Fix: use `navigator.userActivation.isActive` (and `hasBeenActive` only for debugging) rather than a hand-rolled 400 ms clock; keep the click-target quality and rate-limit checks.
NEEDS-RUN: page that clicks, waits 600 ms, then `window.open` of a same-site URL; confirm it is blocked and Chrome itself would have allowed it.

### P1-6 Muted video is force-unmuted after an ad; second ad within 4 s leaves audio muted
`content-youtube.js:77` `video.muted = true;` is set on every skip attempt, and `:108` `video.muted = false;` runs only inside `reportSkip`, which returns early within `MIN_SKIP_INTERVAL_MS` (`:97`). So (a) a user who had muted the video is unmuted after the first ad, and (b) when two ads follow within 4 s the second `reportSkip` exits before scheduling the unmute and the video can stay muted.
Fix: record `video.muted` before the first mute, restore that value when `.ad-showing` clears (observer on the same class attribute), independent of the stats dedup.
NEEDS-RUN: mute a YouTube video, play until an ad, check `document.querySelector('video').muted` afterwards.

### P1-7 `_isSameOriginish` treats every `*.co.uk` (and similar suffixes) as one site
`content-main.js:126-131`
```
var curBase = curParts.slice(-2).join('.');
var tgtBase = tgtParts.slice(-2).join('.');
if (curBase === tgtBase) return true;
```
`example.co.uk` and `evil.co.uk` both reduce to `co.uk`, so non-interactive click targets can open cross-site popups on those suffixes (also `com.au`, `co.jp`, `github.io`).
Fix: compare against a public-suffix-aware registrable domain, or just compare `origin` and `hostname` equality plus an explicit sibling-subdomain rule.

### P1-8 Background message handler has no error path
`background.js:97-168`: the IIFE has no `try/catch`; if any storage call throws, `sendResponse` is never called and the sender gets "message channel closed" (content-general `.catch` swallows it, popup checks only `lastError`). `getStats` also passes unvalidated fields through. `setEnabled` swallows DNR errors (`:142-144`).
Fix: wrap in `try { ... } catch (e) { sendResponse({ ok:false, error: String(e) }) }`; validate `message.enabled` is boolean.

### P1-9 Network rule list is 288 days old, small, and has no refresh path
`rules.json` has 125 domain-only rules (`git log -1 -- rules.json` = 2026-02-20) with a fixed resource type set; no EasyList/pop-up-specific lists, no `$popup` rules (DNR cannot express them). It does not update except via a store release. Compared with uBlock Origin / AdGuard which rely on `$popup` filters and `no-window-open-if` scriptlets [unverified specifics], this extension's effectiveness rests on the one-frame heuristic in P1-1.
Fix: generate the domain list from a maintained source in CI (same approach as `lovespark-adblock/scripts/build-rules.mjs`, which already converts EasyList), add `main_frame`, and show the list date in the popup.

## P2 (cleanup)

- `manifest.json:10-12` `host_permissions: <all_urls>` is unused: no `scripting`, no `tabs` URL reads (`background.js:147` `tabs.query({})` and `tabs.sendMessage` work without it), no DNR redirect/header rules. The install warning stays because of content script `matches`, but the redundant host permission invites reviewer questions.
- `lib/browser-polyfill.min.js` (473 bytes) is a stub that no file loads; the `lib/` folder carries unused shared files (`lovespark-theme.js`, `-badge.js`, `-stats.js`, `-lifecycle.js`, `-popup.js`) and `lovespark-fonts.css` (21,382 bytes) plus 51 woff2 (1,108 KB) for a 2-stat popup.
- `adsHiddenToday`/`adsHiddenTotal` are stored and reset but never incremented or shown (`background.js:23,63-84,119-121`).
- `background.js:172-176` runs `initStorage` three times on install (`onInstalled`, `onStartup`, top-level call), each reading and possibly writing storage; the top-level call alone suffices on every worker start. Unawaited rejection if storage fails.
- `background.js:4-5` `let sessionYTAds` is a service-worker global that is incremented and never read.
- `background.js:14-39` `incrementStat` is a three-step read-modify-write (two `get`, one `set`) per event, so concurrent events lose counts; UTC date (`:16`) rather than local.
- `content-youtube.js:71` `document.querySelector('video')` can pick a hover-preview video rather than the main player; use `player.querySelector('video.html5-main-video')`.
- `content-youtube.js:100` `chrome.runtime.sendMessage(...).catch` relies on promise-returning `chrome.*` (fine on Chrome 99+; verify in Firefox).
- `youtube-styles.css` hides `.ytp-ad-skip-button-container` (`youtube-styles.css:13`) while `content-youtube.js:80-87` clicks the skip button; works because `.click()` ignores `display:none`, but it makes the manual skip button invisible when the JS path misses.
- Missing `gecko.strict_min_version` while using `world: MAIN` (needs Firefox 128+ [unverified]) and `chrome.action.setBadgeTextColor` unguarded (`background.js:56`).
- 55 locale files byte-identical to English (same compare as other extensions); `mascot.png` 149,896 bytes shown at 32x32.
- Popup theme dropdown trigger lacks `aria-haspopup`/`aria-expanded` (`popup.html:20`); `popup.js:5` themes `retro/dark/beige/slate` differ from the fleet naming in `Claude x LoveSpark/CLAUDE.md`.

## Security and privacy review
- `innerHTML`/`insertAdjacentHTML`: only `popup.js:108` with the static footer string. No `eval`/`new Function`. No network request, remote code, or remote list.
- `HTMLElement.prototype.click` and `window.open`/`window.focus` are replaced with plain functions (`content-main.js:172,192,209`), not Proxies, so `toString()` and `.name` differ from native; sites can detect the override.
- Untrusted-origin control channel described in P0-1.

## Top 3 upgrades
1. Harden and widen the popup engine: closure-scoped state with a private control channel, `all_frames`, `navigator.userActivation`, IIFE scope, public-suffix-aware same-site check.
2. Replace the fragile global CSS with a curated, word-boundary-safe list that obeys the Disabled switch, and rebuild `rules.json` from a maintained list with `main_frame` for pop-up networks and a visible "list date".
3. Strip dead weight (stub polyfill, unused lib files, unused permission and counters, 55 identical locales) and fix the YouTube mute/unmute and `video` selection bugs.
