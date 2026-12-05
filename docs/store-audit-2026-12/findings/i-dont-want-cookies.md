# Audit: privacy/i-dont-want-cookies (store: "Cookie Banner Blocker - LoveSpark", 58 users)

Summary
1. The pause switch and per-site whitelist do not work for hiding: the 735-line stylesheet is injected unconditionally on every page, so only the optional JS layer obeys them.
2. Every page load pays 53,161 bytes of injection, a service-worker round trip, and a MutationObserver that runs 67 selector tests per added node with no debounce; the stats code also double counts the badge and stores a per-domain browsing tally.
3. The repo manifest name ("I Don't Want Cookies") does not match the store name given for this item ("Cookie Banner Blocker - LoveSpark"), the settings page is unthemed with a dead "Dark mode" switch and no mascot, and Google/YouTube consent dialogs are not covered.

## Facts

| Item | Value |
|---|---|
| Version | `manifest.json:4` `"version": "1.0.38"` (BUGS file says the store upload of 1.0.38 was never verified: `BUGS_AND_ITERATIONS.md` "Release state") |
| Folder size | 1,354,565 bytes in tracked files; `du` 1.6M; no `.zipignore`, so the zip is whatever the packaging script includes |
| Fonts / locales | `lib/fonts` 1,108 KB (51 woff2); `_locales` 55 dirs, each 199 bytes |
| Permissions | `storage`, `alarms` (`manifest.json:21-24`); `host_permissions: ["<all_urls>"]` (`:25-27`) |
| Content scripts | CSS `content-styles.css` at `document_start` on `<all_urls>`, top frame only (no `all_frames`); JS `lib/browser-polyfill.min.js` + `content.js` at `document_idle` on `<all_urls>` (`:28-48`) |
| Bytes injected per page (top frame) | 53,161: CSS 31,050 + polyfill 10,113 + content.js 11,998 (`wc -c`) |
| Hosts contacted | None (no `fetch`, `XMLHttpRequest`, `WebSocket` in any non-vendor JS; `grep`). UI links on click: `lovespark.love`, `ko-fi.com/joonat` (`lib/lovespark-footer.js:10-13`) |
| API style | Mixed: content script uses `browser.runtime.sendMessage` (`content.js:142,325`) and `chrome.storage.onChanged` (`content.js:336`); background and popup use `chrome.*` only; polyfill 10,113 bytes injected into every page to support one message |
| Storage | `storage.local` only (no sync quota risk). `domainStats` object grows without cap (`background.js:11,99-108`) |
| Shared-lib shasum (first 12 hex) | `lovespark-base.css` 3c756e4fc8ad; `lovespark-theme.js` a139cc974294; `lovespark-tokens.css` a5246e1b5024 (identical to all five audited extensions; footer.js d8339701ce42) |
| Name (en) | "I Don't Want Cookies", 20 chars |
| Description (en) | "Hides cookie consent banners and GDPR notices automatically. Part of the LoveSpark Suite 💕", 90 chars |
| Block-list source | Hand-written selectors: `content-styles.css` 735 lines, 75 `{` blocks; `content.js` 67 `CONTAINER_SELECTORS` (`:7-71`), 27 `REJECT_SELECTORS` (`:74-103`), 9 `REJECT_TEXT` regexes (`:106-116`). Last commit of `content-styles.css`: 2026-02-19 (`git log`), `content.js` 2026-10-08 |
| Theme selector | Dropdown with "Change Theme" header in popup only (`popup.html:20-31`); trigger has no `aria-haspopup`/`aria-expanded`/label (`popup.html:20`); settings has no dropdown |
| Mascot | Popup yes: `popup.html:17` `alt="Sparky — LoveSpark mascot"`; settings.html: no `<img>` (grep `mascot` returns none) |

## P0 (broken or policy risk)

### P0-1 Pause and whitelist cannot un-hide banners (CSS is unconditional)
`manifest.json:33-36` injects `content-styles.css` on every URL at `document_start`; the sheet has no gating selector (`grep "html\[" content-styles.css` returns nothing) and its rules are plain `display: none !important`, e.g. `content-styles.css:13-19`
```
#CybotCookiebotDialog, ... div[id^="CybotCookiebot"] { display: none !important; }
```
`content.js:148` `if (!settings.isEnabled || settings.whitelisted) return;` only skips the JS hide; the CSS still hides. So "Paused" (`popup.js:105`) and "✓ Allowed" (`popup.js:113`) change the label but not the page. A user who needs a banner (to sign in to a consent-gated site or to manage cookie choices) cannot get it back except by disabling the extension in `chrome://extensions`. This is also a trust issue for a blocker listing "per-site allow".
Fix: have the background (or the content script before first paint) register the stylesheet with `chrome.scripting.registerContentScripts`/`insertCSS` and remove it per tab/site; or gate every rule with `html:not([data-idwc-off]) ` and set the attribute from the content script (needs the flag before first paint: read `storage.local` directly in a `document_start` JS content script, 1 storage read, no SW wake).
NEEDS-RUN: load unpacked, visit a page containing `<div id="onetrust-consent-sdk">` (the fixture `tests/scroll-lock-fixture.html` has one), add the domain to the whitelist, reload, check the element is still `display:none`.

### P0-2 Claim in manifest contradicts what is stored
`manifest.json:60-63`
```
"data_collection_permissions": { "is_exempt": true, "justification": "This extension does not collect, transmit, or store any user data." }
```
but `background.js:99-108` stores a per-hostname count of every site where a banner was hidden:
```
stats[msg.domain] = (stats[msg.domain] || 0) + msg.count;
...
domainStats: stats,
```
and `settings.js:59-62` shows the top 10. It is local-only and never sent, but it is a browsing-history proxy kept without an opt-in, and the manifest says nothing is stored. Fix: remove `domainStats` (the settings table is the only reader), or make it opt-in, cap it (e.g. 50 entries) and correct the justification text.

## P1 (user-visible or performance)

### P1-1 Per-page cost: 53 KB injected, a SW message on every load, and a polyfill for one call
Bytes: see Facts. `content.js:142` `settings = await browser.runtime.sendMessage({ type: 'CHECK_SITE', domain: hostname });` fires on every top-frame load and wakes the service worker each time (the handler `background.js:88-96` only reads three storage keys the content script could read itself with one `chrome.storage.local.get`). That removes the need for the 10,113-byte polyfill in every page.
Fix: read `isEnabled`, `whitelistedDomains`, `autoDecline` directly in the content script; drop `lib/browser-polyfill.min.js` from `content_scripts`; use `chrome.*` throughout.

### P1-2 MutationObserver does 67 selector tests per added node, no debounce
`content.js:228-238`
```
observer = new MutationObserver((mutations) => { for (const m of mutations) { for (const node of m.addedNodes) { ... checkNode(node); } } restoreConsentScrolling(); });
observer.observe(document.body, { childList: true, subtree: true });
```
`checkNode` (`:245-266`) runs `el.matches(sel)` and `el.querySelectorAll(sel)` for each of the 67 selectors for every added element, synchronously, so a large React/Vue render costs 67 subtree scans per node. The observer is never disconnected after a banner is found, so it runs for the page's whole life. `restoreConsentScrolling` also calls `getComputedStyle` over all dialogs (`:185-191`) on each batch during the 5-second window.
Fix: build one combined selector string once (`CONTAINER_SELECTORS.join(',')`), test `el.matches(combined) || el.querySelector(combined)` once per node, batch nodes in a `requestIdleCallback`/`setTimeout(…, 100)` queue, and disconnect after N seconds or after the first hit when `autoDecline` is off. Since CSS already hides these, the observer is only needed for the scroll-lock cleanup and auto-decline.
NEEDS-RUN: Performance recording on a heavy page (e.g. a news home page) with and without the extension on a 6x CPU throttle; compare "Recalculate Style"/script time in the observer callback.

### P1-3 Hidden elements are never rejected: autoDecline is off by default and unsafe when on
`background.js:9` `autoDecline: false`. With it off the extension only hides the dialog; the CMP never receives a choice, so sites that gate content on a stored consent decision re-show the dialog, and the "hidden" popup still holds focus traps in some CMPs [unverified].
With it on, `content.js:281-305` clicks the first match of broad selectors anywhere in the document, e.g. `'[aria-label*="deny" i]'` (`:99`), `'[data-action="decline"]'` (`:83`), and any button whose text matches `/no[,\s]+thanks/i` (`:111`) or `/only\s*(strictly\s*)?necessary/i` (`:112`):
```
const buttons = document.querySelectorAll('button, [role="button"], a[class*="consent" i], a[class*="cookie" i]');
...
if (pat.test(text)) { btn.click(); return; }
```
This runs after any banner is found and is not scoped to the banner's container (`nearEl` is passed but unused, `:276`). A "No thanks" on a newsletter, upsell or "delete" confirm elsewhere in the page can be clicked. `.didomi-components-button--secondary` (`:90`) and `.ch2-btn-secondary` (`:95`) are "secondary" buttons, which in several CMP configurations are "Customize", not "Reject" [unverified].
Fix: scope button search to `nearEl` and its CMP root; require both a CMP-specific container and the reject selector; remove the generic `aria-label*=` and global text fallback or limit it to visible buttons inside the matched container.
NEEDS-RUN: fixture page with a banner plus an unrelated "No thanks" button elsewhere; enable auto-decline; see which is clicked.

### P1-4 Badge text double counts
`background.js:98-111` writes the new totals first (`bannersHiddenToday: newToday`), then `queueBadge(msg.count)` → `flushBadge` (`:70-76`):
```
const { bannersHiddenToday } = await chrome.storage.local.get('bannersHiddenToday');
const newVal = (bannersHiddenToday || 0) + badgeQueue;
```
`bannersHiddenToday` already includes `msg.count`, so the badge shows today + count (over by one report per flush). The badge is also not restored after service-worker restart or browser start (`onStartup` `:36-39` only sets the colour), so it is blank until the next banner.
Fix: set the badge from the stored total (`setBadgeText(String(newToday))`) in the same handler and in `onStartup`/`onInstalled`.
NEEDS-RUN: open the fixture twice; compare the badge number to the popup's "today".

### P1-5 Stats updates race and rewrite the whole per-domain object on every report
`background.js:98-108` is a read-modify-write of `domainStats` per message; two tabs reporting at once lose updates, and each write rewrites the full object (unbounded keys, hostnames of every visited site where a banner was hidden). Fix: drop `domainStats` (see P0-2) and serialise writes through a promise chain.

### P1-6 Coverage gaps for the biggest consent dialogs
`grep -c` over `content-styles.css` and `content.js` for `consent-bump`, `L2AGLb`, `ytd-consent` returns 0. Google Search/Maps, YouTube and `consent.google.com` banners are therefore untouched; the `<all_urls>` content script runs there but no selector matches. `content-styles.css:726` hides `.css-1w7d72r` (an obfuscated generated class, comment: "class changes but commonly this"), which can match unrelated elements on any site using that Emotion hash and is probably stale.
Fix: add Google/YouTube/Meta/Amazon CMP selectors; remove hashed class names; add a tiny regression page per CMP (the repo has one fixture, `tests/scroll-lock-fixture.html`).

### P1-7 Over-broad selectors may hide real content
`content-styles.css:531` `[data-gdpr],` (any element with that attribute), `:532` `div[data-nosnippet][aria-modal="true"]`, `:528` `[data-privacy-notice]`, `:624` `.cookie-banner`, `:298` `.cc-window`, `:709` `.XPromoBottomBar` (Reddit app promo, not consent), `:713` `[data-testid="BottomBar"][role="dialog"]` (X.com login bar). These match on every site because the sheet is global.
Fix: scope generic selectors to elements containing consent words or limit to `position: fixed|sticky` through a JS pass; remove non-consent entries.
NEEDS-RUN: spot check on 10 popular sites for missing content.

### P1-8 Name and metadata do not match the store
Repo `_locales/en/messages.json` name is "I Don't Want Cookies"; the item in the store is "Cookie Banner Blocker - LoveSpark". Chrome shows the manifest name, so the live version is either not 1.0.38 or the store was edited. `BUGS_AND_ITERATIONS.md` says the 1.0.38 dashboard upload "remains unverified". The old name also closely echoes the well-known "I don't care about cookies" extension [unverified trademark exposure].
Fix: confirm the live version in the dashboard, then align `extName` with the store name before the next release.

## P2 (cleanup)

- `settings.html` has no `<img>` mascot, no theme dropdown, and neither `lovespark-base.css` nor the theme script is loaded; `settings.js` never reads `theme`. The "Dark mode" toggle (`settings.html:102-106`) writes `darkMode` (`settings.js:54-56`, `background.js:161-164`) which nothing applies to the settings page; the popup only reads it when no `theme` is stored (`popup.js:30-31`). Two parallel dark mechanisms; fix by deleting `darkMode` and adding the shared theme dropdown to settings.
- `popup.js:84` `setInterval(pollStats, 2000)` sends a SW message every 2 s while the popup is open (adblock uses `storage.onChanged` instead); `settings.js:207-213` does the same every 5 s. `popup.js:83` rotates messages every 3.5 s with no reduced-motion check.
- `settings.js:200-204` `escHtml` is dead code (never called).
- Whitelist inputs are not validated: `settings.js:152-164`, `background.js:130-148` accept any string; `SET_WHITELIST` stores `msg.domains` as given (`:146`).
- `background.js:44` hourly `dailyReset` alarm wakes the SW 24 times a day; the date can be reconciled lazily in `HIDDEN`/`GET_STATS`. `alarms` is then unnecessary. Also `todayStr` uses UTC (`:14-16`), so "today" rolls over at UTC midnight.
- `host_permissions: <all_urls>` is redundant for the content scripts and only serves `tabs.query` URL reads in the popup (`popup.js:65`); `activeTab` would cover that. The install warning would remain because of `content_scripts` matches.
- Icons: only 48 and 128 declared (`manifest.json:6-9,12-15`); no 16 px toolbar icon.
- `lib/lovespark-badge.js`, `-stats.js`, `-lifecycle.js`, `-popup.js`, `-theme.js` and `-tokens.css`/`-base.css` are copied into `lib/` but not loaded by `popup.html` (it loads only footer.js); about 8 KB of dead JS plus the fonts CSS (21,382 bytes) and 51 font files shipped.
- 55 locale files identical to English (same pattern as adblock; python compare); `mascot.png` 149,896 bytes shown at 32x32.
- `content.js:128-130` comment says "max 1 update/second", but it is a trailing 1 s debounce (`:319`).
- CSS file header says "300+ selectors" while the sheet has 75 rule blocks (`grep -o "{"`), but each block has several selectors.

## Security and privacy review
- No `innerHTML` with page data; `popup.js:188` inserts the static footer string. No `eval`/`new Function`. No network. The content script clicks page-controlled buttons only when `autoDecline` is on (P1-3). Messages from content scripts to the background carry the hostname (`content.js:326-328`) and the background never validates `sender` or the shape of `msg.domain` (`background.js:85-111`); any page cannot send these (extension messaging), so risk is low.
- Mixed `browser`/`chrome` use in a content script (`content.js:142,336`) works only because the polyfill is loaded first.

## Top 3 upgrades
1. Make the sheet respect pause/whitelist and cut per-page cost: read settings directly in the content script, gate or dynamically register the CSS, drop the polyfill, replace the per-node observer with one combined selector and a single idle-time pass.
2. Fix correctness: badge double count, remove `domainStats`, scope auto-decline to the banner's own container (and consider default-on rejection only inside known CMP containers).
3. Refresh and test the selector list: add Google/YouTube/Meta/Amazon CMPs, remove hashed and over-broad selectors, add one fixture per CMP and a monthly check against a current open-source list (for example the EasyList "Cookie" lists or "I don't care about cookies" rules [unverified licence fit]).
