# Audit: Focus Blossom (neurodivergent/focus-blossom)

- Verdict: no content scripts, no network requests, no remote code, no innerHTML with page data. The privacy and injection posture is clean. All the real problems are friction that can be bypassed, a loose DNR match, unvalidated import, popup/zip drift and docs that contradict code.
- Counts: P0 = 0, P1 = 11, P2 = 12. No P0 was provable by static read; two items are marked NEEDS-RUN and could be promoted.
- Method: static read of every non-vendored JS/HTML/CSS file, the manifest and the locale files. Behavioural claims are marked NEEDS-RUN. Line numbers come from `cat -n` / `grep -n`.

## Facts

| Item | Value |
|---|---|
| Version | manifest `1.0.48` (manifest.json:4). cws-listing.json says `1.0.42`, PRIVACY.md says `1.0.44`, SUBMIT.md says `1.0.44` |
| Folder size | `du -sh` 2.7 MB. cws-shots 836 KB, lib/fonts 1108 KB, fonts 128 KB, _locales 224 KB (55 files) |
| Code bytes (wc -c) | background.js 14,438; garden.js 47,702; garden-sprites.js 2,519; blocked.js 7,569; popup.js 11,399; settings.js 5,383; affirmations.js 2,050 |
| CSS bytes | popup.css 13,815; blocked.css 6,905; settings.css 9,540; lib/lovespark-base.css 3,166; lib/lovespark-tokens.css 5,128; lib/lovespark-footer.css 1,635; fonts/fonts.css 1,295 |
| Permissions | `storage`, `alarms`, `notifications`, `declarativeNetRequest` (manifest.json:6-11) |
| Host permissions | `<all_urls>` (manifest.json:12-14) |
| content_scripts | none. Bytes injected into web pages: **0** |
| WAR | 19 resources, `matches: <all_urls>` (manifest.json:29-55) |
| CSP | `script-src 'self'; object-src 'self'; font-src 'self'` (manifest.json:62-64) |
| Hosts contacted | none. No `fetch(`, `XMLHttpRequest` or `WebSocket` anywhere. Links only: lovespark.love, ko-fi.com/joonat, mailto:joona@lovespark.love, github.com/Joona-t, joona-t.github.io. All are user-clicked anchors with `rel="noopener noreferrer"` (settings.html:95-97, lib/lovespark-footer.js:10-16) |
| Shared-lib hashes (12-char prefix) | base.css `3c756e4fc8ad`, theme.js `a139cc974294`, tokens.css `a5246e1b5024`. All three match the fleet values |
| API style | `chrome.*` throughout, no polyfill (lib/browser-polyfill.min.js is named in .zipignore but absent from lib/) |
| Name | `Focus Blossom: Site Blocker & Digital Detox`, 43 chars (CWS limit 75) |
| Description | `Every blocked site grows a flower garden. The longer you resist, the more it blooms 🌸`, 85 chars (limit 132). The emoji counts as 2 UTF-16 units. |
| Locales | 54 non-English folders plus `en`. `en` has 73 keys. **Every other locale has 2 keys (extName, extDescription), and all 108 values are English copies** (checked by script) |
| Theme selector | dropdown with header "Change Theme" (popup.html:20-24, key `popupChangeTheme` at _locales/en/messages.json:36). Compliant with the rule. |
| Mascot | present with alt "Sparky — LoveSpark mascot" in popup.html:15, popup.html:30, blocked.html:19, settings.html:14 |
| Zip (per .zipignore) | ships about 99 files after the .zipignore and `cws-shots/` are removed (my count of the source tree). The build script `scripts/build-zips.sh` is **not in this repo copy**, so I could not confirm what else it excludes. CHANGELOG.md:7-9 (v1.0.33 entry) says it omits `BUGS_AND_ITERATIONS.md`, `generate_*.py`, `.claude/`, `*.md.bak`. It says nothing about CWS-LISTING.md, STORE-LISTING.md, PRIVACY.md, SUBMIT.md, SHIP-REPORT-*.md, cws-listing.json, CHANGELOG.md or README.md. |

## Findings

### P1: user-visible, functional or privacy

**P1-1. Friction is cosmetic: five paths unblock a site with no friction.**
- `popup.js:221-222`
  ```
  if (!confirm(chrome.i18n.getMessage("confirmUnblock", [domain]))) return;
  await chrome.runtime.sendMessage({ type: "unblockSite", domain });
  ```
  The popup's Unblock button needs one `confirm()` even when friction is "high" (30 s timer plus typing the domain). The friction code lives only in blocked.js:128-228.
- `popup.js:225-227` (Remove) deletes the garden and the DNR rule with the same single `confirm()` (background.js:206-223).
- `settings.js:78` / `settings.js:111`: `frictionSelect.addEventListener("change", saveSettings)`. Setting friction to "low" takes one click and has no friction of its own.
- `settings.js:146`: `chrome.storage.local.set(data)` (import) can set any `settings` or `gardens` state.
- Why it matters: the listing promises "UNBLOCK FRICTION ... the cost is the point" (cws-listing.json description). For a self-control tool aimed at impulsive users, the friction can be skipped in two clicks.
- Fix: apply friction in the service worker, not in the UI. `unblockSite` should require a one-time token that the blocked page obtains after the timer elapses, with the timestamp held in the SW. Make popup Unblock open blocked.html's friction flow. Gate lowering the friction level behind the same flow, or add a cooldown (for example, a change takes effect after 10 minutes).

**P1-2. Duplicate click handlers in the friction overlay (double unblock, double 50% decay).**
- `blocked.js:214-227`
  ```
  cancelBtn.addEventListener("click", () => {...}, { once: true });
  ...
  confirmBtn.addEventListener("click", async () => {...}, { once: true });
  ```
  Each call to `startFriction` adds a new confirm listener. Cancel does not remove the old one. The Escape handler (blocked.js:118-124) hides the overlay without clearing the interval or the listeners.
- Failure: open the overlay, Cancel, open it again, then Confirm. Two `unblockSite` messages are sent. Garden decay is applied twice (background.js:198, 0.5 x 0.5 = 75% loss) and `totalGardensDestroyed` goes up by 2 (background.js:191).
- Escape path: an old interval and an old `checkReady` closure stay alive. The old closure can re-enable the Confirm button (blocked.js:210) before the new 30 s timer ends. This is a friction bypass. NEEDS-RUN: open friction on "high", wait 25 s, press Escape, reopen, type the domain, and see whether Confirm enables at about 30 s after the first open.
- Fix: register listeners once outside `startFriction`, keep one state object, and have a single `closeOverlay()` used by Cancel and Escape that clears the interval, aborts the controller and stops the renderer.

**P1-3. DNR matching is too loose (over-blocks lookalike hosts).**
- `background.js:150` and `background.js:342`: `urlFilter: \`||${domain}\``. With `||x.com` and no `^` terminator, the filter matches any host that begins at a label boundary with those characters. That includes `x.comcast.net`, `reddit.com.au` and `x.company.com`.
- It does not block subdomains differently from the apex, so there is no bypass. The problem is collateral blocking of unrelated sites.
- Fix: use `condition: { requestDomains: [domain], resourceTypes: ["main_frame"] }`. It matches the domain and all subdomains exactly. Alternatively use `urlFilter: \`||${domain}^\``.
- NEEDS-RUN: add `x.com`, then open `https://x.comcast.net`.

**P1-4. Import is unvalidated, and domain validation exists only in the popup.**
- `settings.js:139` checks only `typeof data.gardens === "object"`. Line 146 then calls `chrome.storage.local.set(data)` with every key of the file.
- `DOMAIN_RE` and `isValidDomain` live in popup.js:251-257. background.js `blockSite` (134-154) and `syncBlockingRules` (324-346) interpolate whatever key is in `gardens` straight into `urlFilter`.
- Failure: a hand-edited or shared backup with a garden key such as `""`, `"*"` or `"a"` and `isBlocked: true` produces a rule that blocks every main-frame navigation at next browser start (`||` + empty string). The user's browser then loads only the blocked page.
- Other failures:
  - A garden missing `lastGrowthTick` gives `new Date(undefined).getTime()` = NaN (background.js:243). `Math.min(NaN, ...)` is NaN, so `totalBlockedMs` becomes NaN (line 248) and is saved as null.
  - Import never calls `syncBlockingRules`, so imported blocks do nothing until restart.
  - Importing overwrites `ruleIds` and `nextRuleId`, so the map no longer matches the live dynamic rules. Orphan rules remain, and a new domain can reuse an ID and replace another domain's rule (`removeRuleIds:[ruleId]` at background.js:139).
- Fix:
  - Move `isValidDomain` into the SW and apply it in `blockSite`, `syncBlockingRules` and import.
  - Whitelist the import keys (`gardens`, `settings`, `stats`, `theme`) and coerce numbers and dates.
  - Rebuild `ruleIds` from scratch on import.
  - Call `syncBlockingRules()` after import by sending a message to the SW.

**P1-5. Web pages can detect that the extension is installed (WAR `<all_urls>`), and settings.html and the page scripts are exposed.**
- `manifest.json:29-55`: 19 resources including `settings.html`, `settings.js`, `garden.js` and `lib/lovespark-footer.js`, with `"matches": ["<all_urls>"]`.
- Any website can probe `chrome-extension://<id>/mascot.png`, and the ID is public on the CWS. That reveals that the visitor uses an ADHD / digital-detox tool, which is the same category of fingerprinting the privacy policy rules out.
- The pages can be embedded, which allows clickjacking of blocked.html's unblock link on friction "low". blocked.html has no `frame-ancestors` equivalent.
- BUGS_AND_ITERATIONS.md (2026-02-26 entry) says only blocked.html needed to be web accessible for the DNR redirect. Everything else was added later.
- Fix:
  - Reduce WAR to `blocked.html` and the files it loads (blocked.css/js, garden*.js, affirmations.js, mascot.png, fonts, i18n-html.js).
  - Remove `settings.html`, `settings.css`, `settings.js` and `lib/lovespark-footer.*`.
  - Add `"use_dynamic_url": true` so the URL is not stable across sessions.
  - In blocked.js, refuse to run when `window !== window.top`.
- NEEDS-RUN: after trimming, confirm the DNR redirect still lands on blocked.html from a link click, from the address bar and from a bookmark.

**P1-6. `<all_urls>` host permission is broader than the feature needs.**
- `manifest.json:12-14`. The extension has no content scripts, no `tabs` permission, no `webRequest` and no `scripting`. The only consumer is the DNR `redirect` action, which requires host access to the request URL (cws-listing.json permission_justifications.host_permissions says exactly this).
- CWS review treats `<all_urls>` as a "broad host permission" and slows review. Install-time wording becomes "Read and change all your data on all websites" for a blocker that reads nothing.
- Fix:
  - Use `optional_host_permissions: ["<all_urls>"]` plus `chrome.permissions.request({origins:[\`*://*.${domain}/*\`]})` when the user adds a site.
  - Or declare `declarativeNetRequestWithHostAccess` and request origins per domain.
  - Tradeoff: one permission prompt per added site, and the 4 presets would each prompt. Offer a "request all at once" flow.
  - Decision for Joona; worth doing because 9 users means a small blast radius for the migration.

**P1-7. Popup performance: every garden card builds 4 offscreen blurred cloud canvases, and every expand click rebuilds all cards.**
- `garden.js:79-80`: the constructor calls `_generateClouds` and `_buildCloudStamps` unconditionally, including for `thumbnailMode`. `_buildCloudStamps` (106-225) creates two 260x150 canvases per variant and runs a `blur(5px)` filter (line 216) = 8 canvases and 4 blur passes per card.
- `popup.js:122` creates a renderer per card. `popup.js:201` calls `renderGardens()` (which re-creates every card and every renderer) on each expand/collapse. `popup.js:231` does the same after each action.
- With 15 gardens: 60 blur passes and 120 canvases every time the popup opens or a card is clicked. Each renderer also does `new Image()` for mascot.png (garden.js:60).
- Fix: build the cloud stamps once per flower type in a module-level cache. Skip them entirely in thumbnail mode. Toggle `.expanded` on the existing card instead of calling `renderGardens()`.
- NEEDS-RUN: Performance panel on the popup with 15 gardens, 4x CPU throttle.

**P1-8. Popup thumbnails never show Sparky (image-load race).**
- `garden.js:62-63` sets `mascotLoaded` only in `onload`. `garden.js:994` is `if (!this.mascotLoaded) return;`. `popup.js:123` calls `renderStatic` right after construction, and nothing redraws.
- So the popup thumbnails are drawn before the image is decoded. The listing's "Sparky walks around" is true only on blocked.html (animated loop) and in the friction preview (which animates).
- Fix: share one preloaded `Image` and `await img.decode()` before the first static draw, or redraw in the onload callback.
- NEEDS-RUN: open the popup with one garden and look for the mascot in the card.

**P1-9. Blocked page can be left on "Growing..." forever, and notification clicks can land there.**
- `blocked.js:6` returns if `domain` is missing. `blocked.js:16-17`: `const garden = gardenResp.gardens[domain]; if (!garden) return;` leaves the loading state (blocked.html:11) up.
- Reachable via `background.js:116-118` (clicking a stage notification for a garden the user has since removed), a stale rule after import (P1-4), or bookmarks. There is no try/catch around the `sendMessage` calls (blocked.js:11-14). If the SW throws, `sendResponse` is never called (see P1-11) and `gardenResp` is `undefined`.
- Fix: render an explicit empty state with a link to the popup. Wrap the init in try/catch.

**P1-10. Documentation and listing contradict the code.**
- Medium friction: `cws-listing.json` and STORE-LISTING.md:44 say "Medium: 30-second timer". Code is `waitSeconds = 10` (blocked.js:166).
- Alarm: cws-listing.json permission_justifications.alarms says "recurring 1-minute alarm ... A separate daily alarm resets streak counters at local midnight". Code is `periodInMinutes: 5` (background.js:361) and an hourly alarm (364) that increments streaks and never resets them at midnight (background.js:279).
- PRIVACY.md:16 mentions "schedule/blocking options", and PRIVACY.md:19, 46 and 47 mention reminders, "timing gentle reminders" and "nudging you back to focus". None of that exists (the only notification is stage-up, background.js:99-109).
- cws-listing.json says it stores "daily affirmation history". Nothing is stored. The affirmation is computed from the date (affirmations.js:29-32).
- Version drift: 1.0.42 / 1.0.44 / 1.0.48 across cws-listing.json, PRIVACY.md and manifest.
- Why it matters: CWS review compares permission justifications to behaviour. Inaccurate text is a policy risk, and the privacy policy describes features that do not exist.
- Fix: correct the five statements and generate version strings from the manifest.

**P1-11. Popup tokens drift from the fleet, so the 1.0.48 "token re-sync" does not reach the popup.**
- popup.css:1-60 and popup.css:405-480 carry their own copies of the `--ls-*` variables and the dark/beige/slate theme blocks. popup.html:9-10 loads `lib/lovespark-base.css` before popup.css ("popup.css overrides any drift").
- Diff against `lib/lovespark-tokens.css` (script): popup.css has no `--ls-btn-hover-bg` or `--ls-focus-ring`, and differs on `--ls-glass-border` in dark (`#4a4a4a` vs `#3e3e3e`). These are the contrast fixes that CHANGELOG.md:3-7 (1.0.48) claims to have synced.
- .zipignore:18 strips `lib/lovespark-base.css`, which also pulls in `lovespark-tokens.css` through `@import` (lib/lovespark-base.css:5). popup.html:9 and popup.html:95 still reference base.css and theme.js. In a zip built with that .zipignore both are 404. The popup then runs entirely on its stale copy. BUGS and SHIP-REPORT-v1.0.33.md:145 wrongly record those files as "unused".
- Fix: delete the duplicated blocks from popup.css, link `lib/lovespark-tokens.css` directly in popup.html (as settings.html does), and remove `lovespark-base.css` and `lovespark-theme.js` from .zipignore or from popup.html.
- NEEDS-RUN: unzip the real store zip and diff its popup against the repo.

### P2: cleanup, correctness at the edges, consistency

**P2-1. Read-modify-write races on `gardens` and `stats`.** background.js:134-176 reads gardens, awaits `assignRuleId` and DNR calls, then writes. `creditGrowth` (232-265) and `updateStreaks` (267-289) do the same on 5-minute and hourly alarms. A popup click landing in between loses an update or a growth tick. `assignRuleId` (40-48) can hand the same ID to two concurrent calls. Fix: serialize all mutations behind one promise queue in the SW, or store each garden under its own key.

**P2-2. Message handler has no error path.** `background.js:395-451` runs an async IIFE with no try/catch. A throw leaves `sendResponse` uncalled, the port closes, and callers (popup.js:49-52, blocked.js:11-14, settings.js:55) see `undefined` and then a TypeError. Fix: wrap in try/catch and reply `{error}`.

**P2-3. "Total blocked" stat is inflated by the speed multiplier.** `background.js:247-258`: `boosted = Math.floor(elapsed * multiplier)` is added to `stats.totalBlockedTimeMs`, so with 10 sites the "Total blocked" figure (popup.js:89) shows 1.9x real time. The popup also excludes the live elapsed time that gardens include. Keep real time and boosted growth separate.

**P2-4. The multiplier can be gamed.** Up to 16 throwaway blocked domains give 2.5x growth to every garden (background.js:14-23). Probably acceptable, but it rewards padding the list. Count unique registrable domains or cap at a smaller value.

**P2-5. SW wakes and storage writes are avoidable.** `growthTick` every 5 min (background.js:361) wakes the worker about 288 times a day and rewrites `gardens` and `stats` each time. `dailyStreak` every 60 min (364) wakes 24 times a day for a once-a-day job. Growth is a pure function of `blockedSince`/`lastGrowthTick` and the clock, and `getGardens` already computes live display values (background.js:413-427). Fix: credit lazily on read, on unblock and on startup. Keep one daily alarm (`when:` next local midnight) for streaks and stage-up notifications.

**P2-6. Canvas animation is uncapped.** `garden.js:248` runs `requestAnimationFrame` redrawing the whole scene every frame (sky, hills with a 4 px `lineTo` loop at garden.js:543, ground, 38 save/restore pairs, particles). `window.matchMedia` is called on every frame (line 246). The refresh rate is not capped (120-144 Hz screens render at full rate). rAF does pause in hidden tabs. `render(totalBlockedMs, stage)` closes over the initial values, so the canvas never reflects the 30 s info-panel polling (blocked.js:81-88). `blocked.js:81` uses `setInterval` rather than reacting to visibility. Fix: cap to 30 fps, cache the static layers (sky, hills, tree) on an offscreen canvas, read `matchMedia` once and listen for changes, re-render on stage change. NEEDS-RUN: DevTools Performance with 3 blocked tabs.

**P2-7. Blocked canvas is not responsive.** `blocked.js:41` sizes the canvas once. There is no resize listener, so resizing the window or moving to a monitor with a different DPR leaves a stretched canvas.

**P2-8. Keyboard users cannot open Settings.** `popup.html:84-86` is an `<a role="button" tabindex="0">` with no `href`. `popup.js:312` only listens for `click`. Enter and Space do nothing. Fix: use a real `<button>` or add a keydown handler.

**P2-9. A11y structure.**
- Garden cards are `role="button"` and contain real buttons (popup.js:99-101, 169-189), which is nested interactive content.
- `#gardenGrid` is `aria-live="polite"` and is fully rebuilt on each render (popup.js:68), which causes noisy announcements.
- blocked.html:41 has `aria-modal="true"` but focus is never moved into the overlay or trapped, and Escape (blocked.js:118-124) does not restore focus.
- Almost every blocked.html element carries `aria-live="polite"` (lines 11, 13, 21-33, 41, 51, 54).
- The popup shows the affirmation even when the user turned affirmations off (popup.js:318, versus `settings.showAffirmations` honoured at blocked.js:91).

**P2-10. Locale folders are 53 copies of English.** 54 folders each hold 2 keys that are identical to `en` (script check), and none translate the UI. That produces store-listing locales that read English, and `lib/i18n-html.js` has nothing to apply in those languages. `_locales/en_US`, `en_GB`, `en_AU` duplicate `en` as well. Either translate, or delete all but `en` (224 KB, 55 files saved). `blockedFrictionPrompt` (en/messages.json:57) is the only unused key (the `notifyStage*` and `stage*Label` keys are used dynamically via template strings).

**P2-11. Dead code and duplicated constants.**
- `isEnabled` is written (background.js:85, 378; settings.js:75) and never read.
- `GROWTH_STAGES` is defined in background.js:4-10 and again in garden-sprites.js:67-73. `ALIASES` is defined in background.js:293-296 and popup.js:261-264. Theme code is copied in popup.js:3-42 and settings.js:3-42 while lib/lovespark-theme.js is loaded but "intentionally not called" (popup.html:93-95). Drift risk.
- `legacyHashRuleId` (background.js:58-64) is a migration that has run on every start since 1.0.34.
- `lib/lovespark-footer.js` is the only lib JS that is used. `lib/lovespark-badge/lifecycle/popup/stats.js` are present in source (5,209 bytes) and excluded from the zip.
- fonts/ and lib/fonts/ both exist; `fonts/` holds `press-start-2p.woff2`, which is used by fonts.css.

**P2-12. Packaging hygiene.**
- .zipignore does not list CWS-LISTING.md, STORE-LISTING.md, PRIVACY.md, SUBMIT.md, SHIP-REPORT-*.md, cws-listing.json, generate_icons.py, generate_mascot.py, CHANGELOG.md, README.md, LICENSE or .gitignore. The build script is not in this repo copy, so I could not tell which of these ship. If any do, they only add weight, and the listing/ship reports expose internal notes.
- `manifest.json:16-19` carries both `service_worker` and `scripts` in the background block. That is the usual cross-browser pattern, but Chrome logs a warning on versions that do not accept both keys. NEEDS-RUN: load unpacked in current Chrome and read the extensions page error list.
- Manifest has no `minimum_chrome_version` while the code uses `??=` (background.js:194) and DNR `extensionPath` redirects. No `action.default_title`.
- DNR rules do not apply in Incognito unless the user allows the extension there. This is undocumented and gives an easy bypass. Mention it in the listing or in the settings page.
- Reading the garden state, `blocked.js:226` navigates to `https://${domain}` on unblock. The domain is a stored key, so there is no open redirect. Whether the garden key can be attacker-controlled depends on P1-4 (import).

## Checks that came back clean

- No `innerHTML` with data. The only `insertAdjacentHTML` is popup.js:325 with the static string from lib/lovespark-footer.js:9-20. `blocked.js` uses `textContent` for the domain (blocked.js:51) and the `domain` query parameter only selects an existing garden key (16-17), so a crafted `?domain=` shows nothing.
- No `eval`, `new Function`, remote script or `fetch`. CSP is `script-src 'self'`.
- No open redirect: the "Go Back" button uses `history.back()` or `window.close()` (blocked.js:96-102).
- No `setInterval` for DOM watching. No MutationObservers. No `tabs` or `webNavigation` permission (blocking uses DNR as it should).
- SW has no module-level state that matters. Alarms are guarded against duplicates (background.js:360-365).
- Storage is `chrome.storage.local`, not sync. Data per garden is about 250 bytes, so quota is not a concern. Unblocked gardens are never pruned, but growth is linear and small.
- `rel="noopener noreferrer"` is on all external links.

## Overlap

What Focus Blossom does that a generic blocker does not:

| Feature | Where |
|---|---|
| Per-site garden that grows with time blocked (5 stages: seed, sprout, bud, bloom, garden) | background.js:4-10, 232-265; garden.js (canvas scene) |
| Garden decays by 50% on unblock (loss aversion instead of shame) | background.js:197-199 |
| Growth speed multiplier by number of blocked sites | background.js:14-23 |
| Per-site streaks, longest streak and total stats | background.js:267-289; popup.js:83-94 |
| Unblock friction levels: low, medium (10 s), high (30 s plus typing the domain) with a destruction animation preview | blocked.js:128-228; garden.js:261-290 |
| Daily self-compassion affirmations | affirmations.js:1-32 |
| Sparky mascot that walks and waters the garden | garden.js:889-1200 |
| Stage-up notifications | background.js:99-109 |
| JSON export and import of gardens | settings.js:115-154 |
| Four themes | popup.html:20-25 |

What a generic blocker has that this lacks: no schedules, no allow-list or per-site time budgets, no password or lock mode, no Pomodoro timer, no per-site visit counts.

Compared with the other two focus tools (permissions read from their manifests):
- `lovespark-focus` uses the same four permissions as this one (storage, alarms, declarativeNetRequest, notifications). It does the same DNR redirect blocking plus a Pomodoro timer. The blocking engine is a duplicate of `background.js:134-223` here.
- `lovespark-doomscroll` is a content-script scroll limiter (storage only, content scripts on x.com and similar) and does not overlap on mechanism.

Recommendation:
- Merge the **blocking engine** (DNR rules, rule-ID allocator, alias table, domain validation) into one shared module used by Focus Blossom and lovespark-focus, so that P1-3 and P1-4 are fixed once.
- Fold Focus Blossom's garden, streaks and decay into the Pomodoro/blocker extension as an optional "reward" layer (completed focus sessions also grow the garden). Two separate site blockers confuse users and split 9-user audiences.
- Keep Focus Blossom's friction (once P1-1 is fixed) as the unblock policy for the merged tool.
- Leave doomscroll separate unless the owner wants one "focus" product. It needs a content script and different permissions.

## Top 3 upgrades

1. **Make friction real and fix the blocking engine** (P1-1, P1-2, P1-3, P1-4). Move the unblock policy into the service worker, switch to `requestDomains`, validate domains and import data in one place, and serialize storage writes (P2-1). This fixes the product's core promise and the only way to brick a browser.
2. **Shrink the permission and exposure surface** (P1-5, P1-6, P1-11). Trim WAR to blocked.html and its dependencies with `use_dynamic_url`, move to optional per-domain host permissions, and delete the duplicated popup tokens and unused lib files so the popup and the shipped zip match. Add a store-zip smoke test.
3. **Cut idle cost and fix the docs** (P1-7, P1-8, P1-10, P2-5, P2-6). Cache cloud stamps, cap animation, drop the 5-minute and hourly alarms for lazy growth plus one daily alarm, fix the mascot race, and correct the five listing/privacy statements and the 53 English-only locale folders before the next CWS submission.
