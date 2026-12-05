# Privacy Policy — Sponsor Skip for YouTube - LoveSpark

**Last updated:** December 5, 2026

## Summary

Sponsor Skip for YouTube - LoveSpark has no analytics, tracking, accounts, or developer-operated datastore. It stores the settings and operational records listed below locally on your device.

**What leaves your device:** when you open a YouTube video, the extension sends a hash prefix of that video's ID (the first four characters of its SHA-256 hash) and the names of the segment categories you have switched on to the SponsorBlock server at `sponsor.ajay.app`. SponsorBlock is a third-party service run by a separate project. Like any web request, it also lets that server see your IP address and browser type. Nothing else is sent, and nothing is sent to LoveSpark.

Sponsor Skip for YouTube - LoveSpark is not affiliated with, endorsed by, or sponsored by YouTube, Google or SponsorBlock.

## Data Storage

All data is stored locally using your browser's `storage.local` API:

- **Extension preferences** (enabled/disabled state, category toggles)
- **Skip statistics** (counters and time saved)
- **Skip receipts** (short random identifiers, category, duration, and date used to make Undo exact; receipts do not contain a video or channel ID and are capped locally)
- **Whitelists** (channel and video identifiers you explicitly add)
- **Segment cache metadata** (validated category/time ranges and fetch time; fresh for 24 hours and usable as an offline fallback for at most 7 days)

Cache keys are full SHA-256 hashes of the video ID plus active-category signature. This removes immediately readable video IDs from cache keys, but the keys are deterministic and are not anonymous against someone testing a known candidate video ID. Legacy cache keys containing plain video IDs are removed on startup.

These stored records are not sent to LoveSpark or any third party. The separate SponsorBlock lookup described below transmits only a short hash prefix.

## Network Requests

The extension makes requests to the [SponsorBlock API](https://sponsor.ajay.app) to fetch crowdsourced sponsor segment data for YouTube videos. To protect your privacy:

- Video IDs are **hashed with SHA-256** before being sent
- Only the first 4 characters of the hash are transmitted (a k-anonymity technique)
- The currently enabled SponsorBlock category names are sent as the request's category filter
- The prefix is derived from browsing activity, so Firefox declares the required `browsingActivity` data category
- No account information, analytics identifier, cookies, or full video ID is included
- As with any request to a web server, SponsorBlock's server can see your IP address, your browser's user agent and when the request was made; its handling of those is covered by SponsorBlock's privacy policy linked below

No other network requests are made by this extension.

## Permissions

| Permission | Purpose |
|---|---|
| `storage` | Save preferences, skip statistics/receipts, whitelists, and segment cache locally |
| `host_permissions` (youtube.com) | Detect sponsor segments during video playback |
| `host_permissions` (sponsor.ajay.app) | Fetch crowdsourced segment data |

## Third-Party Services

- **SponsorBlock** ([privacy policy](https://gist.github.com/ajayyy/aa9f8ded2b573d4f73a3ffa0ef74f796)) — provides segment data via a public API. No authentication or user identification is required.

## Data Sharing

The only data shared with a third party is the SponsorBlock lookup described above (a video ID hash prefix and your enabled category names, sent to `sponsor.ajay.app`, plus the IP address and browser type any web request reveals).

Sponsor Skip for YouTube - LoveSpark does **not**:

- Collect personal information
- Send the full video ID, your browsing history, or locally stored whitelist/cache/receipt records to anyone
- Send any data to LoveSpark
- Use analytics or telemetry
- Use cookies or fingerprinting
- Require account creation

## Changes

If this privacy policy is updated, the changes will be posted to this page with an updated date.

## Contact

For questions about this privacy policy, open an issue at [github.com/Joona-t/lovespark-extensions/tree/main/productivity/lovespark-sponsor-skip](https://github.com/Joona-t/lovespark-extensions/issues).
