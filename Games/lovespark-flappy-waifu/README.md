# Flappy Waifu | LoveSpark

A kawaii neon take on Flappy Bird with an anime bunny girl: progressive difficulty, combo streaks, near-miss "grazes", medals and a daily challenge. It runs entirely in your browser, with no ads and no data collection.

Part of the [LoveSpark Suite](https://github.com/Joona-t) — free, open-source browser extensions for a calmer internet.

## What it does

- **The game** opens in its own tab (`game.html`). Fly between the pipes; the sky changes colour as your score climbs (blue, orange, purple, magenta).
- **Medals** at 5, 15, 30, 50, 75 and 100 points (Bronze, Silver, Gold, Diamond, Crown, Ultra).
- **Combos and grazes**: passing close to a pipe counts as a Close call, a Graze or a Perfect, and earns hearts.
- **Daily challenge and streak**: one challenge a day for bonus hearts, a day streak with stamps, and streak shields that protect a missed day.
- **Mastery ranks** (Novice, Fledgling and up) from the total number of pipes you have passed.
- **Music** with a mute button in the game and a switch and volume slider on the settings page; the music pauses while the tab is hidden.
- **Four themes** (Retro Pink, Dark, Beige, Slate) from the "Change Theme" menu in the popup and on the game page; the settings page has its own light/dark button.

## How to use

1. Click the toolbar icon and press **Play Now**: the game opens in a new tab.
2. Press **Space**, the **Up arrow**, click or tap to flap. Press **START GAME**, or tap after a game over to retry.
3. The popup shows your best score, games played, best combo, the daily challenge and your streak. **Stats & Settings** opens the full statistics, the music settings and **Reset Stats** (asks before it deletes anything).

## Permissions

- `storage` — save your scores, statistics, streak, hearts, theme and music settings on your own device (`chrome.storage.local`)

No host permissions and no content scripts: the extension never runs on the websites you visit.

## Install

- Chrome Web Store: listed as "Flappy Waifu 💖"
- Manual: open `chrome://extensions`, turn on Developer mode, click "Load unpacked" and choose this folder

## Development

- Icons: `python3 generate_icons.py` (Pillow) writes `icons/icon16.png`, `icon48.png` and `icon128.png`.
- Browser tests (headless Chromium, from `tools/fleet-test` in this repo): `python locked.py probe_games.py flappy-medal flappy-streak flappy-day flappy-music-hidden flappy-music-memory flappy-loop` (medal challenge, streak hearts, local day, music in a hidden tab, music memory, frame loop).
- Firefox: `manifest.json` keeps the `browser_specific_settings.gecko` block.

## Privacy

- No data collection, no analytics or telemetry
- Nothing is sent anywhere: the game, its sounds and its fonts are all bundled in the extension
- Scores, statistics and settings stay in `chrome.storage.local`
- Open source (MIT)

## License

MIT — see [LICENSE](LICENSE)
