# Changelog

Entries from 1.0.30 on are rebuilt from the git history of `neurodivergent/lovespark-read-aloud` and `BUGS_AND_ITERATIONS.md` (2026-12-05). Where the history does not say which version a change shipped in, the entry says so instead of guessing.

## [Unreleased]

### Changed
- Shared library synced from the fleet's canonical copy (2026-12-05, commit `cacb062`): keyboard-operable theme menu, 32 px footer buttons side by side, reduced motion and the local-day helper in `lib/lovespark-base.css`, `-footer.css`, `-footer.js`, `-popup.js`, `-stats.js`, `-theme.js`. The manifest was not bumped in that commit, so these files are not yet in a numbered version.

## [1.0.33] - 2026-07-08

### Fixed
- Bundled fonts: `popup.html` had linked `lib/lovespark-fonts.css` since the first build, but that file and `lib/fonts/*.woff2` were never added, so the popup fell back to system fonts. Both added from the shared library (BUG-004).
- Text contrast: `lib/lovespark-tokens.css` synced with the shared library's three WCAG contrast fixes (`--ls-text-muted`, `--ls-glass-border`, `--ls-text-dark`) (ITER-003; committed while the manifest said 1.0.32, so first in 1.0.33).
- Footer and theme script synced with the shared library: the Suite button hover is an underline instead of an opacity fade, and the theme script no longer reads the old `darkMode` key (ITER-002; likewise first in 1.0.33).

## [1.0.32] - 2026-06-26

### Changed
- New functional toolbar icon (16, 48, 128 px).
- Chrome Web Store listing text and privacy policy added (`CWS-LISTING.md`, `PRIVACY.md`; not part of the package).

## [1.0.1] – [1.0.31] - 2026-03-28 to 2026-06-26

Versions not recorded per change: the manifest went from 1.0.0 straight to 1.0.30 in the commit that added `font-src 'self'`, and 1.0.31 has no commit of its own in this history.

### Added
- Footer with LoveSpark Suite, Ko-fi and Report a Bug buttons (2026-03-28).

### Security
- `font-src 'self'` added to the extension pages' Content Security Policy, so only the bundled fonts can load (in 1.0.30).

## [1.0.0] - 2026-03-25

### Added
- Text-to-speech for any webpage using Web Speech API
- Sentence-by-sentence highlighting with auto-scroll
- ADHD speed presets: Chill (0.8x), Flow (1.0x), Turbo (1.5x), Hyperfocus (2.0x)
- Reading position memory per page (resume where you left off)
- Voice selector with all system voices
- Transport controls: play/pause, previous, next, stop
- Progress bar with sentence counter
- Daily and total reading statistics
- Keyboard shortcut: Alt+Shift+R to toggle reading
- 4 themes: Retro Pink, Dark Noir, Warm Beige, Cool Slate
- Full WCAG 2.1 AA accessibility (contrast, keyboard nav, ARIA, reduced motion)
- Privacy-first: all processing local, no data collection
