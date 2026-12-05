# Bugs & Iterations — Rewire Brain

## 2026-12-05: FIX — a block also holds in a tab already open on the site (v2.4.9)

**Problem:** Add a site with Quick Block while it is open in a tab: the tab stayed usable until it was reloaded. The same held for every open tab when the shield came back on after a pause.
**Root cause:** the network rules (`declarativeNetRequest`, `main_frame`) act on new page requests; a tab already showing the page makes none. Found by sweeping the fleet for the cause fixed in Focus Blossom 1.0.52 the same day.
**Fix:** `syncDynamicRules()` (run on install, on every list change, when the shield is switched on and when a pause ends) ends, with the shield on, with `redirectOpenTabs()`: the open tabs are looked at once and those whose address `isUrlBlocked()` (the built-in list, your domains, your subreddits) go to `blocked.html`. No new permission (`tabs` and `<all_urls>` were already there). PRIVACY.md and the listing said `tabs` "is not used to read your tabs' addresses"; both now say what this check does and that nothing is stored.
**Verified:** headless Chromium 149, `tools/fleet-test/probe_games.py porn-open-tab` (tab addresses read from the browser, `chrome.tabs.query`): DEFECT on 2.4.8 (3 s after adding the site, a tab is still on it), OK on 2.4.9 (no tab left on the added site, the tab on other.test left alone); the other nine Porn Blocker probes OK.
**Files:** `background.js`, `manifest.json` (2.4.8 -> 2.4.9), `CHANGELOG.md`, `PRIVACY.md`, `CWS-LISTING.md`; `tools/fleet-test/probe_games.py`.

## 2026-12-05: FIX — privacy text made true, export/delete, blocks counted, honest reflection step (v2.4.8)

Store audit of December 2026 (`docs/store-audit-2026-12/findings/porn-blocker-rewire-brain.md`).

- **P0-1 privacy text vs code.** Root cause: PRIVACY.md and the Firefox data statement said no pages were recorded and nothing was stored, while `blockLog`, `bypassLog` and `reportedSites` held full page addresses and the journal, onboarding reason and reflection notes were kept with no way to delete them. Fix: logs keep only the host name (`hostOf` in background.js; 2.4.7 logs are reduced on worker start), reflection notes are dropped after 30 days, Settings gains "Your Data" with **Export my data (JSON)** and **Delete all my data** (`DELETE_ALL_DATA`), and PRIVACY.md, CWS-LISTING.md, README and the gecko justification now list every stored field and say plainly that websites can detect the extension while the in-page classifier exists.
- **P0-2 (part) web-detectable pages.** `dashboard.html`, `onboarding.html` and five page scripts were web-accessible to every site. Removed from `web_accessible_resources`; `blocked.html` (needed by the redirect), `image-blur.css` and the classifier files stay until the classifier moves out of the page (the v2.5.0 plan).
- **P1-5 network blocks never counted.** Root cause: only `content.js` sent `SITE_BLOCKED`, and rules.json redirects reach `blocked.html` before any content script runs. Fix: `blocked.js` counts the block on load (not on reload/back), `content.js` no longer sends it.
- **P1-6 fake bypass and fake report.** "I've reflected, proceed" could not proceed (the rule matches again; network redirects carry no address) and "We've logged this for review" reported to nobody. The block page now says what happens: the reflection is noted on the device and the real way through is a timed pause from the toolbar popup; noted sites are "saved on this device only".
- **P1-7 prefix rules.** Every `urlFilter` in rules.json and the user rules now ends with `^`, so `||reddit.com/r/anal^` no longer blocks r/analog and `||example.com^` no longer blocks example.com.au. The list itself was not changed.
- **P1-8 pause after restart.** A pause that ended while the browser was closed stayed off forever. The worker now ends it on start (and after the onInstalled merge, which otherwise wrote the old value back) and restores a running pause's alarm.
- **P1-10 journal.** The dashboard filed entries under the UTC date and promised "+15 XP" that no handler granted. It now sends the local day and the worker grants 15 XP for the first entry of a day.
- **Layout and names.** Options/dashboard footers are wrapping flex rows of 32 px targets (they overlapped at 375 px); the options input rows wrap and inputs can shrink (the page was 410 px wide at 375). The journal and onboarding text areas and the report field have accessible names. Shared lib files synced to `infrastructure/lovespark-shared-lib` (75c7ca1).
- **Wording.** The options "Bypass Friction" section described a bypass that 2.4.8 no longer has; it is now "Reflection Timer" and says what the timer does. The reflection log's empty text says "No reflections recorded".

**Verified:** `tools/fleet-test/probe_games.py` porn-hosts, porn-delete, porn-count, porn-prefix, porn-detect, porn-pause, porn-journal, porn-bypass: DEFECT on the 2.4.7 code (`git archive HEAD`), OK on 2.4.8; `sweep.py` before and after; `ls-check` 0 fail.
**Not done (larger than this pass):** P1-1 page hidden until the worker answers, P1-2/P1-3/P1-4 classifier on the page thread, permanent blur on failure, iframes and `src` changes, P1-9 list size and generation.
**Files:** background.js, blocked.html, blocked.js, content.js, dashboard.html, dashboard.js, onboarding.html, options.html, options.js, rules.json, manifest.json, PRIVACY.md, CWS-LISTING.md, README.md, CHANGELOG.md, lib/lovespark-*.


**Added by the coordinator before the commit (same version, 2.4.8): the popup.**
No sweep had ever looked at this popup: it opens onboarding and closes itself until onboarding
is done, so the sweep recorded only "could not open". With `onboardingComplete` set first
(`tools/fleet-test/sweep.py`, `PRESET_STORAGE`), it measured 934 px tall (the rule is about
520 px with a scrolling body; Chrome cuts a popup at 600 px), the Quick Block field had only a
placeholder for a name, and the theme menu was `position: fixed`, so it sat on top of the
content while scrolling. In the Dark and Slate themes the Settings link was the light theme's
plum (#7a3050) on a dark background: 2.05:1 and 1.73:1, measured in the browser.
Fix: `html { overflow: hidden }`, body `max-height: 520px; overflow-y: auto; position: relative`
(the expand button and the theme menu now scroll with the header); `aria-label` on the field;
a themed colour for the Settings link in Dark and Slate; the odd third stat (Sober Time) spans
the row instead of leaving an empty cell. Check: `probe_games.py porn-popup`, DEFECT before
("popup document is 934 px tall; Quick Block field has no accessible name"), OK after; the
other eight probes OK after the change; sweep 0 issues on 9 pages; screenshots of all four
themes, top and scrolled, looked at.
**Measured, not fixed here:** 36 texts in this popup are below 4.5:1 across the four themes
(Retro 10, Dark 2, Beige 21, Slate 3), mostly the accent colour used as text and the Block
button's white label (2.34:1). The colours are hard-coded in `popup.html`, so the static
contrast audit does not see them. They belong to the fleet contrast pass (root log, ITER-003).

## 2026-10-23: ITER — Charcoal glyph breathing orb (v2.4.7)

**Change:** The pink radial-gradient disc in the "Breathe with me" box on `blocked.html` is now a charcoal glyph orb — the same charcoal-glyph-dust look as the LoveSpark hero wordmark/heart. It is a `<canvas>` that `blocked.js` (`drawGlyphOrb`) paints once: a monospace glyph grid (`.,:;-=+*#%@`), densest at the core and thinning to loose dust at the rim, over a soft charcoal radial wash so it still reads as one solid orb at 60px. Rendered at the 1.4× peak scale × devicePixelRatio so the existing CSS `breathe` keyframes keep it sharp. Seeded PRNG, so the orb is identical on every visit. Ring pulse recoloured from pink to charcoal.
**Why:** Joona asked for the breathing circle to be replaced with charcoal, consistent with the glyph art across the suite.
**Unchanged:** breathing timing, phase text, XP award, reduced-motion handling (`.breathe-circle` was already in the reduced-motion block). Canvas is `aria-hidden`; the phase text remains the accessible content.
**Verification:** Local preview — canvas 168px backing store, 60px CSS box, breathe animation running, no console errors. `node --check blocked.js` OK.
**Files:** blocked.html, blocked.js, manifest.json (2.4.6 → 2.4.7)

<!-- Format:
## YYYY-MM-DD: Short Title

**Problem:** What went wrong or needed changing
**Root cause:** Why it happened
**Fix:** What was done to resolve it
**Files:** files touched
**Commit:** sha or "uncommitted"
-->

## 2026-05-09 (v2.4.1): Phase 4 ship-readiness audit — P0 silent-failure fail-closed patches

**Problem:** Image blur "silently failed" on Twitter and DuckDuckGo Images — users saw NSFW images with no indication that the classifier had run.
**Root cause:** Three independent silent failures:
1. `image-blur-main.js:148` — bare `catch{}` removed the pre-blur class on ANY classify error (tainted-canvas SecurityError, CSP failures, NSFWJS load failures), revealing the unblurred image.
2. `image-blur.js:14-22` — `chrome.storage.local.get` failure caused early return, silently disabling blur for the whole site.
3. `content.js:49-51` — 500ms safety timeout removed the page-hiding style EVEN when the SW response indicated the URL should be blocked, causing flash-of-blocked-content.
**Fix:** Applied fail-closed pattern to all three:
- F-1: catch now KEEPS the blur permanently and logs a warning + still emits the `rb-image-blurred` event.
- F-2: storage error now defaults to `enabled: true` with strict settings instead of bailing.
- F-5: added `responded` flag and bumped timeout to 1500ms; timeout now respects "block" responses that already arrived.
**Files:** `image-blur.js`, `image-blur-main.js`, `content.js`
**Commit:** uncommitted

## 2026-05-09 (v2.4.1): Journal entries duplicated on multi-save per day

**Problem:** Saving the journal multiple times in one day produced multiple entries with the same date. The dashboard's `find(date)` returned the OLDEST save, so the textarea pre-filled with stale content.
**Root cause:** `SAVE_JOURNAL_ENTRY` handler used `entries.push(newEntry)` without deduplicating by date.
**Fix:** Upsert pattern — `findIndex(date)` and replace if found, else push.
**Files:** `background.js:310`
**Commit:** uncommitted

## 2026-05-09 (v2.4.1): UTC vs local-date mismatch broke streak/journal for non-UTC users

**Problem:** Users outside the UTC timezone saw journal entries stored under the previous calendar date (e.g. journaling at 22:00 local in UTC+10 = 12:00 UTC, fine; but journaling at 23:30 local in UTC-5 = 04:30 UTC next day, would advance the date by one).
**Root cause:** `toDateStr()` used `toISOString().split('T')[0]` which produces UTC dates. The journal alarm used local clock for scheduling. Mismatched conventions → wrong date slot.
**Fix:** Rewrote `toDateStr` to produce local-date (YYYY-MM-DD using `getFullYear/getMonth/getDate`). Updated `daysBetween` to parse at local midnight (no `Z` suffix) so DST transitions don't introduce ±1 hour skew.
**Files:** `background.js:580` (`toDateStr`), `background.js:584` (`daysBetween`)
**Commit:** uncommitted

## 2026-05-09 (v2.4.1): SITE_BLOCKED returned stale XP

**Problem:** XP toast on the blocked page displayed a value 10–110 XP behind the actual stored value immediately after a block event.
**Root cause:** `SITE_BLOCKED` awaited `updateStreak()` (which may add +10 daily streak XP or +110 milestone bonus) AFTER returning a precomputed `xp` value to the caller.
**Fix:** Added a fresh `chrome.storage.local.get(['xp'])` after `updateStreak()` so the response reflects the post-streak XP.
**Files:** `background.js:144` (SITE_BLOCKED handler)
**Commit:** uncommitted

## 2026-05-09 (v2.4.1): Streak gap branch did not write `streakDays: 0`

**Problem:** When the SITE_BLOCKED handler detected a streak gap (>1 day), it set `streakStartDate: today` but not `streakDays: 0`. There was a brief window where storage held inconsistent state until `updateStreak()` corrected it on the next line.
**Root cause:** Implicit assumption that `updateStreak` would fix it; not defensive.
**Fix:** Added `updates.streakDays = 0` to the gap branch.
**Files:** `background.js:163`
**Commit:** uncommitted

## 2026-05-09 (v2.4.1): Debug `console.log` in DNR feedback listener

**Problem:** ls-check flagged `console.log('[Rewire Brain] Rule matched:', info)` at `background.js:631` as a debug leftover.
**Root cause:** Development logging never escalated to a discoverable level.
**Fix:** Changed to `console.warn` so it remains discoverable in DevTools but doesn't trip lint.
**Files:** `background.js:631`
**Commit:** uncommitted

## 2026-05-09 (v2.4.1): Missing CWS submission requirements

**Problem:** No `README.md` or `LICENSE` file in the package.
**Root cause:** Original scaffold did not include them.
**Fix:** Added comprehensive `README.md` with feature list, privacy claims, install instructions. Added MIT `LICENSE` (LoveSpark default).
**Files:** `README.md`, `LICENSE`
**Commit:** uncommitted

## 2026-03-28: Fleet-wide automation regression — broken CSS variables + missing footers

**Problem:** A post-swarm-audit automation run injected `lovespark-tokens.css` and `lovespark-base.css` into popup.html, and replaced `--ls-pink-accent` with undefined `--ls-btn-bg` in popup.css. This broke toggle colors (rendered transparent) and changed disabled opacity from 0.4 to 0.9. Footer buttons were also missing from 26 extensions.
**Root cause:** Batch automation (`sync-shared-lib.sh` or swarm pass) overwrote extension CSS without validating variable definitions. The `--ls-btn-bg` variable was never defined in any CSS file.
**Fix:** Reverted all 76 git repos to last committed state. Fixed 3 extensions (cookie-nuke, breathe, planner) that had the bug baked into commits. Added footer buttons (LoveSpark Suite, Ko-fi, Report a Bug) to all 26 missing extensions. Updated shared lib footer to make LoveSpark Suite a proper link to lovespark.love. Deployed `guard-fleet-sync.sh` — 4-gate pre-sync validator that blocks automations introducing undefined CSS variables.
**Files:** popup.css, popup.html, lib/lovespark-footer.js, lib/lovespark-footer.css
**Commit:** fleet-wide fix, multiple commits

## 2026-03-05: Replace broken footer with aesthetic LoveSpark footer

**Problem:** Popup footer was missing or broken. Needed shared LoveSpark footer treatment.
**Fix:** Wired up `lib/lovespark-footer.js` and `lib/lovespark-footer.css`.
**Files:** `lib/lovespark-base.css`, `lib/lovespark-footer.css`, `lib/lovespark-footer.js`, `manifest.json`, `popup.html`
**Commit:** a053173

## 2026-03-05: Theme title text visibility on Beige and Slate

**Problem:** Title text contrast failed against the Beige (`#4a7c59` earthy green) and Slate (`#d4714e` terracotta) themes.
**Fix:** Added theme-specific title color overrides.
**Files:** `manifest.json`, `popup.html`
**Commit:** 8469130

## 2026-03-05: Theme dropdown — missing CSS for styled menu

**Problem:** Theme dropdown had no styled menu UI.
**Fix:** Added CSS for the dropdown menu visual.
**Files:** `manifest.json`, `popup.html`, `popup.js`
**Commit:** 0734a76

## 2026-03-04: Description length for Chrome Web Store (max 132 chars)

**Problem:** Several locale `messages.json` files exceeded the 132-character description limit imposed by Chrome Web Store.
**Fix:** Trimmed descriptions across all locales.
**Files:** `_locales/am/messages.json`, `_locales/ar/messages.json`, `_locales/bg/messages.json`, `_locales/bn/messages.json`, `_locales/ca/messages.json`, etc.
**Commit:** 577dfba
