# Anti Brainrot selector inventory, live YouTube, 2026-12-05

Made with headless Chromium (Playwright's bundled build), logged out, no extension loaded, UI language en-GB, EU consent form answered "Reject all" on youtube.com's own form, viewport 1280x800, each page settled about 8 s and scrolled once. Counts are `matched/visible` from `document.querySelectorAll(selector)` with the `body:not(.ab-show-*)` prefix removed. Selectors are those of `styles.css` in 1.0.43 (`git show 24dd942:neurodivergent/anti-brainrot/styles.css`). Script: `tests/selector_inventory.py` in this folder.

Pages: home = `/`; search = `/results?search_query=cats`; watch = `/watch?v=jNQXAC9IVRw`; watch2 = `/watch?v=dQw4w9WgXcQ`; channel = `/@MrBeast`; live = `/@LofiGirl/live (a 24/7 live stream)`; shorts = `/shorts/ (the guide link; YouTube filled it with a random Short)`.

Limits of a logged-out run: the home page shows "Your YouTube History is off" and no feed, so the homepage rules can only be seen matching their empty containers; the notification bell and the account-level autoplay setting exist only when signed in; the channel's Home tab showed no Shorts shelf within one scroll; the full guide (`ytd-guide-entry-renderer`) is not rendered at 1280 px, only the mini guide.

## Summary

A selector "matches today" if it matched at least one element on at least one page.

| Feature | Selectors that match today | Selectors that match nothing |
|---|---|---|
| Homepage feed | `ytd-browse[page-subtype="home"] #contents`, `ytd-browse[page-subtype="home"] ytd-rich-grid-renderer`, `ytd-browse[page-subtype="home"] ytd-two-column-browse-results-renderer #primary` | none |
| Sidebar | `#related`, `#secondary`, `#secondary-inner`, `ytd-watch-next-secondary-results-renderer` | none |
| End screen | `.ytp-endscreen-content`, `.ytp-ce-covering-overlay`, `.ytp-ce-element` | `.ytp-ce-element-show` |
| Shorts | `ytd-mini-guide-entry-renderer:has([aria-label="Shorts"])` | `ytd-reel-shelf-renderer`, `ytd-rich-section-renderer:has(ytd-reel-shelf-renderer)`, `[is-shorts]`, `ytd-guide-entry-renderer:has([title="Shorts"])`, `a[href="/shorts"]`, `ytd-rich-shelf-renderer[is-shorts]`, `yt-tab-shape:has([tab-title="Shorts"])` |
| Mix / Radio | none | `ytd-radio-renderer`, `ytd-compact-radio-renderer`, `ytd-rich-item-renderer:has(ytd-radio-renderer)` |
| Comments | `ytd-comments#comments`, `#comments` | none |
| Description | `#description.ytd-watch-metadata`, `ytd-text-inline-expander`, `ytd-structured-description-content-renderer`, `#description-inline-expander` | none |
| Live chat | `ytd-live-chat-frame`, `#chat-container`, `#chat` | none |
| Merch / offers | `ytd-merch-shelf-renderer`, `ytd-ticket-shelf-renderer` | `ytd-offer-module-renderer` |
| Video buttons | `#top-level-buttons-computed`, `ytd-menu-renderer.ytd-watch-metadata` | `ytd-segmented-like-dislike-button-renderer` |
| Channel info | `ytd-video-owner-renderer`, `#owner` | none |
| Notification bell | none | `ytd-notification-topbar-button-renderer` |
| Annotations / cards | `.ytp-cards-teaser`, `.ytp-cards-button`, `.ytp-cards-button-icon-default` | none |
| Playlist panel | `ytd-playlist-panel-renderer`, `#playlist` | none |
| Autoplay toggle | `.ytp-autonav-toggle-button-container`, `.ytp-autonav-toggle-button` | none |

## Findings from the inventory

- Shorts: of the 8 Shorts selectors only `ytd-mini-guide-entry-renderer:has([aria-label="Shorts"])` matches. The search page carries 51 visible `a[href^="/shorts/"]` links in 4 `grid-shelf-view-model` shelves of `ytm-shorts-lockup-view-model(-v2)` cards; no 1.0.43 rule matches them. The channel's Shorts tab exists (`yt-tab-shape` with `tab-title="Shorts"`) but `yt-tab-shape:has([tab-title="Shorts"])` misses it: the attribute is on the `yt-tab-shape` itself, not a descendant. The `/shorts/` page plays the Short (`video.paused == false`), and nothing in 1.0.43 acts on it.
- Sidebar and live chat: `#secondary-inner` holds `#panels`, `#chat-container`, `#playlist`, `#inline-panels`, `#persistent-panel-container`, `#donation-shelf`, `#related`. On the live stream `ytd-live-chat-frame#chat` (633 px) is inside `#chat-container`, so hiding `#secondary` or `#secondary-inner` hides the chat whatever the live-chat toggle says. The playlist panel lives in the same column (same effect on the Playlist toggle; not changed here, see the report).
- Mix / Radio: all 3 selectors match nothing. Mixes are now `yt-lockup-view-model` cards linking to `start_radio=1` (19 on `watch2`, 11 on `live`, all in the sidebar, which Hide Sidebar already hides). Not changed in 1.0.44.
- Video buttons: `ytd-segmented-like-dislike-button-renderer` matches nothing (now `segmented-like-dislike-button-view-model`); the other two selectors still cover the button row.
- Autoplay: `.ytp-autonav-toggle-button` exists with `aria-checked="true"` on the watch and live pages logged out, so the content script's selector is current.
- Merch: `ytd-merch-shelf-renderer` (live) and `ytd-ticket-shelf-renderer` (watch2) match; `ytd-offer-module-renderer` matches nothing today.
- Description: `ytd-text-inline-expander` matches 2 on a watch page, one of them outside the description; Hide Description is off by default.

## Full table (matched/visible per page)

Rows marked `candidate` are not in 1.0.43; they were checked to choose the 1.0.44 selectors.

| Feature | Selector | home | search | watch | watch2 | channel | live | shorts |
|---|---|---|---|---|---|---|---|---|
| Homepage feed | `ytd-browse[page-subtype="home"] #contents` | 2/1 | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 |
| Homepage feed | `ytd-browse[page-subtype="home"] ytd-rich-grid-renderer` | 1/1 | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 |
| Homepage feed | `ytd-browse[page-subtype="home"] ytd-two-column-browse-results-renderer #primary` | 1/1 | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 |
| Sidebar | `#related` | 2/0 | 2/0 | 2/1 | 2/1 | 2/0 | 2/1 | 2/0 |
| Sidebar | `#secondary` | 2/0 | 2/0 | 1/1 | 1/1 | 2/0 | 1/1 | 1/0 |
| Sidebar | `#secondary-inner` | 1/0 | 1/0 | 1/1 | 1/1 | 1/0 | 1/1 | 1/0 |
| Sidebar | `ytd-watch-next-secondary-results-renderer` | 1/0 | 1/0 | 1/1 | 1/1 | 1/0 | 1/1 | 1/0 |
| End screen | `.ytp-endscreen-content` | 0/0 | 1/0 | 1/0 | 1/0 | 1/0 | 0/0 | 0/0 |
| End screen | `.ytp-ce-covering-overlay` | 0/0 | 0/0 | 0/0 | 3/0 | 0/0 | 0/0 | 0/0 |
| End screen | `.ytp-ce-element-show` | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 |
| End screen | `.ytp-ce-element` | 0/0 | 0/0 | 0/0 | 4/0 | 0/0 | 0/0 | 0/0 |
| Shorts | `ytd-reel-shelf-renderer` | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 |
| Shorts | `ytd-rich-section-renderer:has(ytd-reel-shelf-renderer)` | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 |
| Shorts | `[is-shorts]` | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 |
| Shorts | `ytd-guide-entry-renderer:has([title="Shorts"])` | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 |
| Shorts | `ytd-mini-guide-entry-renderer:has([aria-label="Shorts"])` | 1/1 | 1/1 | 0/0 | 0/0 | 1/1 | 0/0 | 1/1 |
| Shorts | `a[href="/shorts"]` | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 |
| Shorts | `ytd-rich-shelf-renderer[is-shorts]` | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 |
| Shorts | `yt-tab-shape:has([tab-title="Shorts"])` | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 |
| Mix / Radio | `ytd-radio-renderer` | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 |
| Mix / Radio | `ytd-compact-radio-renderer` | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 |
| Mix / Radio | `ytd-rich-item-renderer:has(ytd-radio-renderer)` | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 |
| Comments | `ytd-comments#comments` | 1/0 | 1/0 | 1/1 | 1/1 | 1/0 | 1/0 | 1/0 |
| Comments | `#comments` | 1/0 | 1/0 | 1/1 | 1/1 | 1/0 | 1/0 | 1/0 |
| Description | `#description.ytd-watch-metadata` | 0/0 | 0/0 | 1/1 | 1/1 | 0/0 | 1/1 | 0/0 |
| Description | `ytd-text-inline-expander` | 0/0 | 0/0 | 2/1 | 2/1 | 0/0 | 2/1 | 1/0 |
| Description | `ytd-structured-description-content-renderer` | 0/0 | 0/0 | 2/0 | 2/0 | 0/0 | 2/0 | 1/0 |
| Description | `#description-inline-expander` | 0/0 | 0/0 | 1/1 | 1/1 | 0/0 | 1/1 | 0/0 |
| Live chat | `ytd-live-chat-frame` | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 | 1/1 | 0/0 |
| Live chat | `#chat-container` | 1/0 | 1/0 | 1/0 | 1/0 | 1/0 | 1/1 | 1/0 |
| Live chat | `#chat` | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 | 1/1 | 0/0 |
| Merch / offers | `ytd-merch-shelf-renderer` | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 | 1/1 | 0/0 |
| Merch / offers | `ytd-ticket-shelf-renderer` | 0/0 | 0/0 | 0/0 | 1/1 | 0/0 | 0/0 | 0/0 |
| Merch / offers | `ytd-offer-module-renderer` | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 |
| Video buttons | `#top-level-buttons-computed` | 0/0 | 0/0 | 3/1 | 3/1 | 6/0 | 2/1 | 0/0 |
| Video buttons | `ytd-menu-renderer.ytd-watch-metadata` | 0/0 | 0/0 | 1/1 | 1/1 | 0/0 | 1/1 | 0/0 |
| Video buttons | `ytd-segmented-like-dislike-button-renderer` | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 |
| Channel info | `ytd-video-owner-renderer` | 1/0 | 1/0 | 1/1 | 1/1 | 1/0 | 1/1 | 1/0 |
| Channel info | `#owner` | 1/0 | 1/0 | 1/1 | 1/1 | 1/0 | 1/1 | 1/0 |
| Notification bell | `ytd-notification-topbar-button-renderer` | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 |
| Annotations / cards | `.ytp-cards-teaser` | 1/0 | 2/0 | 1/0 | 1/0 | 2/0 | 1/0 | 2/0 |
| Annotations / cards | `.ytp-cards-button` | 1/0 | 2/0 | 1/0 | 1/0 | 2/0 | 1/0 | 2/0 |
| Annotations / cards | `.ytp-cards-button-icon-default` | 1/0 | 2/0 | 1/0 | 1/0 | 2/0 | 1/0 | 2/0 |
| Playlist panel | `ytd-playlist-panel-renderer` | 1/0 | 1/0 | 1/0 | 1/0 | 1/0 | 1/0 | 1/0 |
| Playlist panel | `#playlist` | 1/0 | 1/0 | 1/0 | 1/0 | 1/0 | 1/0 | 1/0 |
| Autoplay toggle | `.ytp-autonav-toggle-button-container` | 1/0 | 1/0 | 1/1 | 1/1 | 1/0 | 1/1 | 1/0 |
| Autoplay toggle | `.ytp-autonav-toggle-button` | 1/0 | 1/0 | 1/1 | 1/1 | 1/0 | 1/1 | 1/0 |
| candidate | `a[href^="/shorts/"]` | 1/1 | 51/51 | 0/0 | 0/0 | 1/1 | 0/0 | 1/1 |
| candidate | `ytm-shorts-lockup-view-model` | 0/0 | 25/25 | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 |
| candidate | `ytm-shorts-lockup-view-model-v2` | 0/0 | 25/25 | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 |
| candidate | `grid-shelf-view-model` | 0/0 | 4/4 | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 |
| candidate | `ytd-rich-shelf-renderer` | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 |
| candidate | `ytd-reel-shelf-renderer` | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 |
| candidate | `ytd-rich-section-renderer` | 1/1 | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 |
| candidate | `ytd-video-renderer:has(a[href^="/shorts/"])` | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 |
| candidate | `yt-lockup-view-model:has(a[href^="/shorts/"])` | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 |
| candidate | `ytd-guide-entry-renderer:has(a[href="/shorts/"])` | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 |
| candidate | `ytd-guide-entry-renderer:has(a[href^="/shorts"])` | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 |
| candidate | `ytd-mini-guide-entry-renderer:has(a[href^="/shorts"])` | 1/1 | 1/1 | 0/0 | 0/0 | 1/1 | 0/0 | 1/1 |
| candidate | `ytd-reel-video-renderer` | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 | 1/1 |
| candidate | `ytd-shorts` | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 | 1/1 |
| candidate | `yt-chip-cloud-chip-renderer` | 0/0 | 6/6 | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 |
| candidate | `yt-tab-shape` | 0/0 | 0/0 | 0/0 | 0/0 | 6/6 | 0/0 | 0/0 |
| candidate | `ytd-search-header-renderer` | 0/0 | 1/1 | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 |
| candidate | `#secondary #related` | 2/0 | 2/0 | 2/1 | 2/1 | 2/0 | 2/1 | 2/0 |
| candidate | `ytd-watch-flexy #secondary` | 1/0 | 1/0 | 1/1 | 1/1 | 1/0 | 1/1 | 1/0 |
| candidate | `ytd-watch-flexy #chat-container` | 1/0 | 1/0 | 1/0 | 1/0 | 1/0 | 1/1 | 1/0 |
| candidate | `#secondary #chat-container` | 1/0 | 1/0 | 1/0 | 1/0 | 1/0 | 1/1 | 1/0 |
| candidate | `ytd-watch-flexy #chat` | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 | 1/1 | 0/0 |
| candidate | `yt-lockup-view-model` | 0/0 | 20/20 | 20/20 | 20/20 | 12/12 | 20/20 | 0/0 |
| candidate | `ytd-compact-video-renderer` | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 |
| candidate | `yt-lockup-view-model:has(a[href*="start_radio=1"])` | 0/0 | 0/0 | 0/0 | 19/19 | 0/0 | 11/11 | 0/0 |
| candidate | `a[href*="start_radio=1"]` | 0/0 | 0/0 | 0/0 | 38/38 | 0/0 | 22/22 | 0/0 |
| candidate | `segmented-like-dislike-button-view-model` | 0/0 | 0/0 | 2/1 | 2/1 | 0/0 | 2/1 | 0/0 |
| candidate | `#actions` | 1/0 | 1/0 | 1/1 | 1/1 | 1/0 | 1/1 | 1/0 |
| candidate | `.ytp-autonav-toggle` | 1/0 | 1/0 | 1/1 | 1/1 | 1/0 | 1/1 | 1/0 |
| candidate | `.ytp-autonav-toggle-button` | 1/0 | 1/0 | 1/1 | 1/1 | 1/0 | 1/1 | 1/0 |
| candidate | `button[data-tooltip-target-id="ytp-autonav-toggle-button"]` | 1/0 | 1/0 | 1/1 | 1/1 | 1/0 | 1/1 | 1/0 |
| candidate | `ytd-browse[page-subtype="home"]` | 1/1 | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 |
| candidate | `ytd-rich-item-renderer` | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 |
| candidate | `ytd-feed-nudge-renderer` | 1/1 | 0/0 | 1/1 | 1/1 | 0/0 | 1/1 | 0/0 |
