# Pink Anti-Doomscroll | LoveSpark

Gentle doomscroll awareness for Twitter/X, Reddit and Facebook. When you have been scrolling without a break for a while, the page gets a soft pink tint, a whispered nudge and Sparky; stop for a moment and it fades away with a few sparkles. Nothing is blocked and nothing leaves your browser.

Part of the [LoveSpark Suite](https://github.com/Joona-t) — free, open-source browser extensions for a calmer internet.

## What it does

- **Counts continuous scrolling, not time on the site.** Only actual scrolling adds up (each scroll step counts at most half a second), and idle gaps take time back off, so reading a post does not trigger a nudge.
- **Nudge**: after the threshold for your mode, a light pink tint covers the page with a short message such as "Pause. Breathe." or "The feed will wait for you.", and the Sparky mascot appears.
- **Focus gauge**: if you keep scrolling past a second, longer threshold, a small gauge appears and fills as you go on.
- **Pause**: stop scrolling for 10 seconds and the tint, message and gauge soften and fade out; when they are gone it counts as a pause, with sparkles (switchable).
- **Modes** set the thresholds and tint strength:
  - Gentle: nudge after 60 s, gauge after 120 s, faintest tint
  - Standard: nudge after 45 s, gauge after 90 s
  - Firm: nudge after 20 s, gauge after 45 s, strongest tint
- **Snooze** for 10 minutes from the popup, a main on/off switch, and a switch per site.
- **Stats**: nudges and pauses today and in total.
- **Four themes** (Retro Pink, Dark, Beige, Slate) from the "Change Theme" menu in the popup.

## How to use

1. Install, then browse x.com / twitter.com, reddit.com or facebook.com as usual.
2. Click the toolbar icon to pick a mode, turn sites or sparkles on and off, snooze for 10 minutes, or see your nudge and pause counts.

## Permissions

- `storage` — save your settings (on/off, sites, mode, sparkles, snooze time, theme) and the nudge and pause counts on your own device (`chrome.storage.local`)
- Content scripts on `x.com`, `twitter.com`, `reddit.com` and `facebook.com` only — they watch the page's scroll position to count continuous scrolling and draw the tint, message, gauge and mascot on top of the page. Besides the scroll position they read only the site's host name, to apply that site's switch; they do not read posts, text, forms or page addresses.
- `media/mascot.png` is a web-accessible resource on those four sites, so the content script can show Sparky on the page.

## Install

- Chrome Web Store: listed as "Pink Anti-Doomscroll"
- Manual: open `chrome://extensions`, turn on Developer mode, click "Load unpacked" and choose this folder

## Development

- Icons: `python3 generate_icons.py` (Pillow) writes `icons/icon-16.png`, `-48` and `-128`.
- Tests: `node --test "tests/**/*.test.js"` (the theme menu's `aria-expanded` follows the menu in every open and close path).
- Firefox: `manifest.json` keeps the `browser_specific_settings.gecko` block.

## Privacy

- No data collection, no analytics or telemetry
- Nothing is sent anywhere: all processing happens locally
- Scroll tracking stays in memory; only the settings and the nudge and pause counts are stored, in `chrome.storage.local`
- Open source (MIT)

## License

MIT — see [LICENSE](LICENSE)
