# Bugs & Iterations

## : |2026-03-05|||fix: theme title text visibility on beige (#4a7c59 earthy green) and slate (#d4714e terracotta)

**Problem:** |2026-03-05|||fix: theme title text visibility on beige (#4a7c59 earthy green) and slate (#d4714e terracotta)
**Files:** manifest.json,popup.css,settings.css
**Commit:** 12f7f88

## : |2026-03-05|||Fix theme dropdown: add missing CSS styles for styled dropdown menu

**Problem:** |2026-03-05|||Fix theme dropdown: add missing CSS styles for styled dropdown menu
**Files:** manifest.json,popup.css
**Commit:** b309a52

## : |2026-03-05|||fix: replace broken footer with aesthetic ls-footer

**Problem:** |2026-03-05|||fix: replace broken footer with aesthetic ls-footer
**Files:** lib/lovespark-base.css,lib/lovespark-footer.css,lib/lovespark-footer.js,manifest.json,popup.html
**Commit:** e078155

<!-- Format:
## YYYY-MM-DD: Short Title

**Problem:** What went wrong or needed changing
**Root cause:** Why it happened
**Fix:** What was done to resolve it
-->


## 2026-03-28: Fleet-wide automation regression — broken CSS variables + missing footers

**Problem:** A post-swarm-audit automation run injected `lovespark-tokens.css` and `lovespark-base.css` into popup.html, and replaced `--ls-pink-accent` with undefined `--ls-btn-bg` in popup.css. This broke toggle colors (rendered transparent) and changed disabled opacity from 0.4 to 0.9. Footer buttons were also missing from 26 extensions.
**Root cause:** Batch automation (`sync-shared-lib.sh` or swarm pass) overwrote extension CSS without validating variable definitions. The `--ls-btn-bg` variable was never defined in any CSS file.
**Fix:** Reverted all 76 git repos to last committed state. Fixed 3 extensions (cookie-nuke, breathe, planner) that had the bug baked into commits. Added footer buttons (LoveSpark Suite, Ko-fi, Report a Bug) to all 26 missing extensions. Updated shared lib footer to make LoveSpark Suite a proper link to lovespark.love. Deployed `guard-fleet-sync.sh` — 4-gate pre-sync validator that blocks automations introducing undefined CSS variables.
**Files:** popup.css, popup.html, lib/lovespark-footer.js, lib/lovespark-footer.css
**Commit:** fleet-wide fix, multiple commits

## 2026-09-24: Hidden cookie banner leaves article scroll locked

**Problem:** The user reported that some news pages stop scrolling after this extension handles the cookie banner. A local browser fixture reproduced the failure: the OneTrust-shaped banner was hidden, but scrolling remained at `scrollY=0`.

**Confirmed root cause:** The extension's early CSS and content script hide the consent element without undoing a later `overflow-y: hidden !important` written inline on `<body>` or `<html>` by the consent manager. The existing class-specific stylesheet override cannot beat an inline important declaration. This diagnosis is confirmed for the DOM fixture; the user did not provide an affected news URL, so no specific publisher implementation is claimed.

**Fix:** Once the content script has hidden a known consent element, it removes inline hidden overflow and fixed-position locks from `<html>` or `<body>`, watches later root style changes for five seconds, and leaves visible non-consent dialogs alone. Once a consent element is removed, it clears any remaining lock once and stops attributing later locks to consent. Removing the CMP's inline property lets later site modal styles work normally; the short window avoids touching unrelated dialogs opened later on the page.

**Verification:** In the browser fixture, the unfixed script kept `scrollY=0` with the banner hidden. The updated script was exercised against body, HTML-root, and fixed-position locks; a separate modal kept scrolling blocked while open and scrolling resumed after close. Auto-decline clicked Reject all once, removed the banner, and allowed scrolling. A root lock with no consent element remained untouched. `node --check content.js` and `git diff --check` passed. This fixture does not establish behavior on a named live news site or an installed-store version.

**Files:** `content.js`, `manifest.json`, `tests/scroll-lock-fixture.html`.

**Release state:** Version `1.0.38` was packaged and the code pushed to `Joona-t/I-Dont-Want-Cookies` `main` on 2026-09-24. The Chrome Web Store dashboard upload and submit-for-review steps remain unverified because browser automation refused the extension gallery and the in-app browser was not signed in.

## 2026-12-05: Source of the live 1.0.39 brought into git

**Problem:** The package live on the Chrome Web Store, "Cookie Banner Blocker - LoveSpark" 1.0.39, was built on 2026-10-02 outside git and uploaded. This folder still held 1.0.38 under the old name "I Don't Want Cookies". Packaging the folder would have undone the live fixes and put the old name back on the store.
**Root cause:** The 2026-10-02 build edited a copy of the source (taken from the 1.0.38 `main` tree, commit b7d7506 in this repo's history) and its edits never came back into a repository.
**Fix:** Every file of `cookie-banner-blocker-lovespark-1.0.39-chrome.zip` copied in with identical bytes (21 files: 19 changed, 2 new). `manifest.json` is the package's, byte for byte (version 1.0.39, no Firefox `browser_specific_settings` block: the October build kept the Firefox manifest separately). Deleted `lib/lovespark-tokens.css`: it is not in the package and nothing in the package references it (the package's `lib/lovespark-base.css` carries its tokens inline).

What the October build changed (read from the diffs against 1.0.38):
1. Pause and per-site allow now really un-hide banners. `content-styles.css` is gated: every rule is `html[data-idwc-active] :is(...)` and never matches `html`, `body` or `main`; `content.js` sets `data-idwc-active` only after settings load and the site is enabled and not allowed, and removes it (and restores the inline `display` it set on each element) when the extension is paused or the site allowed. If settings cannot be read the content script now fails open (banners stay visible) instead of hiding.
2. Scroll-lock recovery moved into a new shared `consent-scroll.js` (`LoveSparkConsentScroll`): it unlocks `html`/`body` overflow or `position: fixed` only while a recognised consent element is hidden and no other visible dialog is open, records the prior inline values and restores them on stop. It replaces the 1.0.38 inline `restoreConsentScrolling`/`rootObserver` code. New `consent-selectors.js` (`LoveSparkCookieSelectors`) carries the stylesheet's selector groups for the JS pass; the manifest loads both before `content.js`.
3. Badge double count fixed: `background.js` sets the badge from the stored `bannersHiddenToday` total in the same handler instead of adding a queued count to an already-updated total.
4. Popup init crash fixed (`popup.js`: the missing `settings-btn` is filtered out before adding listeners). Popup body gets `role="dialog"` and a label; the theme trigger gets `aria-expanded`/`aria-controls`.
5. Contrast and motion: popup accent colours darkened (`--ls-pink-accent` #AA2351, `--ls-pink-deep` #992048, `--ls-text-muted` #71314D); `:focus-visible` outline added to popup and settings; the reduced-motion block's `\!important` (invalid CSS, ignored by browsers) corrected to `!important` in `popup.css` and `settings.css`.
6. Name and listing: "Cookie Banner Blocker - LoveSpark" in the English locales (en, en_AU, en_GB, en_US), the action title and both page titles; new short description.
7. `storage.onChanged` listener in `content.js` now ignores changes outside `storage.local`.

Not in the live package (made in the working tree before the 2026-10-08 monorepo import, commit 12df6f5, and therefore lost by this reconciliation; re-apply as 1.0.40): `console.warn` instead of empty `catch` blocks in `content.js` and `popup.js`; `popup.js` removed the dead `settingsBtn` lookup outright; `popup.css` header and allow-button colours switched to `--ls-pink-deep`; `settings.css` focus ring via `--ls-focus-ring`; the shared-lib versions of `lib/` (tokens split into `lovespark-tokens.css`, 32 px touch-target minimum, footer link underline, lifecycle sender check, popup timer id, theme without the `darkMode` fallback). The October build fixed the same crash, contrast and focus problems its own way, so only the shared-lib refresh and the logging are behaviour the live package lacks.
**Verified:** `tools/fleet-test/package_parity.py` exits 0 (131 files, 0 not reproduced). `probes.py cookie-pause`: DEFECT on the 1.0.38 code, OK on this folder. `sweep.py` for this folder: see the 2026-12-05 audit report.

## 2026-12-05: 1.0.40 from the live 1.0.39 code (commit gate, audit P0/P1, Firefox keys)

**Provenance:** Before this change the folder reproduced the live 1.0.39 package byte for byte (131 of 131 files, package SHA-256 acfebb5d01c9d46d8efc271d0583f63968acac3a83e95f48d91b72194c0afcc4), checked with tools/fleet-test/package_parity.py. Version 1.0.40 starts from that code.

**Problems (audit `docs/store-audit-2026-12/findings/i-dont-want-cookies.md`, sweep, commit gate):**
1. P0-2: every hidden banner added the site's hostname to `domainStats`, an uncapped per-site tally (a browsing-history proxy) kept without asking, while the Firefox manifest said nothing is stored.
2. P1-5: the `HIDDEN` handler did read-modify-write with no ordering; 20 reports sent at once added 1, not 20.
3. P1-1: every page load sent `CHECK_SITE` to the service worker (waking it) and injected the 10 KB `browser-polyfill.min.js` into the page's content-script world for that one call.
4. P1-2: the MutationObserver ran `matches()` and `querySelectorAll()` once per selector group for every added element: 82,202 selector calls for 300 added elements (274 per element).
5. P1-3: auto-decline searched the whole document; with a newsletter "No thanks" button before a late cookie banner it pressed the newsletter button, not the banner's "Reject all". Banners already present at `document_idle` were never declined.
6. P1-7 (and the hashed class of P1-6): `.XPromoBottomBar` (Reddit app promo), `[data-testid="BottomBar"][role="dialog"]` (X login bar), `[data-gdpr]`, `div[data-nosnippet][aria-modal="true"]` and the Emotion hash `.css-1w7d72r` hid content that is not a consent banner, on every site.
7. Commit gate (`ls-check`, 5 failures): A11Y-KI001 `--ls-pink-accent` under white text (header, Allow button); A11Y-DIALOG popup had `aria-label` but no `aria-labelledby`; A11Y-LABEL five emoji buttons without `aria-label`; BRAND-LIB-WIRED popup did not load `lovespark-base.css` or `lovespark-theme.js`; BRAND-LIB-SYNC six `lib/` files differed from `infrastructure/lovespark-shared-lib`.
8. Contrast, measured in the browser: header title 2.58:1 in Dark, 1.14-1.54:1 in Beige and 1.00-1.40:1 in Slate (the shared green/terracotta "title visibility" colours were drawn on the coloured header bar).
9. The popup's own theme menu could not be used by keyboard (Enter opened it but focus stayed on the trigger; no arrows, no Escape, no `aria-haspopup`).
10. Settings page: no mascot; the three switches and the whitelist field had no accessible name; the "Dark mode" switch wrote `darkMode`, which the popup ignored as soon as any theme had been chosen; the footer said v1.0.0.
11. The Chrome package had dropped the Firefox `browser_specific_settings` block.

**Root causes:** stats code kept a per-domain object it did not need; storage updates were not serialised; the content script asked the service worker for three keys it can read itself, through the polyfill; the observer looped over selector groups instead of using one combined selector; `attemptDecline` ignored its container argument; selectors were added for non-consent bars; the October build hand-rolled popup colours and the theme menu instead of using the shared library; the settings page was never brought up to the popup's accessibility fixes.

**Fix:**
- `background.js`: `domainStats` removed (DEFAULTS, `HIDDEN`, `GET_STATS`, `RESET_STATS`); on update the retired keys `domainStats` and `darkMode` are removed, and `darkMode: true` with no `theme` becomes `theme: 'dark'`. Every read-modify-write (`HIDDEN`, add/remove whitelist, reset, daily reset) runs through one promise chain. `HIDDEN` accepts only a positive integer count. `CHECK_SITE` and `SET_DARK_MODE` removed (no sender left).
- `content.js`: reads `isEnabled`, `whitelistedDomains`, `autoDecline` from `chrome.storage.local` directly; `chrome.runtime.sendMessage` for the count (no hostname sent). One combined selector (`CONTAINER_QUERY`, built once; groups the browser cannot parse are dropped one by one) so each added element costs one `matches()` and at most one `querySelectorAll()`. Auto-decline looks only inside the outermost known consent container around each hidden element (named reject selectors first, then reject wording on its buttons), and now also runs for banners already on the page at start. Empty `catch` blocks replaced by `console.warn` (the repo-side fix from before the monorepo import).
- `manifest.json`: version 1.0.40; polyfill dropped from `content_scripts` and `lib/browser-polyfill.min.js` deleted (nothing else loaded it; background, popup and settings already use `chrome.*`); Firefox `browser_specific_settings` restored from the repo's 1.0.38 manifest, with the data-collection justification corrected to what is stored (settings, allowed sites, two counts, local only). No permission or host access added.
- `content-styles.css` and `consent-selectors.js`: the five non-consent selectors removed from both (the 74 groups still match one to one).
- Popup: loads `lib/lovespark-base.css` (with `lovespark-tokens.css` restored from the shared library) and `lib/lovespark-theme.js`; `popup.js` calls `LoveSparkTheme.init()` instead of its own menu code (keyboard menu button, `aria-haspopup`/`aria-expanded`); body `role="dialog"` named by `aria-labelledby="popupTitle"` (the header title); Allow button gets `aria-label` and `aria-pressed`; header and active Allow button use `--ls-pink-deep` (Beige and Slate: `--ls-btn-hover-bg`, the only token dark enough for white text there), the title stays white in every theme, the inactive Allow button uses `--ls-btn-hover-bg` text in Beige; dead `settingsBtn` lookup removed; empty `catch` blocks log. The popup body is capped at 520 px and scrolls (`overflow-y: auto` instead of `overflow: hidden`, and `html { overflow: hidden }` so the body, not the viewport, is the scroller): the sweep measured the content at 600 px before and 624 px after the shared footer's 32 px targets, past what a popup shows, and the hidden overflow clipped the bottom.
- `lib/`: every `lovespark-*` file copied from `infrastructure/lovespark-shared-lib` (commit 75c7ca1).
- Settings: Sparky mascot with alt text in the header; switches named with `aria-labelledby`/`aria-describedby`; whitelist field `aria-label`; emoji buttons `aria-label`; the per-site table and its CSV rows removed, with a line saying only two counts are kept; "Dark mode" became "Dark popup" and writes the shared `theme` key; footer version read from the manifest; dead `escHtml` removed.

**Hunk-by-hunk against the committed 1.0.38 code (`git diff HEAD`):**
- `_locales/en*` name and description: live kept (the store name, Cookie Banner Blocker - LoveSpark).
- `background.js` badge: live kept (sets the badge from the stored total; the repo side double counted).
- `content-styles.css`: live kept (every rule gated by `html[data-idwc-active]`, so pause and allow work; `probes.py cookie-pause`).
- `content.js` gating, fail-open, `consent-scroll.js` scroll guard, `storage.onChanged` area check, no `initialized` flag: live kept (newer behaviour). `console.warn` in `catch`: repo side re-applied.
- `manifest.json`: live kept for name, title and the two new content scripts; repo side re-applied for `browser_specific_settings`.
- `popup.css` colours: live kept for the darker accent, muted text, focus outline and the corrected reduced-motion `!important`; repo side re-applied for header and Allow button on `--ls-pink-deep` (the A11Y-KI001 fix), then extended for Beige and Slate.
- `popup.html` title, `role="dialog"`, `aria-expanded`/`aria-controls`: live kept (now driven by the shared theme script).
- `popup.js`: repo side re-applied (dead `settingsBtn` removed, `console.warn`).
- `settings.css`: live focus outline kept (the repo side's `var(--ls-focus-ring)` has no definition on this page); live reduced-motion fix kept.
- `settings.html` title: live kept.
- `lib/*`: neither side; both replaced by the current shared library.

**Verified:** `ls-check` 33 pass, 0 fail, 5 warn. `tools/fleet-test/probe_cookies.py` (11 headless probes): 11 DEFECT on the unzipped live 1.0.39 package, 11 OK on this folder. `probes.py cookie-pause`: OK (banner display: block when paused). `sweep.py` for this folder: loads, 0 manifest errors, 0 install warnings, 0 runtime errors, 0 console errors, 0 exceptions, 0 overlaps, 0 small targets (was 6), 0 unnamed controls (was 2), 0 sideways scroll, mascot on every page (settings had none); popup screenshot at 360 px and settings at 375 px looked at.

## 2026-12-05: 1.0.41, strict gate: dim footer text, toggles that hid a failed save, README and LICENSE

**Problem:** `ls-check --strict` failed four rules. A11Y-KI004: the popup's "LoveSpark Suite" brand line (`popup.css` `.footer-brand`, opacity 0.8) and the settings footer (`settings.css` `footer`, opacity 0.7) measured 2.93-4.29:1 and 3.73:1 in the browser contrast check. SEC-SENDMSG: the settings switches sent SET_ENABLED / SET_AUTO_DECLINE and ignored the answer, so when the worker could not save, the switch showed a state that was not stored (the popup's two switches had the same fault, hidden from the rule by an `await`). QUAL-README and QUAL-LICENSE: neither file existed.
**Root cause:** the muted look was made with `opacity`, which lowers contrast; the toggle handlers had no failure path (and `background.js` reports a failed handler as `{ error }`, not a rejection).
**Fix:**
- `.footer-brand`: no opacity; colour `--cbb-brand`, which is the theme's muted token where it passes (Dark, Slate) and the body ink where muted fails at 9.5 px (Retro, Beige). Settings footer: opacity removed (its `--text-mid` gives 7.1:1).
- `settings.js` and `popup.js`: one `saveToggle()` each; on a rejection or an `{ error }` answer the switch goes back (the popup also puts the status text back) and a warning is logged. `popup.js` `pollStats()` keeps the shown counts when the worker does not answer, instead of an unhandled rejection every 2 s.
- `README.md` written from the code and manifest; `LICENSE` (MIT, Joona Tyrninoksa).
**Verified (headless Chromium):** `ls-check --strict` 4 fail -> 0 (38 pass). `contrast.py`: 46 -> 40 texts below ratio; the six removed are `.footer-brand` in all four themes and the two settings footer spans; no new entry. Toggle probe (scratch script, the worker's `sendMessage` made to reject): on the 1.0.40 code 4 DEFECT (switch stayed on the unsaved state) plus unhandled rejections; on 1.0.41 all OK, saved switches still stay. `probe_cookies.py` 11 OK, `probes.py cookie-pause` OK, sweep 0 overlaps / 0 sideways / 0 clipped / 0 console errors / gate 0.
**Files:** `popup.css`, `popup.js`, `settings.css`, `settings.js`, `manifest.json` (1.0.40 -> 1.0.41), `README.md`, `LICENSE`.
