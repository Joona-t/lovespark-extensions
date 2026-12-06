# Changelog

All notable changes to Dreamy Garden are documented here.

## [1.0.33] - 2026-12-06

### Added
- Dreamy Garden v2 (DESIGN-v2.md): four modes on the start screen — Journey (12 stages in 4 biomes), Zen (no game over), Classic (unchanged) and Daily Dream (one garden per day).
- Biome mechanics: a wandering snail (Meadow), drifting lily pads (Moonlit Pond), sprouting crystals (Crystal Cave), paired portals (Starlight Clouds).
- Combos up to x5, golden and moon mushrooms, berry trails, and three new power-ups: Magnet, Slow-mo and Bloom.
- A garden of flowers that grows where you eat, and a butterfly transformation at length 20, 40, 60 …
- Petals, a Garden Shop with six caterpillar skins, and a Dream Journal of 15 achievements, all saved on your device.
- Swipe to steer; two quick turns in a row are both kept.
- Power-ups, the combo meter, the butterfly timer and event messages show in a row under the board, so they never hide a tile.

### Fixed
- Pausing no longer drains power-up timers (every game timer now runs on play time).
- Footer, score labels and the overlay hint meet WCAG AA contrast.

## [1.0.32] - 2026-12-05

### Fixed
- The game only draws while something moves: no redrawing on the idle start screen of every new tab, and a hidden tab pauses the run.
- Reduced motion turns off the canvas sparkles and pulses.
- Restarting right after dying is no longer covered by the old "Oh No" overlay.

### Added
- Sparky on the popup and the new-tab page.

Versions 1.0.11 to 1.0.31 are recorded in BUGS_AND_ITERATIONS.md.

## [1.0.10] - 2026-03-30

### Fixed
- Strict audit compliance — all 39 ls-check checks passing
- Shared lib synced to canonical source

### Added
- CWS screenshots and listing metadata
- BUGS_AND_ITERATIONS.md from git history

## [1.0.9] - 2026-03-29

### Fixed
- Security: bundled fonts locally, added CSP, fixed reliability issues (swarm audit)
- Replaced broken footer with LoveSpark shared footer
- Theme title text visibility on beige and slate themes
- Theme dropdown CSS styles

### Added
- Bug report button in shared footer
- Author credit and Ko-fi footer

## [1.0.8] - 2026-03-07

### Added
- Browser polyfill (browser-polyfill.min.js)
- MIT license

## [1.0.7] - 2026-03-04

### Changed
- Replaced theme cycling button with dropdown menu

### Fixed
- Production audit: gecko block, mascot, permissions, storage.local migration

## [1.0.6] - 2026-03-04

### Added
- i18n localization support (55 languages)

## [1.0.5] - 2026-03-04

### Added
- 4-theme system (dark/retro/beige/slate)

## [1.0.4] - 2026-03-04

### Added
- Dark mode toggle (LoveSpark Noir)

## [1.0.3] - 2026-02-25

### Fixed
- Removed unused storage permission (Chrome Web Store rejection fix)

## [1.0.0] - 2026-02-18

### Added
- Initial release — psychedelic caterpillar garden game
- New tab override with interactive garden
- LoveSpark popup with garden stats
