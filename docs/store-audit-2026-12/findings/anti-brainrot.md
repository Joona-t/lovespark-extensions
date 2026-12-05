# Audit: Anti Brainrot for YouTube (neurodivergent/anti-brainrot)

1. Static read of every non-vendored JS/HTML/CSS file plus manifest and locales: P0 0, P1 6, P2 11. No network code, no background worker, one permission (`storage`); the extension is small and clean on privacy.
2. Biggest risks are YouTube coverage (Shorts rules are English-only and exact-match, `/shorts/` pages are never blocked) and an over-broad match (`*.youtube.com` runs generic-id CSS on Studio and Music).
3. Everything behavioural is marked NEEDS-RUN; selectors are listed in full in section "Selector inventory" for live testing.

## Facts

| Item | Value |
|---|---|
| Version (manifest) | 1.0.43 (`manifest.json:4`). Other version strings disagree, see P2-1 |
| Folder size | `du -sh` 1.7M; 1,358,987 bytes over all files; lib/fonts 51 files, 1108 KB (`du -sk`) |
| Permissions | `storage` only (`manifest.json:10-12`). No host_permissions, no background/service worker, no alarms |
| Content script | matches `*://*.youtube.com/*`, `run_at: document_start`, all_frames unset (top frame only) (`manifest.json:13-26`) |
| Bytes injected per YouTube tab | 18,495 = polyfill 10,113 + content.js 4,465 + styles.css 3,917 (`wc -c`) |
| Web-accessible | `mascot.png` (149,896 bytes) to `*://*.youtube.com/*` (`manifest.json:40-47`) |
| CSP | `script-src 'self'; object-src 'self'; font-src 'self'` (`manifest.json:48-50`) |
| Hosts contacted by code | None. grep for fetch/XMLHttp/http in JS finds only link hrefs: lovespark.love, ko-fi.com (user-click anchors, `lib/lovespark-footer.js:10,13`, `settings.html:52-53`) and a `mailto:` |
| Data sent | Nothing |
| eval / new Function / remote code | None found (grep) |
| Storage | `storage.local` only, 17 keys (16 settings + `theme`); far below quota |
| Shared-lib hashes (12-char) | lovespark-base.css 3c756e4fc8ad, lovespark-theme.js a139cc974294, lovespark-tokens.css a5246e1b5024: all three match the fleet values |
| API style | `browser.*` with bundled polyfill in content.js/popup.js/settings.js; `lib/lovespark-theme.js`, `-stats`, `-badge`, `-lifecycle` use `chrome.*` (unused or dead, see P2-4) |
| Name (resolved) | "Anti Brainrot for YouTube — Block Shorts & Feed" = 47 chars (Python len) |
| Description (resolved) | "Block YouTube Shorts, recommendations & the algorithmic feed. A focus tool that stops the doomscroll and reclaims your attention." = 129 chars (limit 132) |
| Locales | 55 `_locales/*` dirs; all 55 `messages.json` files have the identical md5 8a9ff2efd48bed551f9276a718cb3249 (English) |
| Theme selector | Dropdown, header says "Change Theme" (`popup.html:24`), trigger `aria-label="Change theme"` (`popup.html:20`); not a cycling button |
| Mascot | Present with alt "Sparky — LoveSpark mascot" (`popup.html:16`, `settings.html:15`) |
| Timers / observers | content.js: one `setTimeout` chain (autoplay) and one self-disconnecting `MutationObserver` (`content.js:139-145`). No setInterval, no scroll/mousemove listeners, no storage writes from the content script |

## P0 (broken or policy risk)

None confirmed statically.

## P1 (user-visible or performance)

### P1-1 Shorts blocking is English-only and misses current Shorts surfaces
`styles.css:29-36`:
```
body:not(.ab-show-shorts) ytd-guide-entry-renderer:has([title="Shorts"]),
body:not(.ab-show-shorts) ytd-mini-guide-entry-renderer:has([aria-label="Shorts"]),
body:not(.ab-show-shorts) a[href="/shorts"],
body:not(.ab-show-shorts) yt-tab-shape:has([tab-title="Shorts"]) {
```
Why: matches on the English label means a YouTube UI set to another language keeps the Shorts nav entry (the store lists 55 locales). `a[href="/shorts"]` is an exact match, so `a[href^="/shorts/"]` links (video links in search results, channel pages, new `yt-lockup-view-model` / `ytm-shorts-lockup-view-model` cards) are not hidden. Nothing blocks the `/shorts/<id>` player page itself, and the product promise is "Block Shorts".
Fix: use language-independent hooks (`a[title="Shorts"]` is still text; prefer `a[href^="/shorts"]` on guide entries via `:has(a[href^="/shorts"])`, plus `ytm-shorts-lockup-view-model`, `grid-shelf-view-model:has(a[href^="/shorts/"])`, `ytd-video-renderer:has(a[href^="/shorts/"])`). Add a document_start redirect from `/shorts/<id>` to `/watch?v=<id>` when hideShorts is on.
NEEDS-RUN: on youtube.com home, search "cats", a channel Home tab, and with YouTube language set to Deutsch; confirm no Shorts shelf, no sidebar Shorts entry, and open `/shorts/<id>` directly.

### P1-2 Content script runs on every `*.youtube.com` subdomain; generic IDs may hide Studio/Music/other UI
`manifest.json:15` `"*://*.youtube.com/*"` covers studio., music., m., kids-adjacent subdomains. `styles.css:52` `body:not(.ab-show-comments) #comments`, `:13` `#related`, `:14` `#secondary`, `:108` `#playlist`, `:67` `#chat`, `:90` `#owner` are bare IDs not scoped to `ytd-watch-flexy`.
Why: could blank parts of YouTube Studio (comments manager, `#secondary`) or Music; also loads 18 KB in places the extension has no purpose.
Fix: restrict matches to `*://www.youtube.com/*` and `*://m.youtube.com/*` (or add `exclude_matches` for studio/music) and scope IDs under `ytd-watch-flexy`.
NEEDS-RUN: open studio.youtube.com (Comments tab, Content tab) and music.youtube.com with the extension on; compare against it off.

### P1-3 Autoplay disable: up to 3 overlapping 5-second polling chains per navigation, and it flips an account-level setting
`content.js:115-117` registers `yt-navigate-finish`, `yt-page-data-updated` and `popstate`, all calling `onNavigate` (`content.js:101-104`) which calls `disableAutoplay()`:
```
    if (++attempts < maxAttempts) {
      setTimeout(tryDisable, 300);
```
(`content.js:81-82`, maxAttempts 17 at `:73`). Each trigger starts its own chain; on non-watch pages the toggle never exists so every chain runs the full ~5 s, and if the toggle is already `aria-checked="false"` the code also keeps polling (it only stops after a click). Each tick is a `document.querySelector`.
Also: clicking the toggle changes YouTube's persisted autoplay preference. Turning the extension off later does not restore it, and the toggle is `display:none` while hidden (`styles.css:116-119`).
Fix: one chain at a time (store a timer id, clear on re-entry), stop immediately if `aria-checked==='false'` or page is not `/watch`, drop `popstate` and `yt-page-data-updated`, or use a one-shot MutationObserver on the player with disconnect. Document the persistent side effect or restore on disable.
NEEDS-RUN: DevTools Performance recording across 5 SPA navigations; check how many `tryDisable` timers are live. Check youtube.com/account settings autoplay value after turning the extension off.

### P1-4 Hiding the sidebar also hides live chat and anything inside `#secondary`, ignoring the live-chat toggle
`styles.css:13-16` hides `#secondary` and `#secondary-inner`; live chat renders inside the secondary column on watch pages. With hideSidebar=true and hideLiveChat=false the user may still get no chat.
Fix: hide `ytd-watch-next-secondary-results-renderer` and `#related` only, not the whole column, or add `:has(#chat)` exceptions.
NEEDS-RUN: open a live stream with Sidebar hidden and Live Chat shown.

### P1-5 Hide-by-default flashes/blanks until storage resolves, including when the master toggle is OFF
`content.js:131` `loadSettings();` is async; until it resolves, no `ab-show-*` class exists so every `body:not(.ab-show-x)` rule (`styles.css`) hides its target. With the extension disabled or with features switched to "show", the user sees the element hidden and then popped in on each full page load (hard loads, not SPA).
Fix: keep as-is for users with defaults but cache the last applied class list in `localStorage`/`sessionStorage` (sync read at document_start) and apply it before the async result; or gate on a `html.ab-ready` class.
NEEDS-RUN: set masterToggle off, hard-reload a watch page with Performance recording/throttled CPU 6x; observe flicker of comments/sidebar.

### P1-6 Toggle keyboard focus ring does not match popup markup, and settings page has none
`lib/lovespark-base.css:100` targets `.toggle-wrap input:focus-visible + .toggle-track`, but popup markup is `.toggle-switch` / `.slider` (`popup.html:38-40`) and the input is 0x0, opacity 0 (`popup.css:203-207`). Result: no visible focus indicator on any toggle when tabbing. `settings.html:7-9` does not load `lovespark-base.css` at all, so no focus ring there either. WCAG 2.4.7 (the suite claims AA).
Fix: add `.toggle-switch input:focus-visible + .slider { outline: 2px solid var(--ls-pink-accent); }` to popup.css and load base.css (or equivalent) in settings.html.
NEEDS-RUN: tab through popup and settings; confirm no visible ring.

## P2 (cleanup)

### P2-1 Version strings disagree
`manifest.json:4` 1.0.43; `content.js:2` "Anti Brainrot v1.0.3"; `styles.css:1` "v1.0.3"; `popup.js:2` "v1.0.12"; `CHANGELOG.md:3` top entry 1.0.13; `README.md` has no version. BUGS_AND_ITERATIONS.md headers are malformed (`## : |2026-03-05|||fix: ...`, lines 1-15) and the entries have placeholder "Problem" text.
Fix: single source (manifest) and delete hard-coded version comments; regenerate changelog.

### P2-2 Defaults duplicated in three files
`content.js:11-28`, `popup.js:47-64`, `settings.js:3-21` (the last adds `theme`), plus FEATURE_IDS (`popup.js:38-43`) and FEATURE_CLASSES (`content.js:30-46`). Adding a setting needs 4 edits and drift is easy.
Fix: one `defaults.js` loaded by content script, popup and settings.

### P2-3 Settings page: footer rendered twice, no theme, unguarded
`settings.html:50-55` already has about links, and `settings.js:42` appends `LoveSparkFooter.render()` (`document.body.insertAdjacentHTML('beforeend', LoveSparkFooter.render());`) at top level, so Suite / Ko-fi / Report a Bug links appear twice. Settings never applies the saved theme (settings.js has no theme code; settings.html loads neither base.css nor theme), so a user on Dark theme sees pink settings. The reset button has no `.catch` (`settings.js:36-38`) and resets `theme` too.
NEEDS-RUN: open the options tab; confirm duplicate footer and theme mismatch.

### P2-4 Dead or unused code shipped in the package
- `popup.html:234` loads `lib/lovespark-theme.js`, but `LoveSparkTheme.init()` is never called (grep); `popup.js:6-36` re-implements the same dropdown. Remove one.
- Never referenced by any HTML or the manifest: `lib/lovespark-badge.js`, `lovespark-lifecycle.js`, `lovespark-popup.js`, `lovespark-stats.js` (no background script exists). `lib/lovespark-tokens.css` is only pulled via `@import` in base.css (`lib/lovespark-base.css:5`), which the settings page does not load.
- `screenshots/` (31 KB), README/CHANGELOG/BUGS/PRIVACY/LICENSE sit in the folder; whether they end up in the store zip depends on the build step (`.gitignore` only excludes `*.zip`). NEEDS-CHECK: `unzip -l` the CWS zip.

### P2-5 55 identical locale files
All `_locales/*/messages.json` share one md5 (English text), 54 of them duplicating `en` at 264 bytes each. Chrome Web Store then shows the extension as supporting 55 languages though the popup/settings are English-only hard-coded strings (`popup.html`, `settings.html` contain no `__MSG_`/`data-i18n`).
Fix: either delete non-English dirs (keep `en`) or translate and wire i18n.

### P2-6 Fonts and mascot weight
`lib/fonts` is 1108 KB in 51 files; popup/settings CSS only reference `'DM Mono'` (`popup.css` via `--ls-font-body`), `'Press Start 2P'` (`lib/lovespark-tokens.css:44`) and `'Lora'` (beige theme, `:108`). DM Mono + Press Start files total 51,548 bytes (`cat | wc -c`); Lora ~200 KB; the rest (Comfortaa, Lexend, Playfair, Rajdhani, Atkinson, Orbitron) are not referenced by any popup/settings/theme rule (grep of `font-family`). `mascot.png` is 149,896 bytes displayed at 60 px (`settings.html:15`).
Fix: prune unused families and downscale mascot to <=256 px (~15 KB). Does not affect per-page cost (not injected into tabs), only package size.

### P2-7 `mascot.png` web-accessible with no consumer
`manifest.json:40-47` exposes it to YouTube pages, but `grep -n mascot content.js` is empty and `styles.css` has no `url(`. Exposure lets any YouTube-page script probe `chrome-extension://<id>/mascot.png` to detect the extension. Fix: delete the `web_accessible_resources` block.

### P2-8 Polyfill cost on every tab
`lib/browser-polyfill.min.js` (10,113 bytes) is parsed in every YouTube tab only to use `browser.storage.local.get().then` (`content.js:92`) and `storage.onChanged` (`content.js:120`). MV3 `chrome.storage.local.get` returns a Promise, so a one-line `const api = globalThis.browser ?? chrome` drops 55% of injected JS. Note: the older repo memory says do not switch to `chrome.*` for the v2 repo; this shim keeps `browser.*` where it exists.

### P2-9 `storage.onChanged` reloads on any key
`content.js:120-124` reruns `loadSettings()` (a full storage read + applySettings + autoplay chain) even when only `theme` changed. Fix: check `changes` keys against DEFAULT_SETTINGS and apply from `changes[k].newValue` without a re-read.

### P2-10 Redundant navigation hooks
`content.js:115-117` three listeners all call `applySettings()` which toggles 15 classes each time; `yt-navigate-finish` alone suffices (body classes persist across SPA nav). `popstate` and `yt-page-data-updated` multiply the autoplay chains (see P1-3).

### P2-11 Popup layout rules and misc
- Settings gear is in the same header row as the theme dropdown (`popup.html:18-32`, `.header-right`), contrary to the layout rule (gear in footer or separate row).
- Trigger label is "Change theme" (`popup.html:20` aria-label) vs rule "Change Theme"; menu is a div of buttons with no `aria-expanded`/`aria-haspopup` and no Escape handler (`popup.js:22-31`).
- `lib/lovespark-footer.js:16` and `settings.html:54` use `mailto:...?subject=Bug Report` with an unencoded space (and an em dash in settings); use `%20`.
- `manifest.json:56-61` `data_collection_permissions` uses `"required": false`; Mozilla's schema expects an array (`"required": ["none"]`). [unverified] NEEDS-RUN: `npx web-ext lint` on the Firefox build.
- Heavy `:has()` use: `grep -c ":has("` styles.css = 5 (`:30,32,33,36,43`). Under `body:not()` prefixes they re-evaluate on DOM mutation on the heaviest YouTube pages. NEEDS-RUN: DevTools Performance "Recalculate style" with and without the extension on the home feed at 6x CPU throttle.
- Context invalidation: after extension update, the orphaned content script's `browser.storage.onChanged` / `loadSettings` throw "Extension context invalidated" on open tabs (`content.js:92,120`); NEEDS-RUN: reload extension with a YouTube tab open and read the console.

## Selector inventory (all YouTube-dependent selectors, for live testing)

styles.css (each prefixed `body:not(.ab-show-<feature>)`):
- Homepage (`:6-8`): `ytd-browse[page-subtype="home"] #contents`, `... ytd-rich-grid-renderer`, `... ytd-two-column-browse-results-renderer #primary`
- Sidebar (`:13-16`): `#related`, `#secondary`, `#secondary-inner`, `ytd-watch-next-secondary-results-renderer`
- Endscreen (`:21-24`): `.ytp-endscreen-content`, `.ytp-ce-covering-overlay`, `.ytp-ce-element-show`, `.ytp-ce-element`
- Shorts (`:29-36`): `ytd-reel-shelf-renderer`, `ytd-rich-section-renderer:has(ytd-reel-shelf-renderer)`, `[is-shorts]`, `ytd-guide-entry-renderer:has([title="Shorts"])`, `ytd-mini-guide-entry-renderer:has([aria-label="Shorts"])`, `a[href="/shorts"]`, `ytd-rich-shelf-renderer[is-shorts]`, `yt-tab-shape:has([tab-title="Shorts"])`
- Mix (`:41-43`): `ytd-radio-renderer`, `ytd-compact-radio-renderer`, `ytd-rich-item-renderer:has(ytd-radio-renderer)`
- Comments (`:51-52`): `ytd-comments#comments`, `#comments`
- Description (`:57-60`): `#description.ytd-watch-metadata`, `ytd-text-inline-expander` (also used in comment bodies and elsewhere), `ytd-structured-description-content-renderer`, `#description-inline-expander`
- Live chat (`:65-67`): `ytd-live-chat-frame`, `#chat-container`, `#chat`
- Merch (`:72-74`): `ytd-merch-shelf-renderer`, `ytd-ticket-shelf-renderer`, `ytd-offer-module-renderer`
- Video buttons (`:82-84`): `#top-level-buttons-computed`, `ytd-menu-renderer.ytd-watch-metadata`, `ytd-segmented-like-dislike-button-renderer`
- Channel info (`:89-90`): `ytd-video-owner-renderer`, `#owner`
- Notifications (`:95`): `ytd-notification-topbar-button-renderer`
- Cards (`:100-102`): `.ytp-cards-teaser`, `.ytp-cards-button`, `.ytp-cards-button-icon-default`
- Playlist (`:107-108`): `ytd-playlist-panel-renderer`, `#playlist`
- Autoplay toggle (`:116-117`): `.ytp-autonav-toggle-button-container`, `.ytp-autonav-toggle-button`

content.js:
- `document.querySelector('.ytp-autonav-toggle-button')` and `aria-checked === 'true'` (`:76-77`)
- Events: `yt-navigate-finish` (`:115`), `yt-page-data-updated` (`:116`)

NEEDS-RUN for the whole list: on youtube.com (home, watch, live, search, channel) run `document.querySelectorAll('<selector without the body:not prefix>').length` for each and flag zeros; compare with the toggle's visible effect. Likely stale or fragile candidates: `.ytp-autonav-toggle-button` (autoplay UI is being reworked), `ytd-structured-description-content-renderer`, `ytd-merch-shelf-renderer`, `ytd-segmented-like-dislike-button-renderer` (replaced by view-model buttons on newer layouts), `#top-level-buttons-computed`, `ytd-rich-section-renderer:has(ytd-reel-shelf-renderer)` (Shorts shelves are moving to `grid-shelf-view-model`). All [unverified] until run.

## Top 3 upgrades

1. Rework Shorts blocking: language-independent selectors, `/shorts/` link and lockup coverage, and a `/shorts/<id>` redirect (P1-1), with a live selector smoke test run from DevTools against the inventory above.
2. Narrow the match to `www.youtube.com`/`m.youtube.com`, scope bare IDs under `ytd-watch-flexy`, drop the unused web-accessible mascot, and cut injected JS from 10 KB polyfill via a `browser ?? chrome` shim (P1-2, P2-7, P2-8).
3. Fix the autoplay poller (single chain, watch pages only, stop when already off) and cache applied classes to remove the hide/show flash (P1-3, P1-5); then clean the package (dead lib files, 54 duplicate locales, unused fonts, oversized mascot: P2-4/5/6).
