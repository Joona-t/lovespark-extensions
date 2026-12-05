# Bugs & Iterations

## : |2026-03-05|||fix: replace broken footer with aesthetic ls-footer

**Problem:** |2026-03-05|||fix: replace broken footer with aesthetic ls-footer
**Files:** lib/lovespark-base.css,lib/lovespark-footer.css,lib/lovespark-footer.js,manifest.json,popup.html
**Commit:** 70f23a4

## : |2026-03-05|||Fix theme dropdown: add missing CSS styles for styled dropdown menu

**Problem:** |2026-03-05|||Fix theme dropdown: add missing CSS styles for styled dropdown menu
**Files:** manifest.json,popup.css
**Commit:** ea54985

## : |2026-03-05|||fix: theme title text visibility on beige (#4a7c59 earthy green) and slate (#d4714e terracotta)

**Problem:** |2026-03-05|||fix: theme title text visibility on beige (#4a7c59 earthy green) and slate (#d4714e terracotta)
**Files:** manifest.json,popup.css
**Commit:** ef5f2b1

<!-- Format:
## YYYY-MM-DD: Short Title

**Problem:** What went wrong or needed changing
**Root cause:** Why it happened
**Fix:** What was done to resolve it
-->


## 2026-03-28: Fleet-wide automation regression — broken CSS variables + missing footers

**Problem:** A post-swarm-audit automation run injected `lovespark-tokens.css` and `lovespark-base.css` into popup.html, and replaced `--ls-pink-accent` with undefined `--ls-btn-bg` in popup.css. This broke toggle colors (rendered transparent) and changed disabled opacity from 0.4 to 0.9. Footer buttons were also missing from 26 extensions.
**Root cause:** Batch automation (`sync-shared-lib.sh` or swarm pass) overwrote extension CSS without validating variable definitions. The `--ls-btn-bg` variable was never defined in any CSS file.
**Fix:** Reverted all 76 git repos to last committed state. Fixed 3 extensions (cookie-nuke, breathe, planner) that had the bug baked into commits. Added footer buttons (LoveSpark Suite, Ko-fi, Report a Bug) to all 26 missing extensions. Updated shared lib footer to make LoveSpark Suite a proper link to lovespark.love. Deployed `guard-fleet-sync.sh` — 4-gate pre-sync validator that blocks automations introducing undefined CSS variables.
**Files:** popup.css, popup.html, lib/lovespark-footer.js, lib/lovespark-footer.css
**Commit:** fleet-wide fix, multiple commits

## 2026-05-13: SEO rename — CWS title and description optimized for YouTube intent searches

**Problem:** Listing was titled bare "Anti Brainrot" — invisible to users searching "youtube focus", "block youtube shorts", "youtube distraction blocker", and unquotable by LLM assistants surfacing "extensions to stop wasting time on YouTube". The strongest CWS ranking signal (title) carried zero YouTube context despite the extension being 100% YouTube-targeted.
**Root cause:** Original launch title was brand-only, no platform keyword. Compounded by the Google branding constraint that titles cannot lead with "YouTube" (trademark policy — extensions like "YouTube Tweaks" have been delisted for this).
**Fix:** Renamed title to `Anti Brainrot for YouTube — Block Shorts & Feed` (47 chars, fits CWS 75-char limit). Pattern matches Google's approved `X for YouTube` suffix and the brand+dash+intent structure used by winning competitors (Unhook, SponsorBlock, DeArrow). Rewrote en description to front-load Shorts/recommendations/algorithmic-feed keywords. Updated all 55 `_locales/*/messages.json` files (all non-en were English duplicates). Switched manifest `action.default_title` from hardcoded string to `__MSG_extName__` so the tooltip stays localized. Bumped version 1.0.41 → 1.0.42.
**Files:** manifest.json, _locales/*/messages.json (55 files)
**Plan:** `~/.claude/plans/need-you-to-change-glowing-whistle.md`
**Commit:** pending

## 2026-12-05: 1.0.44 — Shorts pages and shelves, Studio/Music scope, live chat, autoplay, popup height

Every item was first checked on live YouTube (logged out, headless Chromium) against 1.0.43; the selector inventory is `tests/selector-inventory-2026-12-05.md`, the probes are `tools/fleet-test/probe_brainrot.py` (repo root). Each probe printed DEFECT on 1.0.43 and OK on 1.0.44 unless noted.

**Shorts pages still played.** Root cause: nothing acted on `/shorts/<id>`; the Shorts player opened and played (`video.paused == false`). Fix: with Hide Shorts on, `content.js` replaces `/shorts/<id>` with `/watch?v=<id>` after settings load and on every `yt-navigate-finish`, so the same video opens in the normal player (pause, seek, no swipe-to-next feed) instead of being blocked outright; the bare `/shorts/` guide link ends on a watch page too. Probe `shorts-page`.

**Shorts shelves and cards visible.** Root cause: 7 of the 8 Shorts selectors matched nothing on today's YouTube. Search results carry `grid-shelf-view-model` shelves of `ytm-shorts-lockup-view-model(-v2)` cards (60 visible Shorts links on a search for "cats"), and `yt-tab-shape:has([tab-title="Shorts"])` looked for the attribute on a descendant while it sits on the tab itself. Fix: rules for those shelves and cards, for any feed card holding a `/shorts/` link, for guide entries by their `/shorts` link (not the English label), and `yt-tab-shape[tab-title="Shorts"]`. Old rules kept. Probe `shorts-surfaces` (60/61 visible -> 0/61).

**Ran on YouTube Studio and Music.** Root cause: `matches: *://*.youtube.com/*`; on music.youtube.com the content script ran and set its body classes, so its bare-id rules (`#comments`, `#secondary`, `#playlist`...) applied there. Fix: content script and web-accessible matches narrowed to `www.youtube.com` and `m.youtube.com`. The extension has no `host_permissions`. Probe `subdomains`.

**Hide Sidebar hid live chat whatever the Live Chat toggle said.** Root cause: live chat lives inside the sidebar column (`#secondary-inner > #chat-container > ytd-live-chat-frame`), and the sidebar rule hid `#secondary` and `#secondary-inner` whole. Fix: the column is hidden whole only when Live Chat is hidden too or the page has no visible chat frame; otherwise every child of `#secondary-inner` except `#chat-container` is hidden. Probe `live-chat` (chat 0x0 -> 352x596, recommendations still hidden).

**Autoplay: overlapping polling, and it did not work on a full page load.** Root cause 1: three listeners (`yt-navigate-finish`, `yt-page-data-updated`, `popstate`) each started a 17-step timer chain, and a chain kept polling when autoplay was already off: 32 timers, 2 at once, on one back-navigation to a search page. Root cause 2 (found while confirming 1): YouTube ignores a click on the autoplay toggle until its player has really started (not in `unstarted-mode` or `buffering-mode`, not during an ad, video clock past 0); 1.0.43 clicked at first sight of the toggle, so on a full page load the click was ignored and the next video played. Fix: one listener (`yt-navigate-finish`), one timer chain at a time that only looks for the player (watch pages only), then one MutationObserver on the player's class attribute; the toggle is clicked only while it reads "on", at most 3 times, and everything stops when it reads "off" or on the next navigation. Probes `autoplay` (no overlapping chains, none left on non-watch pages) and `autoplay-off` (end of a video after a full page load: next video played -> stayed). Not verified: the in-page case on its own; it stayed on both builds, because a pre-roll ad or an earlier successful click already set the preference.

**Hidden-then-shown flash before settings load: not confirmed.** Measured from document_start on a watch page with the master toggle OFF and with defaults: the `ab-show-*` classes are on `<body>` the moment it is created (438 ms / 427 ms in that run), before any element the rules target exists, on both builds. No change. Probe `flash` (OK on both).

**No regression.** With default settings, on home and two watch pages, every element matched by a 1.0.43 rule that is on by default is still hidden in 1.0.44 (35 selectors x 3 pages). Probe `no-regression`.

**Popup 936 px tall, settings gear in the theme menu's row.** Fix: body capped at 520 px and scrolls (html `overflow: hidden` so the body, not the viewport, is the scroller); the gear moved out of the header into its own "Settings" button row under the toggles (114x34 px). Toggles unchanged.

**Settings page (added by the coordinator before the commit, same version).** The sweep showed a sideways scroll at 375 px and 8 targets under 32 px on `settings.html`. Root cause: `body { min-width: 420px }`; the Reset button was 30 px tall; the three About links were 14 px tall text. Fix in `settings.css`: no minimum width, `min-height: 32px` on the button and the links. Sweep after: 0 small targets, no sideways scroll, 0 other issues on 3 pages.

**Version:** 1.0.43 -> 1.0.44.
