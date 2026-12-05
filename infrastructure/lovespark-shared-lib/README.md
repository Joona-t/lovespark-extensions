# LoveSpark Shared Lib

The canonical source of truth for every visual/behavioral primitive shared across the
LoveSpark extension fleet: theme system, footer, popup animation helpers, stats
tracking, and the CSS design tokens that give every extension the same "bubblegum glass-sticker"
look. **Every extension's `lib/` directory is a byte-identical copy of a subset of the files
in this repo.**

This repo has none of its own UI to run — it exists purely to be copied from.

## The sync contract

1. **This repo is the only place you edit these files.** Never hand-edit a copy inside an
   extension's `lib/` directory — those edits get silently overwritten (or silently ignored)
   the next time a sync runs, and they never propagate to any other extension.
2. **Fixes/changes land here first**, get committed to `main`, then propagate outward via
   `scripts/sync-shared-lib.sh` (canonical location: `Claude x LoveSpark/scripts/sync-shared-lib.sh`).
   The sync script copies each file in `SHARED_FILES` from this repo into every extension under
   `Extensions/` that has a `manifest.json`, with local-modification detection (it warns instead
   of clobbering unless `--force` is passed) and an md5 checksum verification pass after copying.
3. **Drift is caught, not assumed away.** `ls-check`'s `BRAND-LIB-SYNC` check (in
   `lovespark-a11y-toolkit`) md5-diffs every extension's `lib/*.css`/`lib/*.js` against this
   repo's copies on every run and fails loudly if they differ or if this repo itself can't be
   located — it does not silently skip.

### Why this matters — the March 2026 incident

A one-line `--ls-btn-bg` token fix landed here but was never synced back out. Nine extensions
kept running the stale, pre-fix token for weeks because nothing was checking for drift — the
CSS-token-drift detector that was supposed to catch this (`audit-contrast.py`) had a silently
broken path (`CSS_FILE` resolved to a location one directory short of this repo after a repo
extraction, so it permanently fell back to hardcoded values and never actually compared
anything). See `BUGS_AND_ITERATIONS.md` in this repo and in `lovespark-a11y-toolkit` for the
full account and the fix (KI-037).

## File inventory

| File | Purpose |
|---|---|
| `lovespark-tokens.css` | **The actual color/spacing design tokens** (`--ls-*` CSS custom properties) for all 4 themes (bubblegum/retro, dark, beige, slate). This is what `audit-contrast.py` parses for live WCAG contrast checking — not `lovespark-base.css`. |
| `lovespark-base.css` | Component/utility CSS (glass cards, buttons, theme dropdown, focus rings) built on top of the tokens above. |
| `lovespark-fonts.css` | `@font-face` declarations for the bundled webfonts in `fonts/`. |
| `lovespark-theme.js` | Theme dropdown UI + `LoveSparkTheme.init()` — reads/writes `chrome.storage.local` theme preference, applies `body.theme-*` classes. Since 2026-12-05 `init()` makes the dropdown a WAI-ARIA menu button (see below). |
| `lovespark-footer.js` / `lovespark-footer.css` | Shared footer: LoveSpark Suite link, Ko-fi button, "Report a Bug" link. Every link is a 32 px minimum target, 8 px apart, and wraps at 320 px. Works without `lovespark-base.css`. |
| `lovespark-popup.js` | Popup interaction helpers: `animateCount()` (shows the final number at once under reduced motion), `pop()`, `rotateMessages()`. |
| `lovespark-stats.js` | `LoveSparkStats`: `todayStr()` (UTC date), `checkDailyReset()`, debounced stat accumulator. `LoveSparkDay`: `todayKey()` and `isNewLocalDay()` for the local calendar day (see below). |
| `lovespark-badge.js` | Extension badge text/color management. |
| `lovespark-lifecycle.js` | `initDefaults()`, `setupMessageHandler()` — install/update lifecycle boilerplate. |
| `fonts/` | Bundled `.woff2` webfonts (Atkinson Hyperlegible, Comfortaa, DM Mono, Lexend, Lora, Orbitron, Playfair Display, Press Start 2P, Rajdhani) referenced by `lovespark-fonts.css`. Never fetched from a CDN — CLAUDE.md rule requires all fonts bundled locally. |
| `demo/` | Demo pages for the headless probes (`tools/fleet-test/probe_sharedlib.py`): a popup using the theme menu and footer, and a page that loads only the footer CSS. Never synced into an extension. |

Not every extension uses every file — trim unused files deliberately and document the trim in
that extension's own `BUGS_AND_ITERATIONS.md` (several extensions already do this; see
`lovespark-cookie-nuke` for the documented pattern). What `sync-shared-lib.sh` and
`ls-check`'s `BRAND-LIB-SYNC` check both guarantee is: **whatever files an extension *does*
have in `lib/`, byte-match this repo's copies.**

## Consuming this in a new extension

```bash
mkdir -p my-new-extension/lib
bash "Claude x LoveSpark/scripts/sync-shared-lib.sh"
```

Then reference only the files your `popup.html` actually needs — the `BRAND-DEAD-LIB` check in
`ls-check` flags unreferenced files so unused ones can be trimmed before shipping.

## Verifying sync status

```bash
# Dry run — see what's out of sync without touching anything
bash "Claude x LoveSpark/scripts/sync-shared-lib.sh" --dry-run

# Force-overwrite local extension copies with canonical (loses local edits)
bash "Claude x LoveSpark/scripts/sync-shared-lib.sh" --force

# Per-extension drift check (md5-diffs against this repo)
ls-check <extension-path> --only brand
```

`LOVESPARK_SHARED_LIB` env var overrides where `ls-check`/`audit-contrast.py` look for this
repo, for anyone running the toolkit from a non-standard checkout location.

## Theme menu (`LoveSparkTheme.init()`)

The markup stays as it always was (`#themeToggle` button, `#themeMenu` with a
`.theme-dropdown-header` reading "Change Theme" and `.theme-option` buttons carrying
`data-theme`). `init()` adds the rest, so no popup has to change its HTML:

- the trigger gets `aria-haspopup="menu"`, `aria-controls`, and `aria-expanded`, which
  follows every open and close; its accessible name is "Change Theme: <current theme>";
- the menu gets `role="menu"`, each option `role="menuitemradio"` with `aria-checked`;
- Enter or Space on the trigger opens the menu and focuses the current theme; ArrowDown
  opens it too (ArrowUp: last theme); ArrowUp/ArrowDown/Home/End move; Enter or Space
  selects; Escape closes and returns focus to the trigger; Tab or a click outside closes;
- the menu opens downward (`top: calc(100% + 4px)`) at `z-index: 100`. It is a dropdown:
  the trigger never cycles themes.

Popups that wire their own theme menu instead of calling `init()` do not get this.

## Local day (`LoveSparkDay`, in `lovespark-stats.js`)

`new Date().toISOString().slice(0, 10)` (and `LoveSparkStats.todayStr()`) is the UTC
date, so a "today" counter built on it resets at UTC midnight: 02:00 in Finnish winter,
03:00 in summer. For anything a person reads as "today", use the local day:

```js
// service worker: importScripts('lib/lovespark-stats.js');  popup: <script src="lib/lovespark-stats.js">
const today = LoveSparkDay.todayKey();               // '2026-12-06', local calendar date
if (LoveSparkDay.isNewLocalDay(data.lastResetDate)) { // stored key is another day (or missing)
  await chrome.storage.local.set({ blockedToday: 0, lastResetDate: today });
}
```

It lives in `lovespark-stats.js` because that file is already loaded where day counters
are kept: by service workers through `importScripts` and by popups through a `<script>`
tag (113 extensions ship it), so no extension needs a new file. `todayStr()` and
`checkDailyReset()` are unchanged (still UTC) so stored keys written by them keep
working; an extension moves over by switching its own reset code to `LoveSparkDay`,
which on the first local day after the switch resets the counter once.

## Mascot

This library does not ship or reference a mascot image; each extension carries its own
`mascot.png` (brand rule: alt text "Sparky — LoveSpark mascot"). The
`demo/mascot-demo.png` file is a 96x64 copy used only by the demo pages.

## Reduced motion

Every transition and animation defined here is switched off under
`prefers-reduced-motion: reduce`: `lovespark-base.css` has a global rule, and
`lovespark-footer.css` switches off its own transitions because some popups load it
without `lovespark-base.css`.

## Checking it

```bash
cd tools/fleet-test
python locked.py probe_sharedlib.py             # this library
python locked.py probe_sharedlib.py --use DIR   # another copy, e.g. from git archive HEAD
```

## License

MIT — see `LICENSE`.
