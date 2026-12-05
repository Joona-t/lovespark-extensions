# Link Cleaner - Remove URL Tracking | LoveSpark

Removes known tracking parameters (utm_source, fbclid, gclid and about 90 others) from the pages you open and the links on them. Everything happens inside your browser.

Part of the [LoveSpark Suite](https://github.com/Joona-t) — free, open-source browser extensions for a calmer internet.

## What it does

Two layers:

1. **Page loads** — a `declarativeNetRequest` rule removes tracking parameters from page and frame navigations (`main_frame`, `sub_frame`) before the request leaves the browser. A website's own background requests (fetch/XHR) and scripts are left alone, so sites that use a parameter name such as `si` or `pp` for their own purposes keep working.
2. **Address bar + links** — a content script removes tracking parameters from the address bar (keeping the page's own history state) and from every `<a>` link on the page, including links added later. Relative links stay relative to the page they are on, and the parameters that are kept keep their exact spelling.

A pause switch in the popup turns both layers off. Links a page adds later are cleaned in batches, at most every 100 ms.

## Tracking parameters removed (about 90)

- **Google Analytics/Ads:** utm_source, utm_medium, utm_campaign, gclid, dclid, gbraid, wbraid, and more
- **Facebook/Meta:** fbclid, fb_action_ids, fb_source, fb_ref
- **Microsoft/Bing:** msclkid
- **Social:** twclid (Twitter), li_fat_id (LinkedIn), igshid (Instagram), pin_unauth (Pinterest)
- **Email marketing:** Mailchimp, Bronto, Vero, Omnisend, MailerLite, Klaviyo, Brevo
- **Analytics:** HubSpot, Marketo, Drip, Openstat, Yandex, Wicked Reports
- **Affiliate:** Impact Radius, CJ, and generic campaign/partner IDs

The full list is in `rules.json` (network layer) and `content.js` (address bar and links); the two lists are the same.

## Permissions

- `declarativeNetRequest` — remove tracking parameters from page loads
- `storage` — save the pause switch and the local counter of removed parameters
- Host access to all sites (`<all_urls>`) — needed for the rule above to apply on every site, and for the content script that cleans the address bar and links

## Install

- Chrome Web Store: listed as "Link Cleaner - Remove URL Tracking | LoveSpark"
- Manual: open `chrome://extensions`, turn on Developer mode, click "Load unpacked" and choose this folder

## Development

- Icons: `python3 generate_icons.py` (Pillow) writes `icons/icon-16.png`, `-48` and `-128`.
- Browser tests (headless Chromium, from `tools/fleet-test` in this repo):
  - `python locked.py probes.py link-cleaner --link-cleaner ../../privacy/lovespark-link-cleaner` (relative links)
  - `python locked.py probe_oct_c.py lc lc-ui` (history state, the page's own requests, exact parameter bytes; popup keyboard theme menu, named switch, message rotation, observer batching, Firefox manifest block)
- Firefox: `manifest.json` keeps the `browser_specific_settings.gecko` block; a Chrome build strips it.

## Privacy

- No data collection, no analytics or telemetry
- Nothing is sent anywhere: all processing happens locally
- Settings and the counter stay in `chrome.storage.local`
- Open source (MIT)

## License

MIT — see [LICENSE](LICENSE)
