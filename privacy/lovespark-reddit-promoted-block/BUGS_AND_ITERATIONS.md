# Bugs & Iterations

## 2026-12-05 — v1.0.32 — CHANGELOG caught up with the manifest; LICENSE name

**Problem:** `ls-check --strict` QUAL-CHANGELOG-DRIFT: CHANGELOG.md stopped at 1.0.17 while the manifest was at 1.0.31. `LICENSE` misspelled the holder's name ("Tyrinoksa").
**Root cause:** the overnight automation of 2026-04-20 (commit 14109f1) wrote the CHANGELOG at 1.0.17 in the same commit that moved the manifest from 1.0.7 to 1.0.29; later releases (1.0.30, 1.0.31) added no CHANGELOG entry.
**Fix:** entries for 1.0.30, 1.0.31 and 1.0.32 from git and this log; 1.0.18-1.0.29 grouped in one entry that says plainly no per-version notes exist and lists what commit 14109f1 changed as a whole. `LICENSE` corrected to Joona Tyrninoksa. 1.0.32 also carries the 2026-12-05 shared library sync (cacb062), which reached this folder after 1.0.31 without a bump.
**Verified:** `ls-check --strict` 1 fail -> 0 (38 pass); `probe_oct_b.py reddit-new reddit-old` 2 OK; sweep clean.
**Files:** `CHANGELOG.md`, `LICENSE`, `manifest.json` (1.0.31 -> 1.0.32).

## 2026-12-05 — v1.0.31 — October 2026 package brought into git

**Problem:** The bug-fixed package built on 2026-10-02 (`ad-blocker-for-reddit-lovespark-1.0.30-chrome.zip`) was made outside git and never uploaded. It carried the same version number as the repo (1.0.30) but different code, so neither the store nor git had the fix.
**Root cause (the bug the package fixed):** `sweep(root)` only called `root.querySelectorAll(sel)`, which returns descendants. When Reddit inserts a promoted post as the added node itself (`<shreddit-ad-post>` appended directly), the observer passed that node to `sweep` and nothing matched it (audit finding P1-2).
**From the October package:** `content.js` (the added node is matched against the new-Reddit/old-Reddit and sidebar selectors before its descendants are searched); name "Ad Blocker for Reddit - LoveSpark" and the new short description in `_locales/en`, `en_AU`, `en_GB`, `en_US`; popup `<title>`; `action.default_title`.
**Kept from the repo:** `browser_specific_settings.gecko` in `manifest.json` (the package had no gecko block because it is a Chrome build; `scripts/build-zips.sh` strips the block from the Chrome zip and needs it for the Firefox zip). The repo had no later commits to this folder after 2026-10-02, so nothing else conflicted. `lib/` is byte-identical between the package and the repo.
**Version:** 1.0.30 (repo and package) -> 1.0.31.
**Verified:** `tools/fleet-test/probe_oct_b.py reddit-new reddit-old` (fixture page served at the www.reddit.com and old.reddit.com URLs; an ad element appended as the mutation root): DEFECT on the unmodified code, OK after. Sweep: see the 2026-12-05 audit report. Not verified: Reddit's current live markup (needs a live, logged-out page).

## : |2026-03-05|||Fix theme dropdown: add missing CSS styles for styled dropdown menu

**Problem:** |2026-03-05|||Fix theme dropdown: add missing CSS styles for styled dropdown menu
**Files:** manifest.json,popup.css
**Commit:** 31560d0

## : |2026-03-05|||fix: replace broken footer with aesthetic ls-footer

**Problem:** |2026-03-05|||fix: replace broken footer with aesthetic ls-footer
**Files:** lib/lovespark-base.css,lib/lovespark-footer.css,lib/lovespark-footer.js,manifest.json,popup.html
**Commit:** 392c17b

## : |2026-03-06|||fix: repair broken theme dropdown JS, bump to v1.0.6

**Problem:** |2026-03-06|||fix: repair broken theme dropdown JS, bump to v1.0.6
**Details:** Removed duplicated/orphaned theme code that caused JS errors
and prevented the theme dropdown from working.
**Files:** manifest.json,popup.js
**Commit:** cad1141

## : |2026-03-05|||fix: theme title text visibility on beige (#4a7c59 earthy green) and slate (#d4714e terracotta)

**Problem:** |2026-03-05|||fix: theme title text visibility on beige (#4a7c59 earthy green) and slate (#d4714e terracotta)
**Files:** manifest.json
**Commit:** eb68a94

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

---

## 2026-07-09: Remove duplicate lovespark-tokens.css load from `popup.html` (fleet 2026-03-28 regression)

**Problem:** `popup.html` carried a direct reference to `lovespark-tokens.css` even though
`lovespark-base.css` (loaded by the same page) already `@import`s it — the token sheet
loaded twice. This is the fleet-wide 2026-03-28 injection regression; `guard-fleet-sync.sh`
Gate 4 blocks all fleet shared-lib syncs while any such reference exists in extension HTML.

**Fix:** Removed the redundant `<link>` (a one-line deletion; no other markup touched). Also refreshed `lib/lovespark-tokens.css` to the canonical
deterministic-header build (token values byte-identical to the 80/80-audited canonical;
shared-lib ITER-003 / lovespark-shared-lib@7690133) and bumped the manifest patch version.

**Verification:** zero `lovespark-tokens.css` references remain in this extension's HTML;
`origin/main`'s `lib/lovespark-base.css` confirmed to `@import url('lovespark-tokens.css')`,
so removal is cascade-neutral — zero visual change. Fleet guard Gate 4 green on the live
tree 2026-07-09; `ls-check` samples (lovespark-breathe 41 pass / 0 fail,
lovespark-task-anchor 42 pass / 0 fail) after the fleet-wide sync.
