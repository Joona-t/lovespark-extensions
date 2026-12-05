# Audit: privacy/porn-blocker-rewire-brain (store: "Porn Blocker Rewire Brain", 23 users)

Summary
1. The privacy policy and the manifest data-collection statement say no pages visited are recorded and no user data is stored, but the code stores blocked-page URLs, bypass reasons the user typed, reported sites, a daily journal and the user's "why"; any website can also detect the extension (web-accessible resources on `<all_urls>` plus `data-rb-*` attributes on `<html>`).
2. Every page load is hidden (`visibility:hidden`) until the service worker answers, and every page with an image of 100 px or more loads a 5.5 MB TensorFlow.js classifier into the page's main thread; when classification fails (cross-origin images, strict-CSP sites) the image is blurred permanently, which the project's own post-mortem calls the dominant case.
3. Core promises do not hold in code: DNR redirects never reach the block counter or streak, the bypass button cannot bypass, "report a site" reports to nobody, journaling's "+15 XP" is never granted, and the Reddit rules block `r/assholedesign`, `r/analog` and similar by prefix.

## Facts

| Item | Value |
|---|---|
| Version | `manifest.json:4` `"version": "2.4.7"`; PRIVACY.md says "Applies to version: 2.4.5" |
| Folder size | 8,212,132 bytes in 8.3 MB (`du`): `lib/nsfwjs/nsfwjs.min.js` 2,732,768; model weights `group1-shard1of1` 2,619,461; `model.json` 128,945; fonts 1,344 KB (53 woff2); `cws-shots` 788 KB; `audits/` 108 KB (11 files); no `.zipignore` and no `.gitignore` rule for them, so a zip made from the folder ships the audit notes and store shots |
| Permissions | `storage`, `declarativeNetRequest`, `declarativeNetRequestWithHostAccess`, `tabs`, `alarms`, `notifications` (`manifest.json:6-13`); `host_permissions: <all_urls>` (`:14-16`) |
| Content scripts | 3 entries on `<all_urls>`, `all_frames: false` (`manifest.json:20-52`): `content.js` (document_start), `image-blur.js` (document_idle), `image-blur-main.js` (document_idle, MAIN world) |
| Bytes injected per page | 12,839 JS (content.js 2,831 + image-blur.js 2,989 + image-blur-main.js 7,019) + 2,125 CSS (`image-blur.css`, linked by `image-blur.js:47-50`) = 14,964 on every top-frame page; plus a 5,481,174-byte classifier (nsfwjs 2,732,768 + weights 2,619,461 + model.json 128,945) fetched into any page with an image >= 100 px unless the page's CSP blocks it |
| DNR | 1 static ruleset `rules.json`: 156 redirect rules (125 domains + 31 `||reddit.com/r/<sub>`), all `main_frame`, priority 1, none with `^`; dynamic rules for user entries (ids from 10000, `background.js:48-49`, `:482-505`); disabled state = one priority-100 allow rule (`:461-468`). Limits: 156 of 30,000 static |
| web_accessible_resources | 13 files incl. `blocked.html`, `dashboard.html`, `onboarding.html`, the scripts they use, `image-blur.css`, nsfwjs bundle and model, `matches: ["<all_urls>"]` (`manifest.json:79-100`); no `use_dynamic_url` |
| Hosts contacted | None by code (no `fetch`/`XMLHttpRequest`/`WebSocket`/`sendBeacon`; `grep` over non-vendor JS). Links opened on click: `joona-t.github.io`, `lovespark.love`, `ko-fi.com/joona_t` (lib footer uses `ko-fi.com/joonat`), and 10 hosts in `resources.js` (hubermanlab.com, pmc.ncbi.nlm.nih.gov, yourbrainonporn.com, themoleculeofmore.com, smartrecovery.org, reddit.com, joinfortify.com, frontiersin.org, annalembke.com, fightthenewdrug.org) |
| API style | `chrome.*` only; no polyfill in this extension (`lib/` has no `browser-polyfill*`) |
| Storage | `storage.local`: arrays `blockLog` (100), `bypassLog` (200), `reportedSites` (500), `journalEntries` (365), plus `userReason`, `userGoal` (`background.js:14-39`); no sync quota issue; `GET_SETTINGS` returns all of it (`:139-142`) |
| Shared-lib shasum (first 12 hex) | `lovespark-base.css` 3c756e4fc8ad; `lovespark-theme.js` a139cc974294; `lovespark-tokens.css` a5246e1b5024 (identical across all five); popup loads only `lib/lovespark-theme.js`, `lib/lovespark-footer.js`, base and footer CSS (`popup.html:8-9,667,799-800`); no other page uses the shared lib |
| Name (en) | "Porn Blocker Rewire Brain 🧠", 27 chars (store name has no emoji) |
| Description (en) | "Rewire your brain with LoveSpark's mindful content blocker. Block sites, build streaks, redirect your energy toward what matters.", 129 chars (limit 132) |
| Block-list dates | `rules.json` last commit 2026-03-04; `background.js`/`content.js`/`image-blur*.js` 2026-05-27; `lib/nsfwjs` 2026-05-27; `manifest.json` and `blocked.js` 2026-10-23 |
| Theme selector | Dropdown with "Change Theme" header in the popup only (`popup.html:672-680`, `aria-haspopup`, `aria-expanded`, `aria-label`); blocked, dashboard, options and onboarding pages have none |
| Mascot | Alt text on all five pages: `popup.html:686` (`Sparky — LoveSpark mascot`), `options.html:101`, `blocked.html:610`; `dashboard.html:495` and `onboarding.html:142` use `alt="Sparky mascot"` |
| Locales | 55 locale files, all identical to English |

## P0 (broken or policy risk)

### P0-1 Privacy policy and manifest statement contradict what is stored
`manifest.json:107-110`
```
"data_collection_permissions": { "is_exempt": true, "justification": "This extension does not collect, transmit, or store any user data." }
```
`PRIVACY.md` ("What we store") lists only blocklist, settings, streaks and counters and says "no record of the specific pages you visit". The code stores, locally:
- `background.js:152` `log.push({ url: message.url || 'unknown', timestamp: Date.now() });` (up to 100 blocked page URLs, i.e. adult-site URLs, in `blockLog`)
- `background.js:188-192` `bypassLog` entries `{ url, timestamp, reason }` where `reason` is free text typed by the user
- `background.js:201` `reports.push({ url: message.url, timestamp: Date.now() });` (up to 500)
- `background.js:322` journal text, and `COMPLETE_ONBOARDING` stores `userReason`/`userGoal` (`:349-355`)
This is health-related, highly personal data. Nothing leaves the device, but the policy and the store privacy form must describe it, and users need a way to delete it: `RESET_STATS` (`:294-312`) clears `bypassLog` and `blockLog` but not `journalEntries`, `reportedSites`, `userReason`, `userGoal`, and no screen exports or deletes the journal.
Fix: rewrite PRIVACY.md and the gecko justification to list every stored field; add "Delete all my data" and export in options; stop storing full blocked URLs (store only the host, or only a count); do not log typed bypass reasons beyond a short retention.

### P0-2 Any website can detect that the user has this extension
Two independent channels:
1. `manifest.json:79-100` exposes `blocked.html`, `dashboard.html`, `onboarding.html`, scripts and the model files to `<all_urls>`. A page can `fetch('chrome-extension://<id>/blocked.html')` (the id is fixed for a store item) and learn the answer from success or failure.
2. `image-blur.js:35-44` writes to the page's own `<html>` element, readable by every page script:
```
html.dataset.rbBlur = 'enabled';
html.dataset.rbBlurNsfwjsUrl = chrome.runtime.getURL('lib/nsfwjs/nsfwjs.min.js');
```
(which also gives the extension id), and blurred images get `rb-blur` classes and an "🌸 Rewire Brain" badge (`image-blur.css:34-35`) in the page DOM.
For a tool people use for recovery from compulsive porn use, advertising its presence to every visited site is a privacy harm (ad networks, employers on managed browsers that inject scripts, or the sites themselves).
Fix: run classification outside the page (offscreen document or service worker with `createImageBitmap`, as the repo's own `audits/04-fix-progress-20260509.md` proposes for v2.5.0), remove the WAR for the model and `image-blur.css`, add `"use_dynamic_url": true` to what must stay exposed, drop `data-rb-*` page attributes and wrapper elements, and keep a single non-identifying CSS file injected through `content_scripts.css`.
NEEDS-RUN: on any web page run `document.documentElement.dataset` and `fetch('chrome-extension://<id>/blocked.html').then(r => r.ok)` from the console.

## P1 (user-visible or performance)

### P1-1 Every page is hidden until the service worker answers (up to 1.5 s)
`content.js:14-16`
```
style.textContent = 'html{visibility:hidden!important;background:#fff0f5!important;}';
(document.head || document.documentElement).appendChild(style);
```
then `CHECK_BLOCKED` is sent to the worker (`:24-26`), and the page is released only on the reply or after the 1,500 ms timer (`:66-68`). Every top-frame navigation on every site pays a worker round trip (plus cold-start when the worker slept) before first paint. The check duplicates `rules.json`, which already redirects blocked domains at the network layer.
Fix: bundle a hostname Set (or call nothing) in the content script for the Reddit/user-list fallback and decide synchronously; only hide when the host is in the set; drop the global hide.
NEEDS-RUN: Performance panel, load `https://example.com` with the worker stopped (chrome://serviceworker-internals) and measure time-to-first-paint with and without the extension.

### P1-2 A 5.5 MB TensorFlow.js model loads into the page and runs on the page's main thread
`image-blur-main.js:36-44` appends `<script src="chrome-extension://.../nsfwjs.min.js">` to the page; `getModel` (`:46-63`) then `nsfwjs.load(modelUrl)` fetches the 2.6 MB weights; `model.classify(img)` (`:94`) runs on the page thread with TF.js (WebGL/CPU). It starts for any page with a qualifying image (`:133` `naturalWidth < 100` skip), with 2 concurrent classifications (`:71`), on both content and ad images. On a slow PC this is the heaviest thing any LoveSpark extension does.
Fix: classify in an offscreen document once, share one model across tabs, down-scale to 224x224 with `createImageBitmap` before inference, skip images smaller than 150 px area-wise and known same-origin UI sprites; load lazily after the first image is within 1 viewport.
NEEDS-RUN: Performance and Memory panels on a news homepage with 40 images; compare with the extension disabled; record heap and long tasks.

### P1-3 Failed classification blurs the image forever; this is common by the project's own account
`image-blur-main.js:148-157`
```
} catch (err) {
  // FAIL-CLOSED ... Keep the blur on.
  img.classList.remove('rb-blur-pending');
  img.classList.add('rb-blur');
  wrapImage(img);
```
and `image-blur.css:16-23` sets `pointer-events: none ... cursor: not-allowed` with no reveal. `POSTMORTEM-v2.4.2.md:24` says the tainted-canvas error occurs "when `<img>` was loaded without `crossOrigin="anonymous"` (the default for page-rendered images)", and `audits/01-silent-failures-20260509.md:51` calls it "the dominant case". So every cross-origin image without CORS, and every image on a strict-CSP site that blocks the injected `<script>` (`audits/01-consolidated-findings.md`: F-10), ends up blurred, including ordinary news photos, product images and avatars at 100 px or more. Users can only turn the whole feature off, and the failure is a counted "blurred" image in the stats (`:156`).
Fix: fetch the image bytes from the worker (host permission is already `<all_urls>`), decode with `createImageBitmap`, classify without tainting; keep fail-closed only for images with high prior risk (inside adult domains), otherwise fail-open with a visible "could not check" state.
NEEDS-RUN: open https://en.wikipedia.org/wiki/Cat and a strict-CSP site (for example github.com); count `img.rb-blur` after 10 s with the toggle on.

### P1-4 Image protection covers only `<img>` elements in the top frame, once
- `manifest.json:29,39,49` `"all_frames": false` for all three content scripts: images inside iframes (embedded players, galleries, image-search result frames) are never touched.
- `image-blur-main.js:114-115` `if (img.dataset.rbProcessed) return; img.dataset.rbProcessed = '1';` and the observer only handles added nodes (`:181-194`, no attribute observation), so an `<img>` whose `src` changes after first pass (carousels, Twitter/X and Reddit recycling DOM) is never re-classified. `POSTMORTEM-v2.4.2.md:25` lists "DOM observation too narrow ... `srcset`, `style.background-image`, iframes" as deferred to v2.5.0.
- Pre-blur is applied only after the image has loaded and entered the viewport via `IntersectionObserver` (`:117-137`, `:161-168`), so an image already visible at first paint can show for at least one frame before `rb-blur-pending` is added; `<video>` posters, CSS backgrounds and `<canvas>` are not handled.
Fix: CSS at `document_start` that blurs `img` until a `data-rb-ok` attribute is set, `all_frames: true`, an attribute observer for `src`/`srcset`, and `video[poster]` and background-image handling.
NEEDS-RUN: page with an iframe containing a large image; page where script changes `img.src` after load.

### P1-5 Network redirects never reach the block counter, streak or XP
`background.js:144` `case 'SITE_BLOCKED'` (the only place `blockedCount`, `blockLog` and per-block XP change) is called from exactly one sender: `content.js:38-41`. Pages blocked by `rules.json` are redirected to `/blocked.html` by the browser before any content script runs (`rules.json:2` `"redirect":{"extensionPath":"/blocked.html"}`, no query string), and `blocked.js` never sends `SITE_BLOCKED` (`grep -n SITE_BLOCKED *.js` finds only `content.js` and `background.js`). The content-script path only fires for URLs the DNR rules missed. `onRuleMatchedDebug` is dev-only (`background.js:631-633`). Result: the popup and dashboard "blocked" numbers and block-XP are mostly stuck.
Fix: have `blocked.js` send `SITE_BLOCKED` on load (the referring URL is not available; use `document.referrer` only for the host, or count without URL), or use `webNavigation.onCommitted` for the extension URL.
NEEDS-RUN: open `https://pornhub.com`, then the popup; check the "blocked" count and `streakDays`/`xp` in `chrome.storage.local`.

### P1-6 The "bypass" button cannot bypass, and "Report a site" reports to nobody
`blocked.js:297-306`
```
safeSend({ type: 'LOG_BYPASS', url: blockedUrl, reason: reason });
if (blockedUrl && isValidUrl(blockedUrl)) { window.location.href = blockedUrl; } else { window.history.back(); }
```
For DNR redirects `blockedUrl` is empty (no `?url=`), so the user is sent back; for content-script blocks, navigating to the URL runs `CHECK_BLOCKED` again and the DNR rule still matches, so the block repeats; no handler adds an allow rule (`LOG_BYPASS`, `background.js:185-196`, only appends to a log). The button reads "I've reflected, proceed" (`blocked.html:664`). Similarly `blocked.html:639` says "Thanks! We've logged this for review." while `REPORT_SITE` (`background.js:198-205`) stores the URL in local storage and nothing ever reads or sends it except the options table.
Fix: either implement a timed allow (a dynamic `allow` rule with an expiry alarm) or remove the bypass flow and text; replace "Report" with "Add to my blocklist" (the options page already offers that, `options.js:290-297`).
NEEDS-RUN: open a blocked domain, wait the cooldown, click proceed; observe where the tab ends up.

### P1-7 Reddit and user-domain rules match by prefix (no `^`), blocking unrelated pages
`rules.json:145` `"urlFilter":"||reddit.com/r/ass"`, `:150` `"||reddit.com/r/anal"`, `:152` `"||reddit.com/r/amateur"`. Without a separator, these also match `r/assholedesign`, `r/assassinscreed`, `r/analog`, `r/analytics`, `r/amateurradio`, and any sub that starts with a listed name (31 subs, none ending in `^` or `/`). The JS fallback compares whole names (`background.js:570-575`), so the two layers disagree. User-added domains use the same pattern: `background.js:488` `urlFilter: \`||${domain}\`` matches `example.com.au` or `example.community` for `example.com`.
Fix: end every rule with `^` (or `/`) and add `requestDomains` for host-only entries.
NEEDS-RUN: open `https://www.reddit.com/r/assholedesign` with the extension on.

### P1-8 Pause can last until the user notices: no restart recovery
`PAUSE_SHIELD` sets `enabled:false` and `pauseUntil` and creates a one-shot alarm (`background.js:259-270`). The alarm handler is the only place that re-enables (`:90-93`); there is no `onStartup` listener and no check of `pauseUntil` on worker start (`grep -n "onStartup\|pauseUntil" background.js` shows no startup use). Chrome documents that alarms may be cleared when the browser restarts; if so a paused shield stays off indefinitely, and the `journalReminder` one-shot alarm (`:116-125`) also stops after a restart. The popup compensates only when opened (`popup.js:102-107`).
Fix: on every worker start (top-level and `onStartup`), compare `pauseUntil` with `Date.now()` and re-enable; recreate the journal alarm from storage.
NEEDS-RUN: pause for 5 minutes, quit and relaunch Chrome after 6 minutes, inspect `chrome.storage.local.get('enabled')`.

### P1-9 Block list is tiny, static and main-frame only
`rules.json`: 125 domains + 31 subreddits, redirect on `main_frame` only, last commit 2026-03-04 (276 days before this audit). No sub-frame/embed coverage, no mirrors, no safe-search enforcement, no refresh path. The same list is duplicated by hand in `background.js:515-554` (`BUILTIN_DOMAINS`, `BUILTIN_REDDIT_SUBS`), so the two copies can drift. Open lists such as the StevenBlack porn extension or the UT1 adult category are orders of magnitude larger [unverified sizes]; Chrome's static limit is 30,000 guaranteed rules.
Fix: generate `rules.json` and the JS set from one source file at build time; ingest a maintained adult-domain list in CI (same pattern as `lovespark-adblock/scripts/build-rules.mjs`); add `sub_frame`; record the list date.

### P1-10 Journal date is UTC in the dashboard and local in the worker; "+15 XP" is never granted
`dashboard.js:114` and `:160` use `new Date().toISOString().split('T')[0]` and send it as `date` (`:162-163`), overriding the worker's local-date default (`background.js:321`, whose comment at `:585-588` explains why local dates are required). Near midnight the entry is saved under tomorrow's or yesterday's date and "today's entry" is not found on reload. `dashboard.js:171` tells the user `'Saved! +15 XP for journaling'` but `SAVE_JOURNAL_ENTRY` (`background.js:315-332`) changes no `xp`.
Fix: compute the local date string once in a shared helper; either award the XP in the handler or remove the claim.

## P2 (cleanup)

- `tabs` is unused for its purpose: only `chrome.tabs.create` is called (`background.js:72,111`, `popup.js:43,53`), which needs no permission; remove `tabs`. `declarativeNetRequestWithHostAccess` duplicates `declarativeNetRequest` + `host_permissions` for redirect rules; PRIVACY.md justifications for both are generic. Two fewer warnings help store review.
- `manifest.json:79-100` WAR includes `quotes.js`, `resources.js`, `xp.js`, `dashboard.js` that extension pages load directly; they need no exposure.
- `image-blur-main.js:102-110` `wrapImage` moves page `<img>` nodes into a new `<span>`, which can break React/Vue/Lit-owned DOM and layouts using percentage widths [NEEDS-RUN on x.com and reddit.com feeds].
- `image-blur.js:53` `document.addEventListener('rb-image-blurred', ...)` trusts any page-dispatched event, so a page can inflate `imagesBlurredCount`; harmless but also lets a page set `data-rb-blur="disabled"`.
- Instant off-switches next to a friction design: shield off needs a timed pause (`popup.js:131-144`), but `imageBlurEnabled` toggles instantly in the popup (`:122-128`) and options (`options.js:50-60`), and `SET_ENABLED` accepts `false` without a cooldown (`background.js:249-257`).
- `popup.js:52-56` opens a new onboarding tab on every popup open until onboarding completes.
- Dead or duplicate files: `popup.css` (902 bytes) is linked by nothing; `icons/icon-16/48/128.png` duplicate `icons/icon16/48/128.png` (different hashes; manifest uses the latter); `lib/lovespark-badge.js`, `-stats.js`, `-lifecycle.js`, `-popup.js`, `-tokens.css` unused by any HTML; `popup.js:295-321` re-implements `lovespark-theme.js` (loaded at `popup.html:799` but never initialised). `userGoal` is stored (`background.js:353`) but onboarding always sends `goal: ''` (`onboarding.js:15`).
- Four large pages carry hundreds of lines of inline CSS (`popup.html` 30,971 bytes, `blocked.html` 20,199, `dashboard.html` 19,413, `options.html` 16,207) instead of the shared base/tokens CSS, with hard-coded hex colours (for example `popup.js:187` `#e91e8c`), so theme tokens do not apply outside the popup.
- Ko-fi URL differs: `popup.html:789` `ko-fi.com/joona_t` vs `lib/lovespark-footer.js:13` `ko-fi.com/joonat` [unverified which is correct].
- Folder ships `audits/` (11 files, includes drafts) and `cws-shots` (788 KB) unless the packaging script excludes them; there is no `.zipignore` here (the adblock one lists its dev files).
- Emoji in the manifest name (`messages.json` extName) differs from the store name; some stores truncate or reject emoji [unverified].
- Version labels: PRIVACY.md 2.4.5, CHANGELOG top 2.4.7; `README`/`ROADMAP` not cross-checked.
- 55 locale files identical to English; `mascot.png` 149,896 bytes shown at 32-56 px.

## Security and privacy review
- `innerHTML`: `options.js:315` `escHtml` uses `div.innerHTML` only to read back escaped text; no assignment with page data anywhere (all other rendering uses `textContent`/`createElement`). `blocked.js:24-27` validates `http(s)` before navigating to the `?url=` parameter. No `eval`/`new Function`. No network requests, no remote code or lists.
- The message handler does not check `sender` (`background.js:128-134`); `GET_SETTINGS` returns every stored key including the journal to any extension context, and content scripts are the only unprivileged senders (page code cannot send extension messages), so the exposure is limited to a compromised content script.
- The classifier script is injected into the page (MAIN world) from a web-accessible URL (`image-blur-main.js:36-44`); the site's CSP can block it (P1-3), and the page can read and tamper with `data-rb-*` inputs (P0-2).

Note: the repo already holds a researched v2.5.0 plan for the classifier rewrite (`audits/04-fix-progress-20260509.md:72-80`, `audits/01-consolidated-findings.md`); P0-2, P1-2, P1-3 and P1-4 are the same items, still open in 2.4.7.

## Top 3 upgrades
1. Fix trust first: align PRIVACY.md and the manifest statement with real storage, add export/delete, and move classification off the page so nothing about the extension is visible to websites (drop the WAR/`data-rb-*` channel).
2. Make blocking measurable and correct: one generated source for both rule sets with `^` terminators, `blocked.js` reporting the block, restart-safe pause, and an honest bypass (timed allow rule) or none.
3. Cut cost and failure modes of the image blur: local-hostname decision without hiding every page, offscreen classifier with `createImageBitmap`, `all_frames`, `src` re-checks, and fail-open-with-notice instead of permanent blur on errors.
