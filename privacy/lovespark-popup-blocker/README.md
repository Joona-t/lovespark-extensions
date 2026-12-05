# Popup Blocker | LoveSpark

Stops pop-up and pop-under windows that a page opens without your say, hides common ad boxes, and skips YouTube video ads. Everything happens inside your browser.

Part of the [LoveSpark Suite](https://github.com/Joona-t) — free, open-source browser extensions for a calmer internet.

## What it does

1. **Pop-ups** — a script that runs before any page script (`content-main.js`) decides each `window.open` call: one window per click or key press, a global rate limit, and checks for pop-unders and cross-site targets. A page cannot read or switch off this engine; the on/off answer comes from the extension's own isolated script (`content-general.js`).
2. **Ad networks** — a `declarativeNetRequest` ruleset (`rules.json`, 125 rules) blocks scripts, frames and requests from known pop-up and ad networks.
3. **Ad boxes** — `content-styles.css` hides common ad containers (AdSense and similar) by whole class names, so ordinary page parts with similar names are left alone.
4. **YouTube** — `youtube-styles.css` hides YouTube's ad overlays and slots; `content-youtube.js` mutes a video ad, moves it to its end and presses the skip button when one appears.

The switch in the popup turns all of it off ("Disabled"): the hidden boxes show again and pop-ups open as normal.

## How to use

Click the toolbar icon to open the popup. It shows how many pop-ups were blocked and how many YouTube ads were skipped, a switch to turn the blocker on or off, and "Change Theme" (Retro Pink, Dark, Beige, Slate).

## Permissions

- `declarativeNetRequest` — block requests to the pop-up and ad networks listed in `rules.json`
- `storage` — save the on/off switch, the theme and the two counters on your device
- Host access to all sites (`<all_urls>`) — the pop-up engine and the ad stylesheet have to run on every site, because any site can open pop-ups or show ads

## Install

- Chrome Web Store: listed as "LoveSpark Popup Blocker"
- Manual: open `chrome://extensions`, turn on Developer mode, click "Load unpacked" and choose this folder

## Privacy

- No data collection, no analytics or telemetry
- Nothing is sent anywhere: the extension makes no network requests of its own
- The switch, theme and counters stay in `chrome.storage.local`
- Open source (MIT)

## License

MIT — see [LICENSE](LICENSE)
