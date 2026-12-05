# Bugs & Iterations — Public Knowledge Unblocker

## 2026-12-05 — v1.0.28 — October 2026 package brought into git

**Problem:** The bug-fixed package built on 2026-10-02 (`aaron-open-access-research-paper-finder-1.0.27-chrome.zip`) was made outside git and never uploaded; the repo stayed at 1.0.26.
**Root causes (the bugs the package fixed):**
1. The DOI of every article viewed on 22 publisher hosts was sent to OpenAlex on page load, while PRIVACY.md said nothing was transmitted (audit P0-1).
2. A failed OpenAlex request (`queryOpenAlex` returns null) was parsed as "no results" and cached in sessionStorage, so the paper read as "No open-access version found" for the rest of the tab session.
3. Result links used API strings as `href` without a scheme check (`javascript:` possible).
4. The panel only got its `aaron-visible` class for found results, so loading, empty and error panels could stay invisible.
**From the October package:** `content.js` (a "ready" panel with a disclosure and a "Find open-access copies" button; one lookup on click; `lookup-error` state, not cached; `safeWebURL` for result and OpenAlex links; panel made visible in every state; navigation guard so a late answer for an old page is dropped); `panel.css` (button style and focus ring); name "Aaron - Open Access Research Paper Finder" and the new short description in `_locales/en`, `en_AU`, `en_GB`, `en_US`; PRIVACY.md rewritten to say what is sent, when and to whom.
**Kept from the repo:** commit 24dd942 (2026-10-08) pointed PRIVACY.md's contact and source links at `lovespark-extensions`; the package's PRIVACY.md had dropped those sections, so they are re-added. The package's sentence about "the candidate source" and unsubmitted store disclosures was build-process wording, not policy, and is left out. `browser_specific_settings.gecko` is kept (the package is a Chrome build).
**Conflict resolved:** the repo's gecko block declared `is_exempt: true` ("does not collect, transmit, or store any user data"), which the package's own privacy text contradicts. Following the package's description of its Firefox build, the block now declares `data_collection_permissions.required: ["browsingActivity", "websiteContent"]` and `strict_min_version: "140.0"`. Without this, `scripts/build-zips.sh` would have written `required: ["none"]` into the Firefox zip.
**Docs:** README made true to the code (click to look up; host access is OpenAlex plus the publisher sites).
**Version:** repo 1.0.26, package 1.0.27 -> 1.0.28.
**Verified:** `tools/fleet-test/probe_oct_b.py aaron-click aaron-failure` (publisher fixture at a nature.com URL, OpenAlex mocked): DEFECT on the unmodified code, OK after. Sweep: see the 2026-12-05 audit report. Firefox not run.

## 2026-04-07 — Final strict cleanup (v1.0.15)

### Fix: Unused lib/ directory re-accumulated after sync
- **Problem:** `sync-shared-lib.sh` re-populated `lib/` with 11 JS/CSS files + fonts, none referenced by any HTML (content-script-only extension)
- **Root cause:** Sync script doesn't skip content-script-only extensions
- **Fix:** Removed entire `lib/` directory again, bumped version to 1.0.15

### Fix: ls-check false positives for content-script-only extensions
- **Problem:** BRAND-GRADIENT and BRAND-THEME checks failed because no HTML files exist — these checks assume popup/settings pages
- **Root cause:** Checks didn't account for content-script-only extensions that inject into host pages
- **Fix:** Added early-return N/A path in `check_brand_gradient()` and `check_brand_theme()` when `html_files` is empty

## 2026-04-06 — Strict check fixes (v1.0.13)

### Bug: innerHTML usage flagged as security risk
- **Problem:** `renderPanel()` used `innerHTML` for all 4 panel states despite `escapeHtml()` sanitization
- **Root cause:** `innerHTML` is inherently risky in content scripts injected into third-party pages
- **Fix:** Replaced all `innerHTML` with DOM API (`createElement`/`textContent`/`appendChild`), removed `escapeHtml()`

### Bug: Low text opacity fails beige theme contrast
- **Problem:** `.aaron-result-landing` used `opacity: 0.7` and `.aaron-result-note` used `opacity: 0.8`, reducing effective contrast below WCAG thresholds
- **Root cause:** Using element-level opacity instead of direct color values
- **Fix:** Replaced opacity with explicit color values (#969696, #999, #c98d09) that maintain visual hierarchy without contrast loss

### Cleanup: Dead lib files removed
- **Problem:** 12 shared lib files synced to `lib/` but never referenced (no popup.html in this content-script-only extension)
- **Fix:** Removed entire `lib/` directory — this extension only uses `content.js` and `panel.css`

### Cleanup: Missing LICENSE and BUGS_AND_ITERATIONS.md
- **Fix:** Added MIT LICENSE and this file
