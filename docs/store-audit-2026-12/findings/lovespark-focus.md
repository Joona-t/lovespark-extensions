# Audit: neurodivergent/lovespark-focus (Pomodoro Timer & Site Blocker - LoveSpark)

**Summary (3 lines)**
1. The timer core is sound: end timestamp in storage plus `chrome.alarms`, no SW globals or SW timers drive time (checked `background.js`, `timer.js`, `content-overlay.js`). Blocking uses declarativeNetRequest (DNR), not tabs/webNavigation.
2. Count: P0 = 2, P1 = 14, P2 = 12. Biggest problem: a content script plus `<all_urls>` runs on every page just to draw a floating pill, while `CWS-LISTING.md` and `PRIVACY.md` state the extension has no content scripts and injects nothing. That is a store-review and trust risk.
3. Real bugs: disabling blocking mid-session leaves the rules active, the blocked page's "Go Back" button is dead under the extension CSP, the daily reset runs on UTC midnight, and a 5-second `stateSave` alarm plus per-tab messaging wastes wake-ups and storage writes.

Everything is static reading. Items marked NEEDS-RUN need a browser run to confirm behaviour.

## Facts

| Item | Value |
|---|---|
| Manifest version | 1.1.45 (`manifest.json`); `PRIVACY.md` and `SUBMIT.md` say 1.1.43 |
| Folder size | `du -sh` = 2.6M (lib/fonts 1.1M, cws-shots 772K, _locales 220K); 2,238,866 bytes across all files |
| Permissions | `storage`, `alarms`, `declarativeNetRequest`, `notifications` |
| Host permissions | `<all_urls>` |
| Content scripts | 1 entry, `matches: <all_urls>`, `run_at: document_idle`, top frame only (`all_frames` not set), `lib/browser-polyfill.min.js` + `content-overlay.js` + `content-overlay.css` |
| Bytes injected per page | `content-overlay.js` 13,638 + polyfill stub 473 + css 520 = **14,631 B** on every top-frame page load, plus `chrome.storage.local.get(null)` of the whole store |
| Web accessible resources / externally_connectable | none declared |
| CSP | `script-src 'self'; object-src 'self'; font-src 'self'` (extension pages) |
| Network hosts contacted by code | none. `grep` for `fetch(`, `XMLHttpRequest`, `eval(`, `new Function`, `importScripts` finds nothing in extension JS. Only outbound links are user-click anchors in `lib/lovespark-footer.js:10-16`: lovespark.love, ko-fi.com/joonat, a mailto |
| Non-vendored JS (lines) | background.js 707, timer.js 729, popup.js 461, settings.js 306, content-overlay.js 456, blocked.js 54 (cat -n totals) |
| Bytes by file | background.js 23,268; timer.js 26,536; popup.js 17,088; settings.js 12,454; timer.css 24,354; popup.css 21,699; settings.css 17,075; lib/lovespark-fonts.css 21,382 |
| browser-polyfill.min.js | 473 bytes. It is a stub (`globalThis.browser = globalThis.chrome`), not the Mozilla polyfill |
| chrome vs browser | all code uses `chrome.*`. `browser.` appears nowhere in the project JS (grep). Polyfill is loaded by timer/settings/blocked/content script and does nothing |
| Shared-lib hashes (12-char) | base.css `3c756e4fc8ad`, theme.js `a139cc974294`, tokens.css `a5246e1b5024`. All three match the fleet values |
| Theme selector | Dropdown, `popup.html:24-38`, `timer.html:22-35`, `settings.html:19-31`. Trigger text is the current theme name; "Change Theme" is only a header inside the menu |
| Sparky mascot | popup (alt "Sparky — LoveSpark mascot"), settings (same alt), timer (`alt="Sparky"`, weak). Blocked page: none. Overlay: none |
| Manifest `name` | `__MSG_extName__`, resolved from `_locales/en/messages.json` to "Pomodoro Focus Timer & ADHD Study Tool by LoveSpark" (51 chars) |
| Manifest `description` | `__MSG_extDescription__` resolves to "Cute Pomodoro timer with site blocking for focused work sessions 💕" (66 chars, 69 bytes) |
| `short_name` | "LoveSpark Focus" |
| Store name (given) | "Pomodoro Timer & Site Blocker - LoveSpark" (41 chars) |
| `CWS-LISTING.md` name | "Pomodoro Focus Timer & ADHD Study Tool" (38 chars); short description 114 chars |
| Locales | 55 folders. 54 have `extName` = "LoveSpark Focus"; only `en` has the long name. All 55 have the same English description |
| Name mismatch | Store name, manifest `en` name, CWS-LISTING name and the 54 locale names are four different strings |
| External messaging | `onMessageExternal` `EXPORT_STATE` (`background.js:669`), gated by user setting `externalSyncEnabled`, default off |

## P0 (broken or policy risk)

### P0-1. Listing and privacy docs contradict the manifest (content script, OpenDyslexic)
- `CWS-LISTING.md:57`: "the extension has no content scripts that read page data". `PRIVACY.md:60`: "It is **not** used to inject ads, trackers, scripts, or any content into the pages you view."
- Code: `manifest.json` has `"matches": ["<all_urls>"]` with `"js": ["lib/browser-polyfill.min.js","content-overlay.js"]`. `content-overlay.js:136-138` does `host = document.createElement('div'); ... document.body.appendChild(host);`
- It reads no page data, but it does inject a UI element into every page. The justification text submitted to the store is therefore inaccurate. Reviewers compare these.
- Same pattern: `CWS-LISTING.md:19,32` claim "OpenDyslexic font". No OpenDyslexic file exists in `lib/fonts` (families shipped: atkinson, comfortaa, dm-mono, lexend, lora, orbitron, playfair, press-start, rajdhani; grep "opendyslexic" in css/js/html finds nothing). Reviewer test step 1 (`CWS-LISTING.md:88`) also promises it.
- Fix: either (a) remove the content script (see P1-1) so the docs become true, or (b) rewrite the host-permission justification and PRIVACY to disclose the overlay. Remove or fix the OpenDyslexic claim. Update the 1.1.43 version stamps in `PRIVACY.md:3` and `SUBMIT.md:3,35`.

### P0-2. DNR redirect to a non-web-accessible page (core blocking path) [NEEDS-RUN]
- `background.js:387-390`: `redirect: { extensionPath: '/blocked.html' }` for every rule.
- `manifest.json` declares no `web_accessible_resources`. Chrome may refuse web-initiated navigations to non-WAR extension pages. I could not confirm from docs whether this applies to DNR `main_frame` redirects. If it does, clicking a link to a blocked site from another page would fail, while typing the URL works.
- NEEDS-RUN: load unpacked, start a focus session with `example.com` in the list. (1) Type `example.com` in the omnibox: expect the blocked page. (2) From a page on another site, click a link to `https://example.com`: expect the blocked page; if you see an error page (`ERR_BLOCKED_BY_CLIENT`), declare `web_accessible_resources` for `blocked.html` (matches `<all_urls>` is what the redirect needs) or switch to `action: block`.
- If (2) passes, downgrade this finding.

## P1 (user-visible or performance)

### P1-1. Overlay content script on every page, every tab, for a widget most users never see
- `manifest.json`: content script `<all_urls>` at `document_idle` (14,631 B per page load as above).
- `content-overlay.js:439`: `chrome.storage.local.get(null, (data) => {` loads the entire store (tasks, completedTasks, stats) into every tab. The listener at `:397-401` then mirrors every key change into that tab's `currentState`.
- Only draws something when `timerState` is `running` or `paused` (`:448`).
- Effect on a slow PC with 50+ tabs: 50 storage reads on session start, 50 listeners, and (P1-3) 50 tick timers.
- Fix: delete the content script and use the badge + notification + popup. If the overlay is wanted, inject with `chrome.scripting.executeScript` only into the active tab on timer start (needs `scripting`, can use `activeTab`), read only the 8 keys it uses, never `get(null)`. This also removes the `<all_urls>` content-script warning from the store listing.

### P1-2. Broad `<all_urls>` host permission where per-site optional permissions would do
- `manifest.json` `"host_permissions": ["<all_urls>"]`. DNR `redirect` needs host access to the blocked URL, and the user only blocks a few sites.
- Fix: switch to `optional_host_permissions` plus `declarativeNetRequestWithHostAccess`, and call `chrome.permissions.request` in `settings.js:addSite` (user gesture) for just that origin. Or use `action: block` (no host access needed) with a non-custom block page. Check the DNR docs before choosing; I did not verify the exact permission matrix.

### P1-3. `stateSave` alarm every 5 s writes storage and wakes the SW for nothing
- `background.js:123` and `:181`: `chrome.alarms.create('stateSave', { periodInMinutes: 5 / 60 })`. Handler `:435-440` writes `remainingSeconds` while running.
- Nothing needs it: every renderer uses `endTime` while running (`popup.js:108`, `timer.js:109`, `content-overlay.js:273`). Chrome clamps packed-extension alarms to a 30 s minimum, so the stated 5 s is not honoured anyway.
- Side effect: each write fires `storage.onChanged` in every open extension page and content script, which restarts their tick (`content-overlay.js:415`, `popup.js:451`, `timer.js:715`) and re-sends a badge message (P1-4).
- Fix: delete the `stateSave` alarm and handler. `remainingSeconds` is only needed while paused.

### P1-4. Badge updates: message from every tab and every second from open pages
- `content-overlay.js:300-304`, `popup.js:226-230`, `timer.js:565-569`: each sends `UPDATE_BADGE` (handled `background.js:536-545`). Content scripts call it from `startTick()` (`content-overlay.js:310`), which runs in every tab on each storage change touching timer keys. Popup and timer page send it every 1 s (`popup.js:235-238`, `timer.js:574-577`).
- Each message wakes a sleeping service worker. The SW already updates the badge once a minute (`background.js:151-153`) and the badge text is minutes only (`${mm}m`), so per-second updates carry no new information.
- Fix: remove all three `sendBadgeUpdate` senders and the `UPDATE_BADGE` case; rely on `badgeTick` and the state-change calls to `updateBadge()`.
- NEEDS-RUN: open 20 tabs, start a session, open `chrome://serviceworker-internals`, observe message counts and SW start/stop.

### P1-5. Disabling blocking mid-session does not remove the rules
- `background.js:381-382`: `if (!siteBlockingEnabled || !blockedSites || blockedSites.length === 0) return;`
- `UPDATE_SETTINGS` (`:506-514`) calls `enableSiteBlocking` with the new values. When the user switches blocking off or empties the list during a session, the function returns early and never calls `disableSiteBlocking`. Old rules stay until the session ends or the timer is reset.
- Fix: in `enableSiteBlocking`, when the guard hits, `await disableSiteBlocking()` before returning.
- NEEDS-RUN: start focus, open settings, toggle "site blocking" off, load a listed site; expect it to load, predicted to stay blocked.

### P1-6. One unhandled rejection kills the whole message call, and one bad domain can break all blocking
- `background.js:455-663`: the handler is `(async () => { switch ... })(); return true;` with no try/catch. Any thrown error means `sendResponse` is never called and the caller sees "message channel closed".
- Likely trigger: `settings.js:229` accepts any string (`raw.replace(...).split('/')[0]`), including non-ASCII hostnames, `?x`, `|`, `*`. `background.js:392` uses it directly as `urlFilter: \`||${domain}\``. DNR rejects an invalid or non-ASCII `urlFilter` for the whole `updateDynamicRules` batch. In `startTimer`, `await enableSiteBlocking(...)` at `:185` then throws before `updateBadge()` and `scheduleBadgeAlarm()` at `:188-189`, with timer state already `running`.
- Fix: validate in `addSite` (hostname regex, punycode via `new URL('http://'+d).hostname`, reject `*|^?#`); in `enableSiteBlocking` build rules per domain and wrap with try/catch; wrap the handler body in try/catch with `sendResponse({ok:false,error})`.
- NEEDS-RUN: add `münchen.de` (or `a|b`), start focus, check the timer and blocking still work.

### P1-7. Blocklist matching is a prefix match without a separator
- `background.js:392`: `urlFilter: \`||${domain}\``. `||` anchors to a hostname label start but no `^` ends it, so `||x.com` also matches `x.com.example.org` and `||reddit.com` matches `reddit.com.au`. Subdomains are covered (fine), but over-matching is possible and path-level rules are not (`settings.js:229` strips everything after the first `/`).
- Fix: use `urlFilter: '||' + domain + '^'`, or `requestDomains: [domain]` (which matches the domain and its subdomains exactly).

### P1-8. "Go Back" button on the blocked page does nothing (inline handler vs CSP)
- `blocked.html:27`: `<button class="back-btn" onclick="history.back()" ...>`.
- Extension-page CSP is `script-src 'self'` (`manifest.json`), which blocks inline event handlers. This is the page every blocked user lands on.
- Fix: remove `onclick`, add `document.querySelector('.back-btn').addEventListener('click', () => history.back())` in `blocked.js`.
- NEEDS-RUN: hit a blocked site, click "Go Back", check the console for the CSP violation.

### P1-9. Blocked page loses the original URL and never lets the user continue
- `background.js:389` redirects without `regexSubstitution`/query, so the original URL is not passed. `blocked.js:44-46` shows "✨ Done!" when idle but does not navigate anywhere. After a session ends, a blocked tab stays on the blocked page.
- Fix: pass the original URL (use `regexFilter` + `regexSubstitution` to append `?u=\\0`, or read `document.referrer`), and on session end offer or automatically do `location.replace(originalUrl)`.

### P1-10. Chime plays in every tab at once, plus popup and timer page
- Listeners: `content-overlay.js:406-412` (every tab), `popup.js:439-443`, `timer.js:706-710`. All fire on `lastChimeTime`. Each creates a new `AudioContext` that is never closed (`content-overlay.js:333`).
- With sound enabled and 20 tabs open, 20 chimes layer on one event (browsers may block those without a user gesture; the result is inconsistent). With only `chrome://` tabs open, none plays.
- `popup.js:440` and `timer.js:707` read `timerData.soundEnabled`, which is not in the refresh key list, so changing sound in settings does not reach an already-open timer page.
- Fix: one `chrome.offscreen` document (needs `offscreen` permission) or play only in the focused tab / only the extension page; close the `AudioContext` in `onended`.
- NEEDS-RUN: enable sound, open 5 tabs, test sound from settings.

### P1-11. `autoStart` alarm ignores state and has a 30 s floor
- `background.js:441-442`: `else if (alarm.name === 'autoStart') { await startTimer(); }` with no check that timer is still idle or that sessionType is unchanged. `handleSessionComplete` schedules it at `:342` with `delayInMinutes: 1.5 / 60`.
- If the user resets or starts manually in that window, the alarm restarts a timer anyway. In packed builds the delay is clamped to 30 s, so the "1.5 s so the notification clears" comment is wrong.
- Fix: in the handler, read `timerState` and only start when `idle`; clear `autoStart` in `resetTimer` and `startTimer`.

### P1-12. Daily reset uses the UTC date, not the local date
- `background.js:58-60`: `function todayStr() { return new Date().toISOString().slice(0, 10); }`; also `:267` for yesterday.
- Users west of UTC get "today" rolled at a local evening time and streak breaks or jumps at the wrong hour; users east of UTC reset after local midnight.
- Fix: build the date from local `getFullYear/getMonth/getDate` parts.

### P1-13. Possible double completion on startup
- `background.js:113-117`: `recoverTimer` calls `handleSessionComplete()` when `endTime <= now`; the `sessionEnd` alarm handler `:427-432` also calls it. `handleSessionComplete` is a read-modify-write of counters with no lock. If the expired alarm and `onStartup`/`onInstalled` recovery both run, sessions and minutes can be counted twice and two notifications fire.
- Fix: gate with a `completionInFlight` check that is re-read inside `handleSessionComplete` (`timerState === 'running'` must still be true at the top), or write `timerState: 'idle'` first.
- NEEDS-RUN: set 1 min focus, close the browser, reopen after 2 min, compare `totalSessionsCompleted` before and after.

### P1-14. Settings "Reset position" does nothing until the page reloads, and a saved position can be off-screen
- `settings.js:272-274` sets `overlayPosition: { x: null, y: null }`. `content-overlay.js:397-435` has no handler for `changes.overlayPosition`; position is only applied in `createShadowDOM` (`:207-211`).
- `:210-211` applies `data.overlayPosition.x/y` without clamping to the current viewport, so a position saved on a large monitor can place the pill outside a smaller window with no way to reach it.
- Fix: handle `overlayPosition` in `onChanged` (clear inline left/top when null) and clamp on restore.

## P2 (cleanup)

1. **Unused shared-lib files shipped.** `lib/lovespark-badge.js`, `-lifecycle.js`, `-popup.js`, `-stats.js` (1,156 + 1,096 + 1,499 + 1,458 B) are not referenced by any html, js or manifest (grep). `lib/lovespark-theme.js` is loaded by `popup.html:124` but `LoveSparkTheme` is never called, and its list has 4 themes while the pages have 7.
2. **Theme dropdown copy-pasted three times** with the same `THEMES` array: `popup.js:4-38`, `settings.js:4-38`, `timer.js:4-41`. The shared `LoveSparkTheme` has a different theme list, so the "shared" lib is not what runs. Fleet rule names bubblegum/retro/noir/beige; this extension has retro/dark/beige/slate/pink/orange/warmBrown.
3. **Other duplicated code:** `playChime` ×3 (`popup.js:267`, `timer.js:603`, `content-overlay.js:331`); `formatTime`/`getDurationSeconds`/`getRemainingSeconds` ×3-4; `sendBadgeUpdate` ×3.
4. **Header layout rule 3:** the settings gear shares the header row with the theme dropdown in `popup.html:39-40` (also the open-tab button) and `timer.html:36-37` (`.header-right`).
5. **Theme trigger label** is the current theme name (`popup.html:26`); the rule calls for a dropdown labelled "Change Theme". `aria-haspopup="menu"` but options are plain buttons with no `role="menu"`/`menuitem`.
6. **Mascot:** `mascot.png` is 149,896 B (400x266) displayed at 42px (`popup.css:66`); blocked page has no Sparky (`blocked.html`); timer alt is just "Sparky" (`timer.html:15`).
7. **Dead code:** `background.js:311` unused `longBreakInterval`; `:464` unused `fullData`; `:222` unused `data` in `resetTimer`; `content-overlay.js:7-10` top-level `throw` guard cannot run (content scripts are not injected into extension pages); `timer.js:462-467, 514-517, 537-541, 549-553` try/catch around `msg()` which never throws (it returns null); `lastChimeType` missing from `DEFAULTS`; `destroyShadowDOM` (`content-overlay.js:219`) never called.
8. **`msg()` null results are not guarded:** `timer.js:247` `timerData = await msg('GET_STATE'); renderTasks();` throws if the SW is unavailable; `settings.js:292-294` `renderStats(data)` with `undefined` throws.
9. **Settings polling:** `settings.js:291-295` calls `GET_STATE` every 5 s (dumps entire storage through the SW, wakes it). Use `chrome.storage.onChanged`.
10. **Two task systems:** popup writes free text `currentTask` (`popup.js:370-372`, one storage write per keystroke), timer page uses the `tasks` list with `activeTaskId`. `handleSessionComplete` (`background.js:283-305`) updates both, so a task typed in the popup can credit a pomo to an unrelated active list item. `completedTasks` and `tasks` grow without bound (10 MB local quota, no `unlimitedStorage`; no storage.sync use, so the 8 KB item limit does not apply).
11. **Notification strings not localised and partly wrong:** `background.js:351-366` hardcoded English in 55 locales; `:356` says "5-minute break" even when `shortBreakDuration` is changed. `_locales/*` contain only the name and description.
12. **Shipped files not needed at runtime (zip contents NEEDS-RUN: unzip the CWS package and list):** `plan.md`, `research.md`, `SUBMIT.md`, `CWS-LISTING.md`, `BUGS_AND_ITERATIONS.md`, `generate_icons.py`, `cws-shots/` (772K, 12 files), plus 1.1M of fonts of which the default theme uses two families. `research.md:60-66` lists old bugs (e.g. "BUG-4 tickInterval leak") already fixed or stale. The polyfill is a no-op stub and not needed for Chrome.

Other observations, not counted:
- `PRIVACY.md` does not mention the optional `onMessageExternal` export (`background.js:669-695`). It is off by default and gated, so low risk, but it is a data-leaves-the-extension path to disclose. No `externally_connectable` is declared, so any installed extension can attempt the message; the setting is the only gate.
- `UPDATE_SETTINGS` (`background.js:501-503`) writes any keys sent, with no allow-list. Only extension contexts can send it, so low risk.
- Pause keeps blocking active (`pauseTimer` `background.js:192-209` does not disable rules), and the popup shows "Blocking" for any non-idle state. Possibly intended, but a long pause locks the user out until reset.
- Sleep or lid-close during a session: on wake the session completes and credits full focus minutes (`background.js:262-263` uses configured duration, not elapsed time).
- No `innerHTML`/`eval`/remote code in the extension's own logic. The one `insertAdjacentHTML` (`popup.js:461`) inserts a static string from `lib/lovespark-footer.js`. `settings.js:151` carries a stale comment about `escHtml` (the function at `:88` is unused; the code correctly uses `textContent`).

## Timer correctness check (the "classic bug")

Clean. Evidence:
- State lives in `chrome.storage.local`: `endTime` set at `background.js:165,175-177`; `sessionEnd` is a `chrome.alarms` alarm (`:172`); handler registered at top level (`:427`).
- No `setTimeout`/`setInterval` in `background.js` (grep: none). The only global is `_initialized` (`:78`), harmless.
- Recovery on browser restart exists (`recoverTimer`, `:110-127`), though it is only called from `onInstalled`/`onStartup`.
- The `setInterval`/`setTimeout` uses in popup, timer, blocked and overlay are display-only and derive from `endTime`.

## Overlap

This extension (alarm-based Pomodoro + DNR blocker + task list), compared with `neurodivergent/focus-blossom`, `lovespark-site-blocker`, `lovespark-focus-pro`, `lovespark-pomodoro-rose`, `lovespark-gentle-timer` (manifests read for name/permissions only; `focus-blossom` is covered by another auditor; `lovespark-doomscroll` is a different tool, `storage` only).

What this one does that a generic blocker does not:
- Cycle logic: focus, short break, long break every N sessions, with auto-start flags (`background.js:237-346`, settings `autoStartBreaks/autoStartFocus`).
- Blocking is tied to the session: rules only exist during a focus session (`background.js:184-186`, removed `:330`, `:231`), including a built-in default list of 10 sites (`:34-38`).
- Task list with estimated vs completed pomos, drag reorder (`timer.js:419-481`) and per-task counts (`background.js:296-305`).
- Stats and streaks (`background.js:265-281`), a minutes badge on the toolbar icon (`:131-148`), a draggable floating timer overlay on every page (`content-overlay.js`), a styled block page with a live countdown (`blocked.js`), a Web Audio chime (no audio files), 7 themes and a Planner/Mission Control export hook (`background.js:669`).

Generic parts (a blocker does these too): the blocklist UI, DNR redirect, notification.

Recommendation:
- Keep one timer-plus-blocker. This extension is the more complete timer (alarm-based, tasks, stats). Merge `focus-blossom`, `lovespark-focus-pro`, `lovespark-pomodoro-rose` and `lovespark-gentle-timer` into it as themes or modes, if they truly are timers (not verified beyond manifests).
- Fold `lovespark-site-blocker` (`storage` + `declarativeNetRequest` only, no host permissions in its manifest) in as the always-on "blocklist" mode of this extension, and take its permission approach if it works: it is a model for dropping `<all_urls>`.
- Keep `lovespark-doomscroll` separate (scroll-time detection is a different purpose).
- Extract the shared DNR rule builder and domain validator (P1-6/P1-7) as one fleet library instead of copy-fixing it in each blocker.

## Top 3 upgrades

1. **Drop the all-pages content script and narrow host access.** Delete or lazily inject the overlay (P1-1), use optional per-site host permissions or `block` rules (P1-2), and fix the docs to match (P0-1). This removes the largest review risk, the biggest per-tab cost and the false privacy statement together.
2. **Harden the blocker.** Remove the `stateSave` alarm and per-second badge messages (P1-3, P1-4); fix the rule lifecycle (P1-5), validation and `requestDomains` matching (P1-6, P1-7), the CSP-dead Go Back button and the return-to-URL flow (P1-8, P1-9); confirm P0-2 in a browser run first.
3. **Correctness pass on timekeeping and cleanup.** Local-date reset (P1-12), single-completion guard and `autoStart` state check (P1-11, P1-13), one chime path (P1-10), then delete the dead lib files, duplicate theme/chime code and docs from the shipped package (P2-1 to P2-3, P2-12), and unify the name across store, manifest and 54 locales.
