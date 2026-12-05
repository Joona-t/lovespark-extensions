# Bugs & Iterations

## 2026-12-05: 2.0.40, the service worker and content script load again; the "off" state; strict gate

**Problem (P0, found while verifying the switch):** in Chromium the service worker answered no message (`ping` timed out; `handleMessage` undefined, no `onMessage` listener) and the content script never ran on YouTube ("Receiving end does not exist"). The popup's switch, counts and category modes therefore did nothing, and no segment was skipped.
**Root cause:** `core.js` declared `CATEGORIES`, `isValidVideoId` and the rest as top-level `const`/`function`, and `background.js` / `content.js` then declared the same names again with `const { ... } = globalThis.LoveSparkCore`. Classic scripts loaded together (importScripts, the content_scripts list, Firefox background.scripts) share one top-level scope, so the second declaration is a SyntaxError that stops the whole file before any of it runs. `probes.py sponsor-skip` reported OK because headless Chromium does not list the worker's start-up error in `developerPrivate` runtime errors.
**Fix:** `core.js` keeps everything inside one function and publishes only `globalThis.LoveSparkCore` (and `module.exports` for the Node tests). New `tests/shared-scope.test.js` loads the files in manifest order into one VM context, as the browser does.
**Strict gate:** A11Y-KI004 `body.disabled .group` (opacity 0.45 over the stats, the segment list and the category selects): the stats and segment list are information, not inactive controls, so the fade is gone; while off, the category selects get the `disabled` attribute (inactive for keyboard and screen readers too, not only `pointer-events`) and the status line reads "Sponsor Skip is disabled". The switch now handles failure: on a rejection or an `{ ok: false }` answer it goes back (it was `.catch(() => {})`). Waivers, read in the code: `.ls-segment` (an empty coloured bar on YouTube's progress bar, label only in its tooltip), `#appVersion` (written once at load). The settings moon button (`.btn-dark-toggle`, opacity 0.7) lost its opacity and shows a glass background on hover instead, as in Flappy Waifu 1.0.43.
**Verified (headless Chromium):** worker `ping` TIMEOUT -> `{ ok: true, version: '2.0.40' }`; content script `getPageState` on a youtube.com fixture: "Receiving end does not exist" -> `{ ok: true, status: 'clean' }`. `node --test`: 14 -> 17 pass, 0 fail; the new test fails 2 of 3 on 2.0.39 ("Identifier 'CATEGORIES' has already been declared", "Identifier 'isValidVideoId' has already been declared"). Switch probe (scratch script): 2.0.39 3 DEFECT (not saved, selects 0/8 disabled, groups at 0.45), 2.0.40 all OK (saved, 8/8 selects disabled, status "Sponsor Skip is disabled", groups at 1; reverts when the worker rejects). `ls-check --strict` 2 fail -> 0 (38 pass). `probe_oct_c.py ss-ui` 4 OK, `probes.py sponsor-skip` OK, sweep clean, `contrast.py` 62 -> 62.
**Not fixed:** `tests/check-package.js` fails its custody check on `lib/lovespark-footer.css` (changed by the fleet library sync cacb062; `evidence/preexisting-lib.sha256` not re-recorded). `saveModes()` still drops a failed save with `.catch(() => {})`. `probes.py sponsor-skip` cannot see the worker's start-up error (tools/, not changed here).
**Files:** `core.js`, `tests/shared-scope.test.js`, `popup.js`, `popup.css`, `settings.css`, `settings.js`, `content-styles.css`, `manifest.json` + `package.json` (2.0.39 -> 2.0.40).

## 2026-12-05: 2.0.39, popup and settings pass the commit gate (ls-check) and the sweep

**Problem:** `ls-check` failed on A11Y-DIALOG (popup dialog had no visible-title label), A11Y-LABEL (settings "Reset Stats" button), BRAND-LIB-WIRED (popup did not load the shared `lovespark-base.css` / `lovespark-theme.js`) and MV3-SETTIMEOUT. The sweep found the popup 681 px tall, 8 mode selects without an accessible name (settings; the popup's 8 were hidden in a collapsed group), and targets under 32 px (theme trigger 26 px, footer links 18-28 px, mode selects 26 px, settings dark-mode button 28x30). The popup's own theme code opened the menu by click only: Enter opened it but focus stayed on the button, so the menu could not be used by keyboard.
**Root cause:** the popup had its own copy of the theme dropdown and styles instead of the shared library, and its labels lived in sibling spans that were not tied to the controls.
**Fix:**
- `lib/` brought up to the shared library of commit 75c7ca1 (keyboard menu button, 32 px footer links, reduced motion); `evidence/preexisting-lib.sha256` re-recorded for the new library (the custody record of the earlier mission pinned the old bytes, and `tests/check-package.js` enforces it).
- `popup.html` loads `lib/lovespark-base.css` and `lib/lovespark-theme.js`; `popup.js` calls `LoveSparkTheme.init()` instead of its own dropdown code, keeping the old settings-page dark-mode choice (stored as theme `dark` the first time).
- Popup `body role="dialog" aria-labelledby="popup-title"` (the visible "Sponsor Skip" title).
- Every mode select (popup and settings) is named by its visible label through `aria-labelledby`; decorative emoji are `aria-hidden`; "Reset Stats" has `aria-label="Reset Stats"` with the emoji hidden.
- Theme trigger, mode selects and the settings dark-mode button are at least 32 px; the popup body is capped at 520 px and scrolls.
- MV3-SETTIMEOUT was a false positive of the gate: its only hit was `tests/background.test.js:27`, a Node test harness, not the service worker. Fixed in the gate (lovespark-a11y-toolkit 0.1.5, LS-4: test files are not the service worker), not worked around here.
- The other 51 language files still carried the name "YouTube Sponsor Skip" and the old description, so the extension and its listing had two names depending on the browser's language. All 55 now carry the name and description approved on 2026-10-02 (the strings were never translated: every file held the same English text).
- The settings footer said "YouTube Sponsor Skip v2.0.0"; it now gives the current name and reads the version from the manifest.
**Verified:** headless Chromium, `tools/fleet-test/probe_oct_c.py ss-ui`. On 2.0.38: 4 DEFECT (`ss-theme-keys`: Enter left focus on the trigger; `ss-popup-height`: body 681 px in a 600 px window; `ss-controls-named`: 16 unnamed selects; `ss-targets-32`: trigger 26 px, selects 24 px). On 2.0.39: 4 OK (body 520 px, 707 px of content scroll inside it). `probes.py sponsor-skip` OK; `node --test` 14 pass 0 fail; `check-package.js` OK. Sweep: before small 22, unnamed 16, popup 681 px; after small 0, unnamed 0, popup 600 px window with a 520 px body, 0 manifest errors, 0 install warnings, 0 runtime errors, 0 console errors. `ls-check` 0.1.5: 34 pass, 0 fail. Coordinator's own runs: 4 DEFECT on the committed 2.0.36, 4 OK on 2.0.39; settings footer read in a screenshot ("Sponsor Skip for YouTube v2.0.39").
**Files:** `popup.html`, `popup.js`, `popup.css`, `settings.html`, `settings.css`, `lib/lovespark-{base.css,footer.css,popup.js,stats.js,theme.js}`, `evidence/preexisting-lib.sha256`, `manifest.json`, `package.json`, `settings.js`, 51 `_locales/*/messages.json`.

## 2026-12-05: 2.0.38, the 2.0.37 package of 2026-10-02 brought into git; privacy text made true

**Problem:** the 2.0.37 package (`sponsor-skip-for-youtube-lovespark-2.0.37-chrome.zip`) was built outside git on 2026-10-02 and never uploaded; the item is rejected on the store and the reviewer's reason is not known yet. Separately, `PRIVACY.md` said in "Data Sharing" that the extension does not "Share data with third parties", while every video lookup sends a hash prefix of the video ID and the enabled category names to the third-party SponsorBlock server (`sponsor.ajay.app`), which, like any server, also sees the IP address and browser type.

**Root cause:** the package's changes lived only in the zip. The privacy text listed a blanket "no third parties" bullet left over from before the SponsorBlock lookup was described.

**Fix:**
- From the package: store name "Sponsor Skip for YouTube - LoveSpark" (English locales, toolbar title, popup and settings titles), new description, popup `role="dialog"` with a name and `aria-expanded`/`aria-controls` on the theme button. Its JavaScript is byte-identical to the repo's, so no code changed.
- Kept from the repo: `LICENSE` (the package carried the older "2025 Joona (Darkfire)" line; the repo's full name is the later text), `PRIVACY.md` contact link (monorepo), and the manifest's `background.scripts` and `browser_specific_settings.gecko` keys, which the contract `contract/VAL-COMPAT-001.md` and `tests/check-package.js` require for the Firefox build (the Chrome-only package drops them; Chrome reports no warning for them).
- `PRIVACY.md`: says plainly what leaves the device (hash prefix of the video ID, enabled category names, to `sponsor.ajay.app`, a third party, plus IP address and browser type), replaces the false "Share data with third parties" bullet, adds the not-affiliated line, new name and date. `README.md`: same disclosure, new name, and "Not affiliated with, endorsed by, or sponsored by YouTube, Google or SponsorBlock" where it describes the extension.
- Version 2.0.38 (next patch above the package's 2.0.37); `package.json` follows.
- Not changed on purpose: nothing was guessed for the store rejection.

**Verified:** `probes.py sponsor-skip`: OK (service worker up, no declaration errors on a YouTube watch page). `node --test tests/*.test.js`: 14 pass, 0 fail; `node tests/check-package.js`: OK. Sweep: loads, 0 manifest errors, 0 install warnings, 0 runtime errors, 0 console errors. `ls-check .` shows 4 fails, the same 4 as before the change (A11Y-DIALOG wording, A11Y-LABEL, MV3-SETTIMEOUT, BRAND-LIB-WIRED).

**Files:** `manifest.json`, `package.json`, `_locales/en*/messages.json` (4), `popup.html`, `settings.html`, `PRIVACY.md`, `README.md`.

## : |2026-03-05|||Fix theme dropdown: add missing CSS styles for styled dropdown menu

**Problem:** |2026-03-05|||Fix theme dropdown: add missing CSS styles for styled dropdown menu
**Files:** manifest.json,popup.css
**Commit:** 92b7d3e

## : |2026-03-05|||fix: theme title text visibility on beige (#4a7c59 earthy green) and slate (#d4714e terracotta)

**Problem:** |2026-03-05|||fix: theme title text visibility on beige (#4a7c59 earthy green) and slate (#d4714e terracotta)
**Files:** manifest.json,popup.css,settings.css
**Commit:** a542075

## : |2026-03-05|||fix: replace broken footer with aesthetic ls-footer

**Problem:** |2026-03-05|||fix: replace broken footer with aesthetic ls-footer
**Files:** lib/lovespark-base.css,lib/lovespark-footer.css,lib/lovespark-footer.js,manifest.json,popup.html
**Commit:** c253c72

## : |2026-03-04|||Fix description length for Chrome Web Store (max 132 chars)

**Problem:** |2026-03-04|||Fix description length for Chrome Web Store (max 132 chars)
**Files:** _locales/am/messages.json,_locales/ar/messages.json,_locales/bg/messages.json,_locales/bn/messages.json,_locales/ca/messages.json
**Commit:** c5442af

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

## 2026-06-26: Rename display title "LoveSpark Sponsor Skip" → "YouTube Sponsor Skip"

**Problem:** Owner requested the package/display title be renamed from "LoveSpark Sponsor Skip" to "YouTube Sponsor Skip" (the "Title from package" shown by AMO/CWS at upload).
**Root cause:** N/A — product naming change.
**Fix:** Exact-string replace of "LoveSpark Sponsor Skip" → "YouTube Sponsor Skip" across all 55 `_locales/*/messages.json` `extName` values (all previously held the identical untranslated English string), plus UI titles + comment headers in popup/settings/content/background, README.md, PRIVACY.md, generate_icons.py. Hyphenated package id `lovespark-sponsor-skip` (dir/repo/storage keys) intentionally left unchanged. Bumped manifest version 2.0.35 → 2.0.36. All JSON validated.
**Files:** manifest.json, 55× _locales/*/messages.json, popup.html, popup.js, popup.css, settings.html, settings.js, settings.css, content.js, content-styles.css, background.js, README.md, PRIVACY.md, generate_icons.py
