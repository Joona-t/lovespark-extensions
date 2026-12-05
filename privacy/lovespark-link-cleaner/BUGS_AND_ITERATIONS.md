# Bugs & Iterations

## 2026-12-05: 1.0.10, the pause switch shows what is saved; strict gate

**Problem:** `ls-check --strict` failed SEC-SENDMSG on the `sendMsg()` helper and A11Y-KI004 on `.status-icon.paused` (opacity 0.4). Both callers of the helper ignored failure: the pause switch kept a state the worker had not saved, and the popup's start-up read had no fallback (an unhandled rejection left the counters at 0).
**Root cause:** `sendMsg()` returned the raw promise, and `background.js` reports a failed handler as `{ error: true }`, which no caller checked.
**Fix:** `sendMsg()` turns a rejection or an `{ error }` answer into a thrown error. The switch handler puts the switch and the status text back on failure; `init()` falls back to reading the same keys from `chrome.storage.local` (today's count may then predate the daily reset). `.status-icon.paused` keeps its look with a waiver: the element is an `aria-hidden` emoji (the pause symbol), not text; the "Paused" status text beside it keeps full contrast.
**Also:** `LICENSE` had the name misspelled ("Tyrinoksa"); corrected to Joona Tyrninoksa.
**Verified (headless Chromium):** `ls-check --strict` 2 fail -> 0 (38 pass). Toggle probe (worker `sendMessage` made to reject): 1.0.9 DEFECT (switch stayed on the unsaved state, unhandled rejection), 1.0.10 OK; the saved switch still stays. `probe_oct_c.py lc lc-ui` 11 OK (incl. lc-reused-link, lc-no-tug-of-war), `probes.py link-cleaner` OK, sweep clean, `contrast.py` 21 -> 21 (nothing measured changed: the icon is not text).
**Files:** `popup.js`, `popup.css`, `LICENSE`, `manifest.json` (1.0.9 -> 1.0.10).

## 2026-12-05: 1.0.9, a link that gets a new address is cleaned again

**Problem:** A page that reuses one `<a>` and gives it a new address (single-page feeds, carousels, "next article" cards) kept the tracking parameters of the new address in the link. Copying the link gave the dirty address; only a click was still cleaned, by the network rule.
**Root cause:** `cleanLink()` marked a link with a plain flag (`data-lovespark-cleaned="true"`) and returned early on it, and the observer watched added nodes only (`childList`), never a changed `href`. Open pull request 7 (2026-10-24) had a fix and was never merged.
**Fix:** the marker holds the address the link was checked at, so a different address is checked again; the observer also watches `href` (`attributeFilter: ['href']`), through the same 100 ms queue as added nodes. `cleanAllLinks()` (start, and switching cleaning back on) looks at every link, not only unmarked ones. Added here, not in the pull request: if a page's own script puts back the very address that was just cleaned, the link is left alone (`lastDirty`), so the page and the extension cannot undo each other for ever.
**Verified:** headless Chromium 149, `tools/fleet-test/probe_oct_c.py lc lc-ui`. On 1.0.8: `lc-reused-link` DEFECT (first address cleaned to `/item1.html?id=1`; after the page changed the link it stayed `/item2.html?utm_source=feed&fbclid=zz&id=2`). On 1.0.9: OK (`/item2.html?id=2`), with the other ten probes OK (200 links inserted one per task still cleaned in 10 passes). `lc-no-tug-of-war`: on a copy of 1.0.9 without the `lastDirty` guard, DEFECT (the address rewritten 50 times in 2.5 s); with it, 2 rewrites and then the link is left alone.
**Files:** `content.js`, `manifest.json` (1.0.8 -> 1.0.9); `tools/fleet-test/probe_oct_c.py`.

## 2026-12-05: 1.0.8, popup accessibility, message rotation, observer debounce, Firefox block

**Problems:**
1. The on/off switch was `display: none` (`.toggle-wrap input`), so keyboard and screen-reader users could not reach it, and it had no name.
2. The rotating message used `setInterval(rotateCuteMsg, 3500)`: it ran while the popup was hidden and ignored `prefers-reduced-motion`.
3. The theme menu (own copy of the dropdown) opened by click only; Enter left focus on the button.
4. `ls-check` failed A11Y-DIALOG and BRAND-LIB-WIRED; theme trigger and footer links were under 32 px.
5. The link observer cleaned on every mutation callback, one pass per inserted node.
6. `browser.runtime.sendMessage` in `flushReport` returned a promise nobody handled.
7. The 1.0.6 Chrome package (and so 1.0.7) had no Firefox `browser_specific_settings` block.
**Fix:**
1. The checkbox stays in the page, transparent and covering the drawn switch (48x32 px target), with `role="switch"` and `aria-label="Clean tracking links"`; the drawn track is `aria-hidden`.
2. A `setTimeout` chain (`scheduleRotation`) that stops on `visibilitychange` when hidden and does not start under reduced motion; the count-up also shows the final number at once under reduced motion.
3/4. `lib/` brought up to the shared library of commit 75c7ca1; `popup.html` loads `lovespark-base.css` and `lovespark-theme.js`, `popup.js` calls `LoveSparkTheme.init()`; `body role="dialog" aria-labelledby="popup-title"` (the visible "LoveSpark Link Cleaner"); trigger 32 px.
5. Added nodes are queued and cleaned together at most every 100 ms (`flushAddedNodes`); the queue is dropped when paused. A link clicked inside that window is still cleaned on navigation by the network rule.
6. `.catch(() => {})` on the promise (the count is best effort).
7. The gecko block restored byte-for-byte from the 1.0.5 source (`link-cleaner@lovespark.suite`, `data_collection_permissions.is_exempt`); the Firefox badge guard from 1.0.6 was already in `background.js`.
Not changed (product calls): the parameter list and an allow-list / per-site toggle.
**Verified:** headless Chromium, `tools/fleet-test/probe_oct_c.py lc-ui`. On 1.0.7: 6 DEFECT (`lc-firefox-manifest`, `lc-theme-keys`, `lc-toggle-named`: display none 0x0 no name, `lc-msg-hidden`, `lc-msg-motion`, `lc-observer-batched`: 200 passes for 200 inserted links). On 1.0.8: 6 OK (switch 48x32 named "Clean tracking links"; 10 passes for 200 links). `probe_oct_c.py lc` (3 probes) and `probes.py link-cleaner` still OK. Sweep: before small 4, after small 0; 0 unnamed, 0 manifest errors, 0 install warnings, 0 runtime errors, 0 console errors. `ls-check`: 34 pass, 0 fail. The sendMessage `.catch` could not be reproduced in a browser (the background always answers), so it has no probe.
**Files:** `popup.html`, `popup.js`, `popup.css`, `content.js`, `manifest.json` (1.0.7 -> 1.0.8), `lib/lovespark-{base.css,footer.css,popup.js,stats.js,theme.js}`, `README.md`.

## 2026-12-05: 1.0.7, address-bar cleaning wiped history.state; page requests rewritten; kept parameters re-encoded

Three defects from the December audit (`docs/store-audit-2026-12/findings/lovespark-link-cleaner.md`) that the 1.0.6 package did not fix.

**BUG-1, history.state lost (finding P1-2)**
- **Problem:** when the address bar held a tracking parameter at load time (for example a single-page app writing its own URL), cleaning it erased the page's `history.state`, which single-page apps use for routing.
- **Root cause:** `content.js` called `history.replaceState(null, '', url)`.
- **Fix:** `history.replaceState(history.state, '', url)`.

**BUG-2, the page's own requests rewritten (finding P1-3)**
- **Problem:** rule 2 of `rules.json` redirected every `xmlhttprequest` and `script` request, removing generic names such as `si`, `pp`, `cpn`, `spm` or `partner_id` from a website's own API and script calls. Those requests are not links anyone shares, and changing them can break sites (the listing claimed it never does).
- **Root cause:** one ruleset rule covered `xmlhttprequest` and `script` as well as navigations.
- **Fix:** rule 2 removed. Rule 1 (`main_frame`, `sub_frame`) still cleans every page and frame load, and the content script still cleans the address bar and links.

**BUG-3, kept parameters re-encoded (finding P2)**
- **Problem:** cleaning a link rewrote the parameters it kept: `q=a%20b` became `q=a+b` and `next=/x/y` became `next=%2Fx%2Fy`, which some servers read differently.
- **Root cause:** `cleanURL` used `URLSearchParams.delete` and `toString()`, which re-serialises the whole query.
- **Fix:** `cleanURL` filters the raw query string piece by piece (each key decoded only for the comparison) and leaves the kept pieces byte for byte.

**Verified:** headless Chromium, `tools/fleet-test/probe_oct_c.py lc`: on the unchanged 1.0.6 package all three print DEFECT (`history.state became None`; `server got /api/echo?page=2`; `/target.html?q=a+b&next=%2Fx%2Fy`), on 1.0.7 all three print OK. `probes.py link-cleaner` still OK (`/blog/next.html`). Sweep: loads, 0 manifest errors, 0 install warnings, 0 runtime errors, 0 console errors.

**Files:** `content.js`, `rules.json`, `manifest.json` (1.0.6 -> 1.0.7), `README.md`, `store-listing.md`.

## 2026-12-05: Brought into the monorepo from the 1.0.6 package

- **What:** `privacy/lovespark-link-cleaner` was created from the 2026-10-02 package `link-cleaner-remove-url-tracking-lovespark-1.0.6-chrome.zip` (never uploaded; the store has 1.0.0). Every shipped file was copied byte for byte (`package_parity.py` reported 128 of 128 files reproduced). Development files (`LICENSE`, `generate_icons.py`, `.gitignore`, this log, the store listing draft) come from the archived 1.0.5 repository `Joona-t/lovespark-link-cleaner`; README and `store-listing.md` were rewritten where 1.0.6 changed behaviour or the old text was not true ("Does not break any websites", "Only two permissions", the old privacy URL).
- **What 1.0.6 changed against 1.0.5 (from the package diff):**
  - relative links: `content.js` resolved `href` against `window.location.origin` instead of `document.baseURI`, so `next.html?utm_source=a` on `/blog/post.html` was rewritten to `/next.html`. Fixed by resolving against `document.baseURI`.
  - badge: `chrome.action.setBadgeTextColor` is guarded, because Firefox lacks it.
  - store name "Link Cleaner - Remove URL Tracking | LoveSpark", new English description, toolbar title.
  - popup: `role="dialog"` with a name, `aria-expanded`/`aria-controls` on the theme button.
  - shared lib re-synced (it matches `infrastructure/lovespark-shared-lib` as committed); `lib/lovespark-tokens.css` added.
  - the Firefox `browser_specific_settings` block is not in the Chrome package (restored in 1.0.8, see above).
- **Verified:** `package_parity.py` exit 0 (128 files, 0 not reproduced) before the 1.0.7 changes; `probes.py link-cleaner`: DEFECT on the 1.0.5 code (`/next.html`), OK on this folder (`/blog/next.html`); sweep of the 1.0.6 bytes: loads, 0 manifest errors, 0 install warnings, 0 runtime errors, 0 console errors.

## Earlier entries (imported unchanged from the old repository's log)

## : |2026-03-05|||Fix theme dropdown: add missing CSS styles for styled dropdown menu

**Problem:** |2026-03-05|||Fix theme dropdown: add missing CSS styles for styled dropdown menu
**Files:** manifest.json,popup.css
**Commit:** 6868987

## : |2026-03-05|||fix: replace broken footer with aesthetic ls-footer

**Problem:** |2026-03-05|||fix: replace broken footer with aesthetic ls-footer
**Files:** lib/lovespark-base.css,lib/lovespark-footer.css,lib/lovespark-footer.js,manifest.json,popup.html
**Commit:** a7e508a

## : |2026-03-05|||fix: theme title text visibility on beige (#4a7c59 earthy green) and slate (#d4714e terracotta)

**Problem:** |2026-03-05|||fix: theme title text visibility on beige (#4a7c59 earthy green) and slate (#d4714e terracotta)
**Files:** manifest.json,popup.css
**Commit:** f54c517
