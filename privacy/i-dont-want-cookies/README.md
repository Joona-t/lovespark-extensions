# Cookie Banner Blocker | LoveSpark

Hides cookie banners and consent overlays and keeps the page scrollable underneath. If you want, it can also click "Reject All" for you. Everything happens inside your browser.

Part of the [LoveSpark Suite](https://github.com/Joona-t) — free, open-source browser extensions for a calmer internet.

## What it does

1. **Hides consent banners** — a stylesheet injected at `document_start` (`content-styles.css`) hides the banners of the common consent platforms (Cookiebot, OneTrust, Quantcast, TrustArc, Didomi, iubenda, Osano, Complianz and others) before they paint. A content script (`content.js`) catches banners that a page adds later and counts what was hidden.
2. **Keeps pages scrollable** — many banners lock the page's scrolling while they are open. `consent-scroll.js` undoes that lock only while a banner this extension hid is present, and puts the page's own values back when it is gone.
3. **Auto-decline (off by default)** — when switched on, the extension looks for a reject button only inside the consent box it hid, never across the whole page, and clicks it.

## How to use

- **Popup:** the main switch turns blocking on or off. "☆ Allow" lets cookie banners show on the current site. "Auto-decline cookies" turns on the reject click. The counters show banners hidden today and in total. "Change Theme" picks Retro Pink, Dark, Beige or Slate.
- **Settings page** (⚙️ Settings in the popup): the same switches, the list of allowed sites (add, remove, import from a .txt or .json file, export as JSON), export of the two counters as CSV, and a reset for them.

## Permissions

- `storage` — save the switches, the allowed sites and the two banner counters on your device
- `alarms` — reset the "hidden today" counter once a day
- Host access to all sites (`<all_urls>`) — the stylesheet and content script have to run on every site, because any site can show a cookie banner

## Install

- Chrome Web Store: listed as "Cookie Banner Blocker - LoveSpark"
- Manual: open `chrome://extensions`, turn on Developer mode, click "Load unpacked" and choose this folder

## Privacy

- No data collection, no analytics or telemetry
- Nothing is sent anywhere: the extension makes no network requests
- Settings, allowed sites and the two counters stay in `chrome.storage.local`; no per-site history is kept
- Open source (MIT)

## License

MIT — see [LICENSE](LICENSE)
