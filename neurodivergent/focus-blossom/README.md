# Focus Blossom

Grow a pixel garden by blocking distracting sites. Part of the LoveSpark Suite.

- Free, open-source, MIT licensed
- No ads, no tracking, local storage only
- 4 themes: Retro Pink, Dark, Beige, Slate

## How it works
- Add a site in the popup and it is blocked (a browser `declarativeNetRequest` rule for that domain and its subdomains). Visiting it shows its garden instead.
- Each blocked site grows its own garden through five stages (seed, sprout, bud, bloom, garden). The more sites you block, the faster they all grow (up to 2.5x).
- Unblocking costs half the garden's growth. How hard it is to unblock is your choice in Settings:
  - **Low**: one confirmation.
  - **Medium**: wait 10 seconds.
  - **High** (default): wait 30 seconds and type the domain.
- The friction is enforced by the service worker, not only by the page: the popup's Unblock button opens the same friction dialog, a blocked garden cannot be removed until it is unblocked, a backup import cannot lift a block that is on, and choosing a lower friction level takes effect after a 10-minute cooling-off (raising it is instant).
- Export and import your gardens as JSON in Settings.

## Install
Load unpacked from Chrome `chrome://extensions`, or install via Chrome Web Store.

## Privacy
All garden data stays in `chrome.storage.local` and never leaves your device. While an unblock dialog is open, the time it opened is kept in `chrome.storage.session` (cleared when the browser closes). See [PRIVACY.md](PRIVACY.md).
