# LoveSpark Read Aloud - Bugs and Iterations

## 2026-12-05: CHANGELOG brought up to the manifest version

**Problem:** `ls-check --strict` QUAL-CHANGELOG-DRIFT: CHANGELOG.md stopped at 1.0.0 while the manifest says 1.0.33.
**Root cause:** versions were bumped (1.0.30 for the CSP, 1.0.32 for the icon, 1.0.33 for the fonts) without a changelog entry.
**Fix:** entries rebuilt from `git log` of this folder and this file: 1.0.33 (fonts BUG-004, tokens ITER-003, footer/theme ITER-002), 1.0.32 (icon), 1.0.1 to 1.0.31 grouped as "versions not recorded per change" (footer buttons, `font-src 'self'`), and an Unreleased section for the shared-library sync of 2026-12-05 (`cacb062`), which changed six lib files without a version bump. No package file changed, so no version bump here.
**Verified:** `ls-check --strict` 1 not passed -> 0.


## v1.0.0 (2026-03-21) - Initial Build

### Architecture Decisions
- **No Readability.js dependency** - Built custom article extractor (content/reader.js) instead of Mozilla Readability. Simpler, no external dependency, full control over extraction logic.
- **On-demand content script injection** - Scripts injected via scripting API only when user activates. Zero performance impact on pages where Read Aloud isn't used.
- **Minimal permissions** - storage + activeTab + scripting. No `<all_urls>`, no `tabs`.
- **Web Speech API only** - All TTS processing is local via browser-native SpeechSynthesis. No server, no data collection.

### KI Compliance Checklist
- [x] KI-001: No white text on --ls-pink-accent (using --ls-pink-deep for buttons)
- [x] KI-005: popup.html has role="dialog" with aria-labelledby + aria-describedby
- [x] KI-006: All interactive elements have :focus-visible rules
- [x] KI-007: All buttons and controls have min-height: 32px
- [x] KI-008: prefers-reduced-motion media query in popup.css and highlighter.css
- [x] KI-011: No innerHTML usage (DOM API methods only)
- [x] KI-012: All storage uses chrome.storage.local consistently
- [x] KI-013: Theme dropdown has aria-expanded + aria-haspopup
- [x] KI-015: Dynamic content has aria-live="polite" (progress, stats, status)
- [x] KI-016: All inputs have aria-label attributes
- [x] KI-020: No setTimeout for storage writes in service worker
- [x] KI-021: No empty catch blocks (all log with context)
- [x] KI-026: No CDN font links (using local lovespark-fonts.css)
- [x] KI-027: CSP in manifest.json
- [x] KI-029: No setInterval in content scripts
- [x] KI-031: sendMessage wrapped in try/catch (sendBg helper, safeSendMessage pattern)


## 2026-03-28: Fleet-wide automation regression — broken CSS variables + missing footers

**Problem:** A post-swarm-audit automation run injected `lovespark-tokens.css` and `lovespark-base.css` into popup.html, and replaced `--ls-pink-accent` with undefined `--ls-btn-bg` in popup.css. This broke toggle colors (rendered transparent) and changed disabled opacity from 0.4 to 0.9. Footer buttons were also missing from 26 extensions.
**Root cause:** Batch automation (`sync-shared-lib.sh` or swarm pass) overwrote extension CSS without validating variable definitions. The `--ls-btn-bg` variable was never defined in any CSS file.
**Fix:** Reverted all 76 git repos to last committed state. Fixed 3 extensions (cookie-nuke, breathe, planner) that had the bug baked into commits. Added footer buttons (LoveSpark Suite, Ko-fi, Report a Bug) to all 26 missing extensions. Updated shared lib footer to make LoveSpark Suite a proper link to lovespark.love. Deployed `guard-fleet-sync.sh` — 4-gate pre-sync validator that blocks automations introducing undefined CSS variables.
**Files:** popup.css, popup.html, lib/lovespark-footer.js, lib/lovespark-footer.css
**Commit:** fleet-wide fix, multiple commits

## 2026-07-08: Undisclosed dirty tree reconciliation (fleet unit F-readaloud)

**Problem:** Repo had 71 modified/untracked entries sitting uncommitted on `security/cso-hardening-2026-06-26` — never pushed, never logged. Included shared-lib drift, a genuine missing-asset bug, and a full unshipped CWS submission package.
**Root cause:** Prior sessions ran `sync-shared-lib.sh`, the icon/screenshot generator, and `marketing-asset-generator.py` but never committed the results before the session ended.

**ITER-002 — shared-lib footer/theme drift:** `lib/lovespark-footer.css` (suite-btn hover was `opacity: 0.75` instead of canonical `text-decoration: underline`) and `lib/lovespark-theme.js` (still read a legacy `darkMode` storage key canonical had dropped) had drifted from `Extensions/infrastructure/lovespark-shared-lib/`. Fix: synced both files byte-for-byte with canonical. Commit `3006fea`.

**ITER-003 — token contrast drift:** `lib/lovespark-tokens.css` was missing three canonical WCAG contrast fixes (KI-002/003/004: `--ls-text-muted`, `--ls-glass-border`, `--ls-text-dark`). Fix: synced to canonical. Commit `f2eebe6`.

**BUG-004 — missing local font assets (real bug, not drift):** `popup.html` has linked `lib/lovespark-fonts.css` since the initial commit (`512568d`, per KI-026 "no CDN font links") but `lib/lovespark-fonts.css` and `lib/fonts/*.woff2` were never added to git. The popup has silently 404'd on every custom font since day one and fallen back to system fonts. Fix: added both, synced from canonical shared-lib; bumped manifest to v1.0.33 (rule #9). Commit `a0afbb3`.

**ITER-005 — unshipped CWS submission package:** `SUBMIT.md` and `cws-shots/` (5 localized + 5 global screenshots, 2 promo tiles) were generated by `marketing-asset-generator.py` per CLAUDE.md rule #14 but never committed. Fix: committed, matching the convention already established in `focus-blossom` and `lovespark-brain-dump`. Commit `456165a`.

**Known-dirty, left undone (documented, not reconciled):** `ls-check .` reports `BRAND-TOKEN-DRIFT: Tokens drifted — shared lib CSS differs from generated (fix: generate-tokens.py then sync-shared-lib.sh)`. This is **pre-existing and fleet-wide** — `ls-check .` in `focus-blossom` reports the identical failure. It points at the canonical `lovespark-tokens.css` generator (`Extensions/infrastructure/lovespark-shared-lib/`) being out of sync with its own token source, which is outside this repo's scope to fix (this repo already matches canonical as of ITER-003 above). Left as-is; do not attempt to fix from inside this repo.

**Discarded, not committed:** `icons/icon-128.png.bak`, `icons/icon-16.png.bak`, `icons/icon-48.png.bak` — leftover pre-fix icon backups from the `2d1c0f3` icon-generation script. Kept on disk, added `*.bak` to `.gitignore` (not committed) since git history already has the pre-fix icons via `2d1c0f3`'s parent commit.
**Files:** lib/lovespark-footer.css, lib/lovespark-theme.js, lib/lovespark-tokens.css, lib/lovespark-fonts.css, lib/fonts/*, manifest.json, SUBMIT.md, cws-shots/*, .gitignore
**Commits:** 3006fea, f2eebe6, a0afbb3, 456165a
