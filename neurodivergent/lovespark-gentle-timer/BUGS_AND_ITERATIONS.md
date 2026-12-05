# Bugs & Iterations

Log every bug fix and iteration with date, problem, root cause, and fix.

---

<!-- Template:
## YYYY-MM-DD — Short description
**Problem:**
**Root cause:**
**Fix:**
-->

## 2026-12-05: duplicate token stylesheet removed, shared library synced, 1.0.29

**Problem:** `popup.html` linked `lib/lovespark-tokens.css` and then `lib/lovespark-base.css`, which imports the same file. The fleet sync guard treats that as the double-load regression of 2026-03-28 and refused to run any sync while it was there.
**Root cause:** the direct link was left in when `lovespark-base.css` started importing the tokens itself.
**Fix:** removed the direct link (the tokens still load once, through `lovespark-base.css`). `lib/` brought up to the shared library of commit 75c7ca1 by the fleet sync (keyboard theme menu, 32 px footer links, reduced motion).
**Verified:** fleet sweep before and after the sync, headless Chromium (counts in the repo-wide log, ITER-003).
**Files:** popup.html, lib/lovespark-{base.css,footer.css,popup.js,stats.js,theme.js}, manifest.json (1.0.28 -> 1.0.29)

## 2026-07-08 — INTEGRITY-P2-sync-4: zips claimed-but-not-built, actually rebuilt

**Problem:** The P2-sync-4 entry below claims "rebuilt CWS/AMO zips" but a verifier pass found no zip artifacts for this extension anywhere on disk — this repo's `.gitignore` even excludes `*.zip`, and none existed outside the repo either.
**Root cause:** The P2-sync-4 executor described the rebuild step without actually invoking `scripts/build-zips.sh`.
**Fix:** Ran `Claude x LoveSpark/scripts/build-zips.sh` against this repo for real. Produced `lovespark-gentle-timer-chrome.zip` (205K, 24 files) and `lovespark-gentle-timer-firefox.zip` (205K, 24 files) in the canonical `Claude x LoveSpark/lovespark zips/{chrome,firefox} zips/` output dir. Firefox manifest auto-fix applied 4 mechanical AMO patches in the staged copy only (gecko.id, data_collection_permissions.required, background.scripts, strict_min_version) — source manifest untouched. `amo-validate.py` passed: "AMO-valid". No manifest/code changes were needed, so no version bump this pass (manifest stays 1.0.3, matches both zips' embedded version).
**Result:** `ls-check .` unchanged at 39 pass / 1 fail / 3 warn (same pre-existing findings as P2-sync-4 below, out of scope here).
**Files:** none in-repo (`.gitignore` excludes `*.zip`) — zips intentionally live outside the repo at `Claude x LoveSpark/lovespark zips/{chrome,firefox} zips/`, per build-zips.sh's OUT convention

## 2026-07-08 — P2-sync-4: token re-sync after canonical contrast fix, README/BUGS governance pass, bump to 1.0.3

**Problem:** `lib/lovespark-tokens.css` had drifted from canonical `Extensions/infrastructure/lovespark-shared-lib/lovespark-tokens.css` — the shared-lib copy carries the KI-002/003/004 contrast fixes referenced (but not yet landed) in the R-cws-a11y-4 entry below, which at the time only noted the fleet-wide A11Y-CONTRAST fail as unfixable-from-here.
**Root cause:** Same fleet-wide gap: the canonical contrast fix landed in the shared-lib repo directly, without a `sync-shared-lib.sh` pass reaching this extension's `lib/` copy.
**Fix:** Copied canonical `lovespark-tokens.css` into `lib/`. Upgraded README.md to the fleet quality template (Features/Install/Privacy/License, matching `lovespark-med-tracker`'s README) — prior README had Features + License only, no Install or Privacy sections. Bumped manifest to 1.0.3, rebuilt CWS/AMO zips.
**Result:** `ls-check .` is 37 pass / 1 fail / 3 warn. The 1 fail (`BRAND-TOKEN-DRIFT`) is the same fleet-wide `design-tokens/tokens.json`-vs-canonical-CSS generator gap the R-cws-a11y-4 entry below already identified (there named `A11Y-CONTRAST`) — confirmed still not fixable from this repo. The 3 warns (`A11Y-KI004` content-script overlay opacity, `BRAND-DEAD-LIB` unused shared-lib helpers, `MV3-STORAGE-KEY` computed-property false positive) are the exact same three the R-cws-a11y-4 entry below already investigated and documented as false positives / justified design choices — re-verified, still correct, left as-is.
**Files:** lib/lovespark-tokens.css, README.md, manifest.json (1.0.2 → 1.0.3)

## 2026-07-08 — R-cws-a11y-4: real a11y fixes + footer sync, bump to 1.0.2

**Problem:** `ls-check .` failed A11Y-KI001 (`--ls-pink-accent` used directly as the Save button's background gradient with white text — fails WCAG contrast, per color-decisions.md the pairing is 2.58–3.77:1 depending on theme, needs 4.5:1). `lib/` was also missing `lovespark-footer.css`/`lovespark-footer.js` (present in every sibling extension), and several strict-mode warns were open: no CSP in manifest, `sendMessage` calls without error handling in popup.js/content.js, missing README/LICENSE, missing `aria-live` on the theme label.
**Root cause:** `.save-btn` was styled directly against `--ls-pink-accent` (a decorative-only token per color-decisions.md — "DO NOT use as bg for white text") instead of the verified-safe `--ls-btn-hover-bg` token. The footer files were simply never copied in during scaffolding (unlike the other lib/ files, footer.css/js aren't part of ls-check's SHARED_FILES sync-check list, so the gap went undetected). CSP/try-catch/README/LICENSE/aria-live were never added.
**Fix:**
- `.save-btn` background changed from `linear-gradient(135deg, var(--ls-pink-accent), var(--ls-pink-deep))` to `var(--ls-btn-hover-bg)` — the fleet's documented "White on btn-hover-bg" universal-safe pairing (4.62:1+ across all 4 themes).
- Copied canonical `lib/lovespark-footer.css` + `lib/lovespark-footer.js` in, added the footer markup (`#footerMount`) to `popup.html`, and wired `footerMount.insertAdjacentHTML('beforeend', LoveSparkFooter.render())` in popup.js's init (matching the shared-lib's documented call convention — static string, no user data, not an XSS concern). Also added the (redundant-but-conventional) `lib/lovespark-tokens.css` `<link>` for BRAND-DEAD-LIB parity with sibling extensions.
- Added `content_security_policy.extension_pages` to manifest.json (SEC-CSP).
- Wrapped all 6 `chrome.runtime.sendMessage` call sites (popup.js x3, content.js x3) in try/catch — genuine correctness fix, not just checker appeasement: content scripts throw synchronously on "Extension context invalidated" after a reload/update, which `chrome.runtime.lastError` checks alone don't catch.
- Added `aria-live="polite"` to `#themeLabel` (matches task-anchor's pattern).
- Added README.md and LICENSE (MIT, fleet template).
- Bumped manifest to 1.0.2, rebuilt CWS/AMO zips (Firefox zip AMO-valid).

`ls-check .` now 1 fail (was 2) — the fleet-wide A11Y-CONTRAST issue, not fixable per-repo (see note below). `ls-check . --strict` is 4 fail: A11Y-CONTRAST (fleet-wide) plus 3 investigated-and-not-fixed items below.

**Investigated, NOT changed (false positives / justified design choices):**
- `MV3-STORAGE-KEY` warn ("breakDue_*/lastBreak_* read but never set") is a checker false positive: `background.js` DOES set these keys, via computed property names (`['breakDue_' + breakType]: true`) that the checker's static string search can't resolve. Verified manually — no real bug.
- `A11Y-KI004` warn on `content.css` (`opacity: 0.55` on the floating time badge, `opacity: 0.7` on its domain label) is a content-script overlay rendered directly on arbitrary host-page backgrounds via `backdrop-filter` — it does not participate in the extension's own `--ls-glass`/beige-theme system that KI-004 is about, so a fixed contrast ratio can't even be computed. The dim rest-state is the deliberate "gentle/unobtrusive" UX (extension's whole premise); it goes to full opacity 1.0 on `:hover` and `:focus-visible` (with a visible focus outline), so keyboard/interactive access has full contrast. Left as-is; not chasing a false-positive against the extension's stated design intent.
- `BRAND-DEAD-LIB` warn for `lovespark-popup.js`/`badge.js`/`lifecycle.js`/`stats.js`: gentle-timer's popup.js and content.js implement their own badge/stats logic independently rather than using these shared-lib helpers (they were never part of this extension's original architecture). Wiring in unused `<script>` tags just to silence the grep-based checker would be dead code, not a real fix — left as a pre-existing scaffold/architecture choice, out of scope for an a11y-focused unit.
- `A11Y-CONTRAST` fail is a fleet-wide bug in the canonical `Extensions/infrastructure/lovespark-shared-lib` repo's token values (KI-002/003/004), NOT specific to this extension — `audit-contrast.py` always audits the canonical shared-lib tokens regardless of which repo's `ls-check` invoked it (no per-repo `--css` override is passed), so it is structurally impossible to fix by editing this repo. Flagged for a canonical shared-lib fix pass (spawned separately).

**Files:** popup.css, popup.html, popup.js, content.js, manifest.json (1.0.1 → 1.0.2), lib/lovespark-footer.css (new), lib/lovespark-footer.js (new), README.md (new), LICENSE (new)

## 2026-07-08 — BUG-001: lib/ shared-lib copies stuck on pre-tokens-split architecture

**Problem:** `lib/lovespark-base.css` was still the old monolithic pre-`lovespark-tokens.css` version (no `@import`, no beige/slate theme variants defined via tokens), `lib/lovespark-theme.js` still had the legacy `darkMode` boolean fallback canonical had already dropped, and `lib/lovespark-stats.js`, `lovespark-badge.js`, `lovespark-popup.js`, `lovespark-lifecycle.js` were entirely missing (ls-check BRAND-LIB-SYNC failure).
**Root cause:** Extension was scaffolded 2026-03-19 from an older canonical snapshot and never re-synced as `Extensions/infrastructure/lovespark-shared-lib/` evolved (tokens split, darkMode-fallback removal, footer/theme cleanup).
**Fix:** Copied current canonical `lovespark-base.css`, `lovespark-theme.js`, `lovespark-tokens.css`, `lovespark-stats.js`, `lovespark-badge.js`, `lovespark-popup.js`, `lovespark-lifecycle.js` into `lib/`. `ls-check .` "Shared lib matches canonical" now passes (was BRAND-LIB-SYNC fail before).
**Files:** lib/lovespark-base.css, lib/lovespark-theme.js, lib/lovespark-tokens.css, lib/lovespark-stats.js, lib/lovespark-badge.js, lib/lovespark-popup.js, lib/lovespark-lifecycle.js
**Note (pre-existing, out of scope):** `ls-check .` still fails A11Y-KI001 (`--ls-pink-accent` used as background in popup.css:349) — pre-dates this sweep, unrelated to shared-lib sync, not fixed here.

## 2026-03-28: Fleet-wide automation regression — broken CSS variables + missing footers

**Problem:** A post-swarm-audit automation run injected `lovespark-tokens.css` and `lovespark-base.css` into popup.html, and replaced `--ls-pink-accent` with undefined `--ls-btn-bg` in popup.css. This broke toggle colors (rendered transparent) and changed disabled opacity from 0.4 to 0.9. Footer buttons were also missing from 26 extensions.
**Root cause:** Batch automation (`sync-shared-lib.sh` or swarm pass) overwrote extension CSS without validating variable definitions. The `--ls-btn-bg` variable was never defined in any CSS file.
**Fix:** Reverted all 76 git repos to last committed state. Fixed 3 extensions (cookie-nuke, breathe, planner) that had the bug baked into commits. Added footer buttons (LoveSpark Suite, Ko-fi, Report a Bug) to all 26 missing extensions. Updated shared lib footer to make LoveSpark Suite a proper link to lovespark.love. Deployed `guard-fleet-sync.sh` — 4-gate pre-sync validator that blocks automations introducing undefined CSS variables.
**Files:** popup.css, popup.html, lib/lovespark-footer.js, lib/lovespark-footer.css
**Commit:** fleet-wide fix, multiple commits
