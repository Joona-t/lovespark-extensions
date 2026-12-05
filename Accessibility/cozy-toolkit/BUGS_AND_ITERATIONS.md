# Bugs & Iterations

## : |2026-03-08|||Fix remaining contrast failures across all 4 themes

**Problem:** |2026-03-08|||Fix remaining contrast failures across all 4 themes
**Details:** Darken beige --ls-text-muted (#8b6f47 -> #6b5630) for 5.5:1 on glass.
Fix settings header-sub, setting-desc, hint, and footer to use
--ls-text-dark instead of --ls-text-muted. Remove opacity from
footer elements on gradient (need full contrast at deepest point).
Ko-fi button uses fixed #b92d5d background for 5.8:1 with white text.
**Files:** lib/lovespark-base.css,lib/lovespark-footer.css,popup/popup.css,settings/settings.css
**Commit:** 0c305f4

## : |2026-03-08|||Fix hover/focus/component contrast across all themes (v1.1.0)

**Problem:** |2026-03-08|||Fix hover/focus/component contrast across all themes (v1.1.0)
**Details:** - Add --ls-focus-ring and --ls-btn-hover-bg per-theme variables
- Button hover/active states use deeper colors (4.5:1+ white text)
- Focus outlines use darker ring colors (3:1+ against backgrounds)
- Toggle checked state uses focus-ring color (passes beige 3:1)
- Slider thumb uses focus-ring color for component contrast
**Files:** guide/guide.css,lib/lovespark-base.css,manifest.json,popup/popup.css,popup/popup.html
**Commit:** 10a79ae

## : |2026-03-08|||Chrome Web Store readiness audit fixes (v1.0.9)

**Problem:** |2026-03-08|||Chrome Web Store readiness audit fixes (v1.0.9)
**Details:** Bundle UI fonts locally (DM Mono, Lora, Press Start 2P) replacing
Google Fonts CDN — eliminates external requests and privacy concern.
Fix WCAG 2.1 AA contrast ratios across all 4 themes. Increase touch
targets to 32px minimum. Respect prefers-reduced-motion for message
rotation. Add ARIA labels to preset buttons, TTS FAB, and disabled
**Files:** .gitignore,README.md,content/agents/TTSAgent.js,fonts/DM_Mono_300.woff2,fonts/DM_Mono_400.woff2
**Commit:** f13a6a9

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

## 2026-12-05: Source of the live 1.1.38 brought into git

**Problem:** The package live on the Chrome Web Store, "Cozy - Dyslexia Reader & Accessibility Tools" 1.1.38, was built on 2026-10-02 outside git and uploaded. This folder still held 1.1.37 under the old name "Cozy: ADHD & Dyslexia Accessibility Toolkit", with the broad cookie selectors that could hide page content and leave the page unscrollable.
**Root cause:** The 2026-10-02 build edited a copy of the source and its edits never came back into a repository.
**Fix:** Every file of `cozy-dyslexia-reader-accessibility-tools-1.1.38-chrome.zip` copied in with identical bytes (9 files: 8 changed, 1 new). `manifest.json` is the package's, byte for byte (version 1.1.38, no Firefox `browser_specific_settings` block: the October build kept the Firefox manifest separately).

What the October build changed (read from the diffs against 1.1.37):
1. "Hide cookie banners" no longer hides real page content: `styles/distraction-rules.css` drops the substring selectors `[class*="cookie"]`, `[id*="cookie"]`, `[class*="consent"]`, `[class*="gdpr"]`, `[id*="consent"]`, `[aria-label*="cookie" i]` for 19 named CMP containers and specific `cookie-banner`/`consent-banner`-style patterns, each excluding `html`, `body` and `main`. "Hide floating" drops `[class*="popup"]`, `[class*="newsletter"]` and `[class*="subscribe-modal"]`.
2. Pages stay scrollable after a banner is hidden: new `content/consent-scroll.js` (`LoveSparkConsentScroll`, same file as the cookie blocker's) unlocks `html`/`body` overflow or `position: fixed` only while a recognised consent element is hidden and no other visible dialog is open, and restores the prior inline values when stopped. `DistractionAgent.js` starts it when the agent is enabled with `hideCookieBanners` on and stops it otherwise and on destroy; `service-worker.js` injects it just before `DistractionAgent.js`.
3. Name and listing: "Cozy - Dyslexia Reader & Accessibility Tools" in the English locale, the action `default_title` and the popup, settings and guide page titles; new description without the "No data collected" claim.

No later change in this repo was lost: the work captured on 2026-10-08 (commit 56714b8) is already in the package.
**Verified:** `tools/fleet-test/package_parity.py` exits 0 (115 files, 0 not reproduced). `sweep.py` for this folder: see the 2026-12-05 audit report.
