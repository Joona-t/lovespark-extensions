# Changelog

## [1.0.52] — 2026-12-05 — A block also holds in tabs that were already open

### Fixed
- **A site stayed usable in a tab that was already open on it** when it was blocked (from the popup or by importing a backup): the network rule only sees new page loads. At the moment a block comes on, the service worker now compares the host names of the open tabs with the block list once and sends matching tabs to the block page. Nothing is stored and tabs are not watched afterwards; the privacy policy says so.

## [1.0.51] — 2026-12-05 — Unblock friction enforced in the service worker

### Fixed
- **Friction could be skipped.** The popup's Unblock (one `confirm()` even on "high"), Remove on a blocked garden, lowering the friction level in Settings and a backup import all lifted a block without the wait or the typed domain. The service worker now decides: an unblock is accepted only after the blocked page's dialog has been open for the level's wait (10 s medium, 30 s high, with the domain typed on high); the popup's Unblock opens that dialog; Remove is refused while a garden is blocked; a lower friction level takes effect after a 10-minute cooling-off (raising it is instant); import is validated and merged in the worker and never lifts a block that is on.
- **Reopened friction dialog unblocked twice** (each opening added another Confirm listener: 75% growth lost, two gardens counted destroyed). Listeners are attached once; Cancel and Escape share one close that stops the timer.
- **Lookalike hosts were blocked**: rules now use `requestDomains` (x.com and its subdomains, not x.comcast.net); every rule is rebuilt on startup so old rules move over.
- **Invalid domains** (an empty key from a hand-edited backup became a rule matching every page) are dropped in the worker.
- The blocked page shows "This site is not blocked." instead of hanging on "Growing..." when the garden is gone.
- Popup stays within 520 px (the body scrolls); settings switches have accessible names; Settings link works from the keyboard; shared library files copied from infrastructure/lovespark-shared-lib (32 px footer links).
- Docs made true: medium friction is 10 s, the alarm periods, no "affirmation history", privacy policy version and notification wording.

## [1.0.48] — 2026-07-08 — Fleet token re-sync (P2-sync-3)

### Fixed
- Version bump only — shared-lib tokens were already synced to canonical (KI-002/003/004 contrast fix) in a prior commit; this entry closes the QUAL-CHANGELOG-DRIFT gap and rebuilds the store zips against the current version.

## [1.0.33] — 2026-04-19 — Ship Day

### Fixed (blockers before Chrome Web Store submission)
- **blocked.html now includes Sparky mascot** as a decorative top-left icon in the info panel (CLAUDE.md Rule 3 compliance).
- **`scripts/build-zips.sh` rewritten** to stage extensions via `rsync --exclude` instead of relying on `zip -x` (which had inconsistent recursive-exclusion behavior). The zip now correctly omits `_cws/`, `BUGS_AND_ITERATIONS.md`, `generate_*.py`, `.claude/`, `__pycache__/`, `node_modules/`, `*.md.bak`, `*.log`, and `.git/`. Drop in zip size: 4.1 MB → 1.3 MB.

### Added
- CWS listing assets generated via headless-Chrome screenshot pipeline (`_cws/*.html` + `_cws/mock.js`):
  - 3× 1280×800 screenshots (blocked hero, popup side-by-side, settings with feature sidebar)
  - 440×280 small promo tile
  - 1400×560 marquee promo tile

### Notes
- Known non-blockers tracked for follow-up: i18n coverage gap across 54 non-English locales, hardcoded English strings in HTML, ~1.1 MB of unreferenced files in `lib/`. None affect functionality or CWS approval.

---

## [1.0.32] and earlier
See `BUGS_AND_ITERATIONS.md` for detailed history prior to ship day.
