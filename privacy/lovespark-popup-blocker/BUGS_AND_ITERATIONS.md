# Bugs & Iterations

## 2026-12-05: v1.0.5, the "off" state no longer fades the text; README

**Problem:** `ls-check --strict` failed A11Y-KI004 on `body.disabled .stats` (opacity 0.45) and `body.disabled .peace-text` (0.5), and QUAL-README (no README). Measuring showed the same text failing even with the blocker on: in Retro the counts (`--ls-pink-accent`) were 2.42:1, the labels and "browse in peace" (`--ls-text-muted`) 3.61 and 2.46:1; Beige 2.50 / 3.72 / 4.10.
**Root cause:** the "off" state was drawn by fading readable text, and the muted and accent tokens are too light for small text on the Retro and Beige surfaces.
**Fix:** two popup tokens, set per theme and measured on the darkest surface each text sits on: `--pb-quiet` (labels, "browse in peace": Retro #6A2444 6.9 / 4.7:1, Beige #7a5f3a 4.7 / 5.2:1, Dark and Slate keep `--ls-text-muted`) and `--pb-figure` (the counts: Retro #A3204F 4.7:1, Beige #8a5440 4.9:1, Dark and Slate keep the accent). Off state: the "Disabled" label (already there), grey stat icons, and the counts lose their pink and glow; no opacity on text. `README.md` written from the code and manifest.
**Also:** `LICENSE` had the name misspelled ("Tyrinoksa"); corrected to Joona Tyrninoksa.
**Verified (headless Chromium):** `ls-check --strict` 2 fail -> 0 (38 pass). `contrast.py` 21 -> 11 below ratio: the 10 removed are both counts, both labels and "browse in peace" in Retro and Beige; nothing new. Off-state probe (scratch script): 1.0.4 DEFECT (opacity 0.45 / 0.5, icons in colour), 1.0.5 OK (opacity 1, icons grey, counts #6A2444). `probe_adblock.py popup-blocker` 6 OK, `probes.py popup-blocker` 2 OK, sweep clean.
**Files:** `popup.css`, `README.md`, `LICENSE`, `manifest.json` (1.0.4 -> 1.0.5).

## 2026-12-05: store audit fixes — v1.0.4

Source: `docs/store-audit-2026-12/findings/lovespark-popup-blocker.md` (P0-1, P1-3, P1-4 in part).
Version: the store has 1.0.3; the repo said 1.0.38 (old auto-bumps that never shipped); this release is 1.0.4.

- **BUG A (P0) Any page could switch the blocker off.** Root cause: the on/off flag lived on
  `window.__loveSparkEnabled` and was set by a `window.postMessage({__ls:'setEnabled'})` from the isolated
  script; `event.source === window` is also true for the page's own messages, so one line of page script
  (or a plain assignment to the flag) turned blocking off before it opened its popups. Fix at the source:
  the MAIN-world engine keeps all state in a closure (nothing on `window`; the 15 leaked `var` globals are
  gone too) and asks the isolated script at each decision with a cancelable
  `lovespark-popup-blocker:query` event. The isolated script's capturing listener on `window` is registered
  before any page script and calls `preventDefault()` while enabled; a page cannot undo that, and the engine
  uses DOM functions captured before page scripts run, so a page can only force "on", never "off". Blocked
  reports use a `lovespark-popup-blocker:blocked` event and are rate-limited in the isolated script
  (5 per 10 s, 50 per page) because a page can forge them.
- **BUG B (P1) The ad stylesheet hid ordinary page parts and ignored "Disabled".** Root cause: substring
  class selectors (`[class*="ad-container"]` matched `thread-container`, `read-container`; `ad-wrapper`
  matched `head-wrapper`; `content-ad` matched `content-admin`), injected unconditionally by the manifest.
  Fix: classes match only as a whole class or a class that starts with the word (and words ending in "ad"
  must end there or continue with "-"); every rule in `content-styles.css` and `youtube-styles.css` sits
  under `html:not([data-lovespark-popup-off])`, which the isolated script sets while the switch is off.
- **ls-check 0 fail:** popup gets `role="dialog"` + `aria-labelledby`, the theme trigger `aria-haspopup`,
  `aria-expanded` and a name; `lib/lovespark-base.css` and `lib/lovespark-theme.js` are loaded and
  `LoveSparkTheme.init()` replaces the private theme code (the old `darkMode` value still migrates to the
  Dark theme once). `lib/lovespark-*` copied from the shared library (commit 75c7ca1).

**Verified:** `tools/fleet-test/probes.py popup-blocker`: 2 DEFECT on 1.0.38 code from `git archive HEAD`,
2 OK on 1.0.4. `tools/fleet-test/probe_adblock.py popup-blocker` (window.open after the page's attacks, five
ordinary class names, ads still hidden, Disabled shows them, 100 forged reports, switch still works):
4 DEFECT -> 0, 6 OK. Sweep: loads, 0 manifest errors, 0 install warnings, 0 runtime errors, small targets
4 -> 0, theme control "menu-button". `ls-check` 34 pass, 0 fail, 4 warn.

## : |2026-02-20|||fix(youtube): accurate counter + dedup guard for ad skip reporting

**Problem:** |2026-02-20|||fix(youtube): accurate counter + dedup guard for ad skip reporting
**Details:** - Rename skipAd→attemptSkip, onAdSkipped→reportSkip for clarity
- Fix polling fallback: was calling skipAd() but never reportSkip(),
  so ads caught by the interval were silently skipped without counting
- Add lastSkipReportedAt dedup guard (4s window) — MutationObserver
  and polling could both fire for the same ad state, causing double-counts
**Files:** content-youtube.js
**Commit:** 25a4e1d

## : |2026-03-05|||fix: theme title text visibility on beige (#4a7c59 earthy green) and slate (#d4714e terracotta)

**Problem:** |2026-03-05|||fix: theme title text visibility on beige (#4a7c59 earthy green) and slate (#d4714e terracotta)
**Files:** manifest.json,popup.css
**Commit:** 5899688

## : |2026-02-25|||fix: remove tabs/webNavigation/feedback permissions, drop link-breaking webNav listener

**Problem:** |2026-02-25|||fix: remove tabs/webNavigation/feedback permissions, drop link-breaking webNav listener
**Details:** Strip three unnecessary permissions (tabs, webNavigation,
declarativeNetRequestFeedback) for Chrome Web Store compliance.
Delete the webNavigation.onCreatedNavigationTarget popup-blocking
path that was closing user-initiated tabs. Popup blocking now
relies solely on the content-script window.open override.
**Files:** background.js,content-general.js,manifest.json
**Commit:** 5a802f2

## : |2026-03-05|||Fix theme dropdown: add missing CSS styles for styled dropdown menu

**Problem:** |2026-03-05|||Fix theme dropdown: add missing CSS styles for styled dropdown menu
**Files:** manifest.json,popup.css
**Commit:** b965c5b

## : |2026-03-05|||fix: replace broken footer with aesthetic ls-footer

**Problem:** |2026-03-05|||fix: replace broken footer with aesthetic ls-footer
**Files:** lib/lovespark-base.css,lib/lovespark-footer.css,lib/lovespark-footer.js,manifest.json,popup.html
**Commit:** f39af46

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
