# Audit: privacy/lovespark-adblock (store: "Pink Ad Blocker — Block Ads & Trackers", 312 users, 3 stars)

Summary
1. Blocking is network-only (DNR) on every site except YouTube: no cosmetic filtering, no `$popup`, and the bundled lists were generated 2026-09-10 (86 days old on 2026-12-05) with no refresh path except a new store release.
2. The 18 MB is 34 disabled-by-default "extra" rule shards (11.3 MB) plus core rules (4.3 MB), fonts (1.1 MB) and store screenshots (1.5 MB, excluded from the zip by `.zipignore`); the zip-relevant size is about 16.96 MB uncompressed (about 1.5 MB gzipped rules).
3. Biggest risks are the Firefox background (`importScripts` in an event page), listing claims the code does not back (pop-ups, cookie banners), GPL-3/CC BY-SA derived rules inside an MIT package, and a YouTube layer that hooks `JSON.parse` and `Map.prototype.set` page-wide.

## Facts

| Item | Value |
|---|---|
| Version | `manifest.json:4` `"version": "1.1.2"` |
| Folder size | 18,620,056 bytes (`du -sh` 18M) |
| Zip-relevant size (after `.zipignore`) | 16,957,558 bytes in 179 files: rules 15,589,827; lib 1,071,852; root 275,470; `_locales` 13,475; icons 6,934 |
| Gzipped size of all `rules-*.json` | 1,497,377 bytes (`cat rules-*.json \| gzip -9 \| wc -c`) |
| Why 18 MB | 41 rulesets declared; 34 are `_extra_` shards of up to 2,500 rules each (11,303,635 bytes), core rulesets 4,286,192 bytes, `lib/fonts` 1,108 KB (51 woff2), `cws-shots` 1,496 KB |
| Permissions | `declarativeNetRequest`, `declarativeNetRequestFeedback`, `storage`, `alarms`, `activeTab` (`manifest.json:26-32`); no `host_permissions` |
| Content scripts | 2 entries, YouTube only, `document_start`, `all_frames: true` (`manifest.json:242-274`) |
| Bytes injected per YouTube page/frame | 10,173 (`youtube-main.js` 4,029 + `youtube-logic.js` 1,612 + `youtube-content.js` 2,254 + `youtube-content.css` 2,278); 0 on all other sites |
| DNR rules | 111,683 rules total across 41 rulesets (python count over manifest paths); 29,504 in the 5 default-enabled core rulesets; 0 regex rules; `ruleset-index.json` counts match files for all 41 |
| Chrome limits | 30,000 guaranteed static rules (core uses 29,504, margin 496); 330,000 global pool; 41 rulesets declared vs 100 allowed; 50 enabled at once (planner uses `MAX_NUMBER_OF_ENABLED_STATIC_RULESETS \|\| 10`, `background.js:45`) |
| Hosts contacted | None. Only `fetch(chrome.runtime.getURL('ruleset-index.json'))` (`background.js:29`, local). Links in UI open `lovespark.love`, `ko-fi.com/joonat` on user click (`lib/lovespark-footer.js:10-13`, `settings.html:121-123`) |
| API style | `chrome.*` only (`background.js` 48 uses, `popup.js` 5, `settings.js` 6; 0 `browser.*`); `lib/browser-polyfill.min.js` 10,113 bytes is present but loaded by nothing (`grep` of html/manifest) |
| Shared-lib shasum (first 12 hex) | `lovespark-base.css` 3c756e4fc8ad; `lovespark-theme.js` a139cc974294; `lovespark-tokens.css` a5246e1b5024; also footer.js d8339701ce42, popup.js ea858995bae3, stats.js 44e4b46c60cd, badge.js a5863090f5db, lifecycle.js ef4ecc6105a5, fonts.css ce568441004d. All identical in all five audited extensions |
| Name (from `_locales/en/messages.json`) | "Pink Ad Blocker — Block Ads & Trackers", 38 chars |
| Description | "Cute pink ad blocker that blocks ads, pop-ups & trackers. Faster, cleaner browsing — no data collection, always free.", 117 chars (CWS limit 132) |
| List dates | `rules-metadata.json` `generatedAt` 2026-09-10T19:10:10.944Z; `rules-easylist.json` last commit 2026-10-07 (750ebb9); `rules-ads.json` last commit 2026-06-21 (07f8dd2); `rules-youtube.json` 2026-10-07 |
| Theme selector | Dropdown (button + menu, menu header "Change Theme"), `popup.html:20-31`; trigger `aria-label="Change theme"`; themes retro/dark/beige/slate (`popup.js:4`) |
| Mascot | Present with alt: `popup.html:18` `alt="Sparky — LoveSpark mascot"`; `settings.html:14` same |

## P0 (broken or policy risk)

### P0-1 Firefox background script likely throws on line 6 (NEEDS-RUN)
`manifest.json:20-25`
```
"background": { "service_worker": "background.js", "scripts": [ "background.js" ] },
```
`background.js:6`
```
importScripts('ruleset-planner.js');
```
Why it matters: Firefox runs `background.scripts` as an event page (a document), where `importScripts` is not defined [unverified: confirm in a Firefox run]. A ReferenceError at line 6 stops the whole file: no message handlers, so the popup toggle, whitelist, intensity and stats do nothing, although static rulesets enabled in the manifest keep blocking. The extension ships a Firefox build (`SUBMIT.md` lists `lovespark-adblock-firefox.zip`).
Fix: load `ruleset-planner.js` as a second entry in `scripts` for the Firefox manifest (it already attaches to `globalThis`), keep `importScripts` only in the Chrome manifest; or `import` as a module with `"type": "module"` in both.
NEEDS-RUN: `about:debugging` > Load Temporary Add-on (Firefox 128+) with the Firefox build, open the background console, check for "importScripts is not defined", then click the popup toggle and watch for `Could not establish connection`.

### P0-2 MIT licence over GPL-3.0 / CC BY-SA derived data (policy)
`ATTRIBUTION.md:5-6,16-21` states the generated `rules-easylist*.json`, `rules-easyprivacy*.json`, `rules-fanboy-annoyances*.json` "carry the list licenses" (GPL-3.0 + CC BY-SA 3.0, share-alike) while `manifest`/README ship the package as MIT. Those files are 15.5 MB of the package, so the zip is not cleanly MIT, and the per-rule attribution is not shown in the store listing. `.zipignore` does not exclude `ATTRIBUTION.md`, so the notice does ship.
Fix: state in LICENSE/README that `rules-*.json` generated files are GPL-3.0/CC BY-SA 3.0 (data) and the rest MIT; add the licence names to the store description's "Open source" line; or build the rules in CI and keep them out of the MIT tree. Joona's call after a legal read.

### P0-3 Store copy claims behaviour the code does not implement
- Pop-ups: description says "blocks ads, pop-ups & trackers" (`_locales/en/messages.json` extDescription; `CWS-LISTING.md:32,36`). The converter skips `$popup`/`$popunder`: `scripts/build-rules.mjs:42-47` `'popup',\n  'popunder',` in `UNSUPPORTED_OPTIONS`; DNR has no pop-up resource type, and no rule in `rules-*.json` carries pop-up semantics (`rules-metadata.json` lists no `popup` entry). No content script exists outside YouTube (`manifest.json:242-274`), so no window.open handling.
- Cookie banners/overlays: `CWS-LISTING.md:39-40` "Strong (+ annoyances like cookie banners and overlays)". Strong adds only 260 network rules (60 + 200 core, `ruleset-index.json`) and `rules-metadata.json` shows 24,560 EasyList lines skipped as `cosmetic-or-scriptlet` (cookie-banner hiding is cosmetic).
Why it matters: CWS "misleading metadata" policy and 3-star reviews. Fix: reword to "blocks ads and trackers (network rules) and YouTube video ads" or add the missing features (see Top 3).

## P1 (user-visible or performance)

### P1-1 No cosmetic filtering outside YouTube; lists stale and cannot refresh
`rules-metadata.json` skipped `"cosmetic-or-scriptlet": 24560` EasyList lines and 44,926 Fanboy Annoyance lines; `rules-easylist.json` is the first 22,500 of 51,367 compatible rules (`build-rules.mjs:175-179` budget split 15% allows / 65% hostname blocks). `generatedAt` 2026-09-10, 86 days before this audit; the only refresh route is rebuild + new store version (`README.md`: "The installed extension never fetches lists"). Empty ad boxes, sponsored blocks, and first-party ads remain on most sites, which is the likely driver of the 3-star rating [unverified: read the store reviews].
Fix: (a) scheduled CI job (weekly) running `npm run build:rules`, running tests, opening a PR; (b) add a generated cosmetic ruleset applied through a single registered content script (`scripting.registerContentScripts` needs host permission; alternative is `content_scripts` with `matches: <all_urls>` and a small generated CSS, which raises the CWS permission review); (c) compare with uBlock Origin Lite and AdGuard MV3, which ship DNR rulesets plus cosmetic/scriptlet layers [unverified: details of their current default lists].

### P1-2 YouTube MAIN-world hooks run on every `JSON.parse` and `Map.set` in the page
`youtube-main.js:73` `wrap(win.JSON, 'parse', (result) => pruneAny(result));` and `:82` `wrap(win.Map?.prototype, 'set', ...)`; `pruneAny` calls `enabled()` which reads `documentElement.dataset` on every call (`:12-14`), then loops 4 keys plus Shorts filter (`:20-48`). YouTube calls both thousands of times per session. Injected on `all_frames` including `youtube-nocookie.com` embeds on third-party pages (`manifest.json:245-248,255`).
Fix: cache the flag in a variable updated by a `MutationObserver`-free `CustomEvent` from the isolated script; early-return in the `JSON.parse` wrapper unless the result has own keys `responseContext`/`playerResponse`/`adPlacements`; drop the `Map.set` hook unless a test shows it is still needed.
NEEDS-RUN: Chrome DevTools Performance recording, 20 s of a watch page on a throttled 6x CPU slowdown, with and without the extension; compare scripting time and `JSON.parse` self time.

### P1-3 YouTube content layer scans the DOM on every mutation and every `timeupdate`
`youtube-content.js:36-41`
```
observer = new MutationObserver(queueScan);
observer.observe(root, { childList: true, subtree: true, attributes: true, attributeFilter: ['class'] });
document.addEventListener('timeupdate', queueScan, true);
```
`queueScan` schedules `setTimeout(scan, 0)` (`:26`), so the debounce is effectively zero; `scan` calls `root.querySelector('.html5-video-player.ad-showing, ...')` over the whole document (`youtube-logic.js:23-25`). `timeupdate` fires about 4 times a second per video. On a slow PC with YouTube's heavy DOM churn this is constant main-thread work.
Fix: observe only `#movie_player` (found via `yt-navigate-finish`) with `attributeFilter: ['class']`, `subtree: false`; drop `childList` on the whole document; gate scan to run only when the class `ad-showing`/`ad-interrupting` appears; throttle `timeupdate` to 250 ms.
NEEDS-RUN: Performance panel recording of a watch page, count `scan` calls per second.

### P1-4 Stats via 1-minute alarm: SW wakes 1,440 times a day and may hit the `getMatchedRules` quota
`background.js:110-111`
```
chrome.alarms.create('dailyReset', { periodInMinutes: 60 });
chrome.alarms.create('pollStats', { periodInMinutes: 1 });
```
plus `getMatchedRules` also on every popup open (`background.js:323`). Chrome documents a per-interval call quota for `getMatchedRules` (`MAX_GETMATCHEDRULES_CALLS_PER_INTERVAL`, 20 per 10 minutes) [unverified: re-read the current docs]; 10 alarm calls plus popup opens can exceed it, and the catch at `:191-192` only logs, so counts silently under-report. The code comment at `:159-161` already admits it is a lower bound. It also counts `allow` rule matches (547 allow rules in `rules-easylist.json`) as "blocked" because `info` has no action type (`:183-188`).
Fix: drop the alarm poll; use `declarativeNetRequest.setExtensionActionOptions({displayActionCountAsBadgeText:true})` (already enabled `:66`) as the only count, and poll only on popup open with a try/catch for quota.
NEEDS-RUN: unpacked vs packed: open the popup 25 times in 10 minutes in a packed build and check the SW console for "quota".

### P1-5 Planner enables up to ~107k rules on Medium with no UI disclosure
`background.js:37-51` + `ruleset-planner.js:12-33`: after the 29,504 core rules, every `_extra_` shard is enabled while `capacity` (from `getAvailableStaticRuleCount`) and `maxEnabled` allow (37 rulesets on Medium). The settings page shows no ruleset count; `CWS-LISTING.md:42` describes it only as "capacity-aware". The global pool is shared with every other installed DNR extension, so behaviour differs per user and per day, and a user can lose supplemental rules after another extension is installed (the code re-plans on `onStartup` only, `:124-132`).
Fix: show "N rules active" in settings from `getEnabledRulesets()` + `ruleset-index.json`; re-plan on `chrome.declarativeNetRequest` capacity errors and on a daily alarm.
NEEDS-RUN: in Chrome with another DNR blocker installed, read `chrome.declarativeNetRequest.getEnabledRulesets()` from the SW console on Medium.

### P1-6 Manifest declares both `service_worker` and `scripts`
`manifest.json:20-25`. Chrome ignores `scripts` and may print a manifest warning; Firefox ignores `service_worker`. One manifest feeds both stores, so the Chrome build carries a Firefox-only key. Fix: generate two manifests in the build step.
NEEDS-RUN: load unpacked in Chrome, open `chrome://extensions` > Errors, look for a manifest warning.

### P1-7 Disabled/whitelisted YouTube still strips ads on first paint
`youtube-main.js:12-14` treats a missing flag as "on" (`!== 'off'`); the flag is written by `youtube-content.js:63-67` after an async `chrome.storage.local.get`. Inline `ytInitialPlayerResponse` is assigned before that reply may arrive, so a whitelisted or paused user can still have ad data removed on first load, and the CSS needs `="on"` (`youtube-content.css:1`).
NEEDS-RUN: whitelist youtube.com, hard-reload a watch page, log `ytInitialPlayerResponse.adPlacements` in the page console.

### P1-8 Firefox minimum version vs MAIN-world scripts
`manifest.json:285` `"strict_min_version": "113.0"` while `"world": "MAIN"` (`:254`) content scripts need Firefox 128+ [unverified]. On 113-127 the YouTube remover would silently not run in the page world. Fix: raise `strict_min_version` to 128.

## P2 (cleanup)

- All 55 locale files are byte-identical to English (`_locales/*/messages.json`, python compare: 55 of 55 equal). They add 54 x 245 bytes and promise localisation that is not there. Fix: remove them or translate.
- `lib/lovespark-theme.js` is loaded (`popup.html:77`) but unused; `popup.js:3-37` re-implements the same theme init; `settings.js:3-37` duplicates it a third time. Fix: call `LoveSparkTheme.init()` and delete the copies.
- Theme set `retro/dark/beige/slate` (`popup.js:4`) differs from the fleet names in `Claude x LoveSpark/CLAUDE.md` (bubblegum/retro/noir/beige). Trigger text shows the current theme, with "Change Theme" only inside the menu header (`popup.html:25`).
- `popup.js:102` `setInterval(rotateCuteMsg, 3500)` runs for the life of the popup and ignores `prefers-reduced-motion` (CSS handles animation only, `popup.css:396`); messages say "since 2025" (`popup.js:44`).
- `settings.html:121-123` three different app names link to the same URL `https://lovespark.love`.
- `settings.js:212-230` whitelist import does not normalise `https://`/`www.` like `addDomain` does (`:192`), silently drops invalid entries and truncates to 1,000 (`background.js:285`); UI shows merged list until `storage.onChanged` repairs it.
- `settings.js:98-105` ignores an `{error}` from `SET_INTENSITY`, so a failed apply looks successful.
- `background.js:365` `REMOVE_WHITELIST` does not lowercase `msg.domain`.
- `background.js:202-208` `writeStats` is a read-modify-write with no lock; the debug listener and alarm poll can lose counts (dev mode only).
- `.zipignore` does not list `README.md`, `BUGS_AND_ITERATIONS.md`, `PRIVACY.md` or `ATTRIBUTION.md` (about 33 KB), so they ship in the zip (ATTRIBUTION is wanted; the others are not).
- `mascot.png` is 149,896 bytes shown at `width="32" height="32"` (`popup.html:18`); `lib/fonts` ships 51 woff2 (1,108 KB) for a popup that uses a few.
- README says "111,419 network rules"; the files contain 111,683 (python count).
- `default_title` is hard-coded English (`manifest.json:18`) rather than `__MSG_extName__`.
- Allow rules priority 10 beat every block, including `$important` (priority 2): `build-rules.mjs:89,124`. ABP semantics keep `$important` above exceptions.
- `isUrlFilterCaseSensitive:false` is emitted on every rule (`build-rules.mjs:85`); it is the default and only adds bytes before gzip.

## Security and privacy review
- `innerHTML`/`insertAdjacentHTML`: only `popup.js:244` with the static `LoveSparkFooter.render()` string; no page data. `eval`/`new Function`: none (`grep`). Network: none. No remote code or lists. CSP `manifest.json:280` `script-src 'self'; object-src 'self'; font-src 'self'`.
- `declarativeNetRequestFeedback` shows a "read browsing history" style warning at install [unverified] and is used only for the counter; if P1-4 drops polling it could be removed.

## Top 3 upgrades
1. Add a weekly CI rebuild of the lists (with date shown in settings) and a generated cosmetic-filter layer, so coverage and age compete with uBlock Origin Lite / AdGuard MV3 [unverified specifics].
2. Make the Firefox build real: separate manifests, fix `importScripts`, raise `strict_min_version`, and run the smoke test on Firefox; remove unsupported claims (pop-ups, cookie banners) or implement them.
3. Cut YouTube cost: scoped observer on `#movie_player`, cached enable flag, remove the `Map.set` and unconditional `JSON.parse` hooks, and measure on a throttled profile.
