# Bugs & Iterations

<!-- Format:
## YYYY-MM-DD: Short Title

**Problem:** What went wrong or needed changing
**Root cause:** Why it happened
**Fix:** What was done to resolve it
-->

## 2026-12-05 — Footer one row shorter: Ko-fi and bug buttons side by side

**Problem:** After the 32 px footer targets (entry below) were synced to the fleet, the
sweep's popup sizes showed every popup about 26 px taller. Sixteen popups that were
already over Chrome's 600 px popup limit got taller, and four more crossed it
(`lovespark-yt-shield` 626 px, `lovespark-dark-mode` 619, `lovespark-utm-stripper` 602,
`lovespark-download-guard` 602). The footer alone measured 177 px.
**Root cause:** The footer is a column: suite link, Ko-fi button, bug button, credit.
Making each link 32 px tall added the height three times. The before/after comparison
of the sync counted small targets, overlaps and errors, not popup height, so it did not
show this; it was found by reading the popup sizes afterwards.
**Fix:** `lovespark-footer.js` wraps the Ko-fi and bug buttons in
`<div class="ls-footer-actions">`; `lovespark-footer.css` lays that out as a wrapping row
(8 px gap) and trims the two buttons' side padding by 2 px so they share a row at 320 px
too. Footer height 177 px -> 137 px at 320 and 360 px (about 151 px before the 32 px
targets), so popups end up shorter than before today's changes. A footer written by hand
without the wrapper keeps the column layout.
**Check that fails on it:** `tools/fleet-test/probe_sharedlib.py footer` now also requires
the two buttons on one row at 320 and 360 px. DEFECT on the library as it was ("Ko-fi and
bug buttons stacked (footer 177 px tall)"), OK after; all five library probes OK.

## 2026-12-05 — Footer targets, theme-menu keyboard and ARIA, local day, reduced motion (store audit Phase 3)

**Problem:** The store audit of December 2026 (`docs/store-audit-2026-12/research.md`
section 5, "Across the fleet"; plan Phase 3 items 2, 3 and 5) found, in a headless
browser: the three footer links measured 120x18, 154x28 and 126x28 px (under the 32 px
target rule); the theme menu had no `aria-haspopup`/`aria-expanded`, no keyboard path
(Enter opened it but focus stayed on the trigger, arrow keys did nothing, Escape did
nothing); "today" counters reset at UTC midnight because the only day helper,
`todayStr()`, is the UTC date; and `.ls-suite-btn` kept its 0.2 s transition under
reduced motion on pages that load the footer CSS without `lovespark-base.css`.

**Root cause:** The footer links were inline text and small pills with no minimum height.
`LoveSparkTheme.init()` only toggled a class on click; ARIA and keys were left to each
popup, and most never added them. No local-day helper existed. The footer's own
reduced-motion rule listed two of its three links.

**Fix:** `lovespark-footer.css`: the three links are `inline-flex` boxes with
`min-height: 32px`, `max-width: 100%` and wrapping labels (the 8 px column gap already
separates them); its reduced-motion rule covers all three. `lovespark-theme.js`: `init()`
adds the menu-button ARIA and the APG keyboard model, keeps `aria-expanded` in sync, closes
on Escape (focus back to the trigger), Tab and outside click; `apply()` keeps the trigger's
name "Change Theme: <theme>" and `aria-checked` current. `lovespark-base.css`: focused menu
items get the hover background. `lovespark-stats.js`: new `LoveSparkDay.todayKey()` /
`isNewLocalDay()`; `todayStr()` unchanged. `lovespark-popup.js`: `animateCount()` shows the
final number at once under reduced motion. Every existing class, id, function and
behaviour is kept; no extension needs a new file or tag. New `demo/` pages for the probes.

**Verified:** `tools/fleet-test/probe_sharedlib.py` (headless Chromium, 320 and 360 px):
5 DEFECT on the library from `git archive HEAD`, 5 OK on this one (footer targets and
gaps, menu ARIA, keyboard path, reduced motion, local day at 23:30 UTC in Helsinki). The
two consumers named in the task (Reddit Ad Blocker, Are You Cooked) were copied, given
these files, and swept with `sweep.py`.

**Not done here:** syncing into the extensions' `lib/` copies (a separate step), moving
any extension's day counter to `LoveSparkDay`, and the mascot (this library ships none).

---

## 2026-07-08 — Canonical repo shipped with no README/LICENSE/BUGS log (BUG-001 / KI-037)

**Problem:** This repo — the single canonical source every extension's `lib/` directory is
copied from — had no `README.md`, no `LICENSE`, and no `BUGS_AND_ITERATIONS.md`, despite
being flagged as the fleet's single most-repeated audit finding (shared-lib drift confirmed
in 20+ extensions across 6 independent audit batches).

**Root cause:** Two compounding gaps. (1) This repo was never given the standard governance
docs when it was extracted into its own repo. (2) The instrument meant to catch downstream
drift — `lovespark-a11y-toolkit`'s `audit-contrast.py` and `ls-check.py` — was itself silently
broken: `CSS_FILE`/`SHARED_LIB` path resolution was a single hardcoded "one directory up" path
that stopped resolving to this repo the moment the toolkit was extracted into its own repo
(`Apps & Tools/lovespark-a11y-toolkit` sits *two* levels below `Claude x LoveSpark`, not one).
`audit-contrast.py` silently fell back to hardcoded token values every run; `ls-check`'s
`BRAND-LIB-SYNC` check silently skipped every file comparison (`canonical.exists()` was always
`False`) and reported a false "matches canonical" pass on every extension, healthy or not.
Digging further, even the file target was stale: color tokens live in `lovespark-tokens.css`,
not `lovespark-base.css` — a later shared-lib split the checker was never updated for, so even
with the path fixed it was parsing 0 tokens from the wrong file.

Direct real-world consequence: the March 2026 `--ls-btn-bg` regression shipped stale button
styling to 9 extensions simultaneously, and nothing caught it because the drift detector had
been dark since the repo extraction.

**Fix:**
- Added this `README.md` documenting the sync contract (this repo is edit-of-record; extension
  `lib/` copies are sync targets, never hand-edited; `sync-shared-lib.sh` propagates changes;
  `ls-check --only brand` verifies).
- Added `LICENSE` (MIT, matching the rest of the LoveSpark suite).
- Added this `BUGS_AND_ITERATIONS.md`.
- Fixed in `lovespark-a11y-toolkit` (and ported to the canonical `Claude x LoveSpark/scripts/`
  copies): `find_shared_lib()` now walks up from the script's own location until it finds
  `Extensions/infrastructure/lovespark-shared-lib`, with a `LOVESPARK_SHARED_LIB` env var
  override, so resolution survives future repo moves instead of assuming a fixed depth.
  `CSS_FILE` now targets `lovespark-tokens.css` (verified live: went from "0 tokens loaded,
  silent hardcoded fallback" to "46 tokens loaded, real drift detected"). `BRAND-LIB-SYNC` now
  fails loudly instead of silently passing when the canonical directory can't be resolved.
- Added a new rule-#10 grep-gate check (`QUAL-PAID-API`) to `ls-check` in the same pass, since
  it shares the same "instrument was supposed to catch this class of defect and didn't" shape.

**Prevention:** `ls-check`'s own test suite should grow a fixture asserting `find_shared_lib()`
resolves correctly from an arbitrarily nested repo layout (not just the current one), so a
future repo move can't silently reintroduce this exact bug a second time.

---

## 2026-07-08 — Canonical lovespark-tokens.css fails its own contrast gate (BUG-002 / KI-002, KI-003, KI-004)

**Problem:** This repo's own canonical `lovespark-tokens.css` — the single source every
extension's theme colors derive from — failed 3 of the checks in `audit-contrast.py`,
blocking the fleet CWS upload pipeline (which gates on a clean contrast audit): beige
hint-text at 0.8 opacity (4.26:1), slate muted-text on glass-strong (4.17:1), and slate
slider-thumb on track (2.65:1) — all below their WCAG 2.1 thresholds (4.5:1 text / 3:1 UI).
Documented for months in KI-002/003/004 but never landed in the token file itself.

**Root cause:** The fix direction was documented (`~/.claude/docs/memory/known-issues.md`
KI-002/003/004, `~/.claude/docs/memory/color-decisions.md`) but nobody had actually edited
`lovespark-tokens.css` with the corrected values — the KI entries described the target
ratios and candidate fixes, not applied code.

**Fix:** Adjusted three token values in `lovespark-tokens.css`, computed with the exact WCAG
2.1 relative-luminance formula `audit-contrast.py` uses, verified via
`python3 "Claude x LoveSpark/scripts/audit-contrast.py" --verbose --history`:

| Theme | Token | Before | After | Check | Before ratio | After ratio |
|-------|-------|--------|-------|-------|--------------|-------------|
| Beige | `--ls-text-dark` | #5C4A2A | #564424 | Hint text (0.8 opacity) on glass | 4.26:1 FAIL | 4.54:1 PASS |
| Slate | `--ls-text-muted` | #9A9A9A | #A8A8A8 | Muted text on glass-strong | 4.17:1 FAIL | 4.93:1 PASS |
| Slate | `--ls-glass-border` | #4A4A4A | #3E3E3E | Slider thumb on track | 2.65:1 FAIL | 3.19:1 PASS |

All other checks that use these three tokens (body text, dropdown text, muted-on-glass,
focus-ring-on-bg/glass, title overrides) already had margin above threshold and only
improved or stayed flat — no regressions. Full audit went from 77/80 to **80/80 checks
passing, exit code 0**, across all 4 themes (retro 19/19, dark 19/19, beige 21/21, slate
21/21). Updated KI-002/003/004 in `known-issues.md` to RESOLVED with these before/after
ratios, and refreshed the Beige/Slate token tables + Universal Dangerous Pairings in
`color-decisions.md` to match.

**Note on the beige fix:** the audit's "hint text" check simulates `--ls-text-dark` at 0.8
opacity as a generic proxy for real hint-text CSS in consuming extensions (out of this
repo's scope). Darkening the canonical `--ls-text-dark` token raises the floor for every
consumer without touching extension code, but the KI-004 prevention rule (extensions should
prefer `--ls-text-muted` or opacity ≥0.85 for hint text, not opacity-reduced `--ls-text-dark`)
still stands.

**Prevention:** The checker itself was never weakened — this was a token-only fix. Any future
theme token change must run `audit-contrast.py --verbose --history` before commit; `--history`
now has a green baseline (2026-07-08) so any new regression trips the "REGRESSIONS DETECTED"
block on the next run.

---

## 2026-07-09 — Token pipeline reconciled: canonical CSS is now regenerable from tokens.json (ITER-003)

**Problem:** The design-token generator (`Claude x LoveSpark/design-tokens/`) last really
regenerated 2026-03-23; this canonical `lovespark-tokens.css` evolved by hand since (BUG-002's
KI-002/003/004 fixes plus four earlier hand-tuned values: retro `--ls-text-muted` #9e4d6e,
beige `--ls-pink-deep` #a86c56, slate `--ls-pink-deep` #e8926e, and beige's decoupled
`--ls-white`). ls-check's BRAND-TOKEN-DRIFT md5-compares generated vs canonical and failed
fleet-wide as a 1-fail residual in otherwise-green repos. Naive regeneration was impossible:
the generator derived `--ls-white` from `text.dark` (so the KI-004 fix would wrongly cascade),
couldn't emit the inline KI comments, and stamped a timestamp that made md5 comparison
unstable.

**Decision:** This hand-tuned canonical file (80/80 in `audit-contrast.py`) is the source of
truth. Its values were back-ported into `tokens.json` v1.1.0; the generator was extended
(commented-token form `{"value","comment"}`, theme-level `"white"` override, deterministic
no-timestamp output); two stale generator contrast pairings that the fleet gate of record
never checks (muted-on-raw-bg, white-on-pink-deep) were replaced with the gate's actual model
(muted on glass/glass-strong composited). Regenerated output is now byte-identical to this
file (md5 d027677ea65e507e85c9c6b50611aa17) — the only content change here is the header
(v1.1.0, timestamp line dropped); **zero visible theme colors changed**.

**Verification:** generator self-tests 27/27; generator contrast 24/24;
`audit-contrast.py --verbose --history` 80/80 (retro 19, dark 19, beige 21, slate 21, exit 0);
`sync-shared-lib.sh` propagated fleet-wide (guard green after fixing the 17 popup.html
duplicate/dead `lovespark-tokens.css` links flagged by Gate 4); `ls-check` on
lovespark-breathe (41 pass, 0 fail) and lovespark-task-anchor (42 pass, 0 fail) — the
BRAND-TOKEN-DRIFT residual is gone.

**Prevention:** Generated CSS carries no timestamp, so BRAND-TOKEN-DRIFT's md5 gate is stable
by construction; future token edits go through `tokens.json` → `generate-tokens.py` → sync.
The design-tokens pipeline itself is now version-controlled in `Joona-t/lovespark-suite`
(`design-tokens/`).

**Correction (2026-07-09, sweep session):** ITER-003 above described the 17 fixed HTML
references as "duplicate/dead" — the two focus-blossom ones were neither: that settings
page loads tokens.css directly as its ONLY token source (no base.css), and the "dead
link" impression came from a locally-deleted lib file the fleet sync later restored.
Those two removals were reverted (files match origin/main again); the fleet guard's
Gate 4 was refined to flag only true double-loads (suite BUG-003 / lovespark-suite PR #4).
The other 15 true double-loads landed as per-repo PRs in the 2026-07-09 sweep.
