# Store fleet audit, December 2026: research

What is on the Chrome Web Store under the LoveSpark publisher, what state each item is in, what was measured, and what the official docs and the literature say about the open questions (natural reading voices, store automation, store search). The plan built on this is in `plan.md`. Per-extension findings are in `findings/`, research notes with quotations in `research/`, measurements in `evidence/`, and the test harness in `tools/fleet-test/`.

How to weigh each claim:

- **Measured** means a run in headless Chromium 149 (Playwright's bundled build, no window on screen) on an M1 Pro MacBook, with a script in `tools/fleet-test/`. The MacBook was busy with other jobs (load average 6 to 25), so timings carry noise; every timing gives its run count and range.
- **Read in source** means the line is quoted from this repo at `98e40aa` (main, 2026-12-05).
- **Static, needs a run** means an audit agent read the code and inferred behaviour. It is not confirmed until a browser run shows it. Two such claims were wrong in this audit (section 9), which is why they are kept apart.
- Code audits and web research were done by seven Sonnet agents. What Claude (Fable) re-checked itself is marked **re-checked**. The agents' quotations from web pages were *not* verified against source text by a script, and most pages reached them through a fetch tool that condenses the page, so the web research counts as "read by agents", not as a verified full read (section 10).

## 1. What is on the store, and where its source is

All store extensions but one live in the public repo `Joona-t/lovespark-extensions` (116 extension folders; the older one-repo-per-extension repos are archived). Read from the developer dashboard on 2026-12-05 (two screenshots, 23 rows; the dashboard may hold more below the last visible row).

| Store name | Weekly users | Folder | Store version | Main version | October zip | Status |
|---|---:|---|---|---|---|---|
| Aesthetic Pink Retro Cursor Pack by LoveSpark | 1,906 | `themes/lovespark-retro-cursor` | 1.1.41 | 1.1.44 | none | public |
| Pink Ad Blocker — Block Ads & Trackers | 312 | `privacy/lovespark-adblock` | 1.1.2 | 1.1.2 | 1.1.1 (older than live) | public, 3 stars |
| Anti Brainrot for YouTube — Block Shorts & Feed | 173 | `neurodivergent/anti-brainrot` | 1.0.43 | 1.0.43 | none | public |
| LoveSpark Retro Pink (browser theme) | 86 | not in this repo | 1.0.0 | n/a | none | public |
| Cookie Banner Blocker - LoveSpark | 58 | `privacy/i-dont-want-cookies` | 1.0.39 | 1.0.38 | **1.0.39 (live)** | public |
| Pomodoro Timer & Site Blocker - LoveSpark | 36 | `neurodivergent/lovespark-focus` | 1.1.46 | 1.1.45 | **1.1.46 (live)** | public |
| Cozy - Dyslexia Reader & Accessibility Tools | 29 | `Accessibility/cozy-toolkit` | 1.1.5 as read from the screenshot `[unverified: possibly a misread of 1.1.38]` | 1.1.37 | **1.1.38 (live name)** | public |
| Porn Blocker Rewire Brain | 23 | `privacy/porn-blocker-rewire-brain` | 2.4.5 | 2.4.7 | none | public |
| LoveSpark Reddit Ad Blocker | 22 | `privacy/lovespark-reddit-promoted-block` | 1.0.6 | 1.0.30 | 1.0.30, not uploaded | public |
| Flappy Waifu | 20 | `Games/lovespark-flappy-waifu` | 1.0.39 | 1.0.41 | none | public |
| LoveSpark Notes | 17 | `productivity/lovespark-notes` | 1.0.42 | 1.0.42 | 1.0.43, not uploaded | public |
| Dreamy Garden | 17 | `Games/dreamy-garden` | 1.0.0 | 1.0.31 | none | public |
| Neurodivergent Reader by LoveSpark | 14 | `neurodivergent/neurodivergent-reader` | 1.0.8 | 1.0.34 | 1.0.35, not uploaded | public |
| Aaron — Public Knowledge Unblocker | 10 | `reading/public-knowledge-unblocker` | 1.0.0 | 1.0.26 | 1.0.27, not uploaded | public |
| Focus Blossom: Site Blocker & Digital Detox | 9 | `neurodivergent/focus-blossom` | 1.0.43 | 1.0.48 | 1.0.49, not uploaded | public |
| LoveSpark Link Cleaner | 9 | archived repo `Joona-t/lovespark-link-cleaner` only (1.0.5) | 1.0.0 | n/a | 1.0.6, not uploaded | public |
| YouTube Sponsor Skip | 5 | `productivity/lovespark-sponsor-skip` | 2.0.36 | 2.0.36 | 2.0.37, not uploaded | **rejected** |
| LoveSpark Popup Blocker | 3 | `privacy/lovespark-popup-blocker` | 1.0.3 | 1.0.38 | none | public |
| LoveSpark Read Aloud | n/a | `neurodivergent/lovespark-read-aloud` | 1.0.30 | 1.0.33 | none | draft |
| Are You Cooked? (two items) | n/a | `productivity/are-you-cooked` | 2.1.5 | 2.1.36 | none | draft |
| Pink Anti-Doomscroll | n/a | `neurodivergent/lovespark-doomscroll` | 0.1.0 | 0.1.39 | none | draft |

Facts that shape the plan:

1. **There are three versions of the truth: the store, main, and a folder of zips.** A clean-up session on 2026-10-02 produced eleven renamed, bug-fixed Chrome packages with a listing table (old name, new name, store id, checksum) and left them outside the repo. Three were uploaded afterwards and are what is live today (Cookie Banner Blocker 1.0.39, Pomodoro 1.1.46, Cozy under its new name). The other eight were never uploaded. **None of the eleven is in git**: each zip differs from main in 3 to 15 code files, and no branch carries the new names. Uploading main today would put the old names back on three live listings and undo their fixes.
2. **Fixes that already exist are not live.** The probes in section 4 fail on main for the cookie blocker and the link cleaner and pass on the October zips. The cursor pack's CPU fix has been on main since November and is not on the store (section 3).
3. **One store extension is not in the repo at all** (Link Cleaner, which Joona uses), and the Retro Pink theme's source was not found in the repo either.
4. **No release is tagged and store ids were recorded nowhere in the repo.** Twelve of the 21 ids are now in `tools/fleet-test/store-items.json` (eleven from the October table, unconfirmed against the dashboard; the cursor pack's from the public store page). Nine are still missing.
5. **The shared library has not drifted.** `lib/lovespark-base.css`, `lovespark-theme.js` and `lovespark-tokens.css` have the same hash in all 19 store folders and match `infrastructure/lovespark-shared-lib`. A shared-lib fix reaches every extension with one sync.
6. **Every folder carries the same fixed weight**: about 1,013 KB of fonts and 55 locale folders holding identical English text, whatever the extension does. For most items that is the larger part of the package (the Reddit blocker is 1,277 KB in all, of which 209 lines are its own JavaScript).

## 2. The upload tooling that already exists

Written in May and June 2026, in the LoveSpark tools folder (not a git repo): `scripts/cws-upload.py` (Chrome Web Store API v2 calls), `scripts/ls-shipd/` (a ship daemon for Chrome, Firefox and Edge with 88 tests and a dry-run mode), `scripts/cws-autofill.py` (fills the dashboard form) and two research files. **None of it has ever uploaded anything**: no service-account key, no refresh token and no Keychain entry exist on this machine, the registry holds zero store ids, and the one run folder dates from 2026-06-20. The pipeline was built up to the point that needed about fifteen minutes of account setup and stopped there.

Checked against Google's reference on 2026-12-05 (quotations in `research/store-api-notes.md`; lines marked re-checked were fetched a second time independently):

| Claim | Evidence |
|---|---|
| `publish` takes `publishType` of `DEFAULT_PUBLISH` or `STAGED_PUBLISH`, plus `deployInfos[]`, `skipReview`, `blockOnWarnings` | re-checked: reference page for `publishers.items/publish` |
| `scripts/cws-upload.py:71` allows `PUBLIC` and `TRUSTED_TESTERS`, and `:191` sends `PUBLIC` by default, which is not in that list | re-checked: read in source. Expected to be refused by the API; not called, so unconfirmed |
| A `rollback` method exists (`targetCrxVersion`, `newVersion`, `rollbackReason`, `validateOnly`), no review needed | re-checked: reference page |
| A `queryMetrics` method exists: `installs`, `installs-7d`, `uninstalls`, `users`, `users-7d`, `impressions`, `page-views`, per item per day | re-checked: reference page. The May research did not know of it |
| Since 20 August 2026 a publisher has "a default of two extension slots"; published items stay, and the limit is at least the number already published | re-checked: Chrome blog, "Published: August 20, 2026" |
| Listing text, screenshots, category, the privacy form, visibility and creating items have no API method | agent notes; consistent with the method list |
| Percentage rollout needs more than 10,000 seven-day users | agent notes; so it is not available to any LoveSpark item |
| A new manifest `name` changes the public title on upload | not stated in the docs read; the October uploads did change three titles, which is evidence it does |

What the API cannot do decides the shape of the automation: **code updates can be fully automatic; listing text, screenshots and the privacy form cannot** (they need the dashboard, by hand or through the signed-in browser). The other mismatches in `cws-upload.py` (upload state never checked, no retry on 429 or 5xx, no check that the new version is higher than the live one, absolute paths in the script) are listed with line numbers in `research/store-api-notes.md`.

One-time setup, all on Joona's Google account: 2-Step Verification on, a Google Cloud project with the Chrome Web Store API enabled, one service account with a key (kept in the Keychain, never in a file in the repo), that account's address added on the dashboard's Account page, the publisher id. Whether Google Cloud charges anything for this API was not found in any page read `[unverified; expected free]`.

## 3. Cursor pack: is it lagging, how much memory, what can run it

Measured with `tools/fleet-test/cursor_perf.py`: 5 runs, cases interleaved inside each run, on two fixture pages (128 elements; 7,529 elements with 20 iframes), 8 s with the mouse still and 8 s with it moving at 60 moves a second, at normal speed and with the main thread throttled four times ("x4", standing in for a CPU about four times slower per core, a low-end or ten-year-old laptop `[approximation]`). Every run asserted on the page that the pack under test was the one applied. Raw runs: `evidence/cursor-perf-summary.txt`, `evidence/cursor-perf.json`.

Main-thread busy share, median of 5 runs (range):

| Build and pack | Page | Mouse still | Mouse moving | Still, x4 | Moving, x4 |
|---|---|---|---|---|---|
| No extension | heavy | 0.0% (0.0-0.0) | 4.1% (2.1-5.0) | 0.0% | 6.6% (2.5-7.6) |
| **Store 1.1.41, static default pack** (Retro Pink) | heavy | 0.0% (0.0-0.0) | 3.2% (2.5-4.1) | 0.0% | 6.0% (5.7-7.8) |
| **Store 1.1.41, animated pack** (Bubble Boba) | heavy | **29.7% (22.1-36.0)** | 28.9% (25.4-31.7) | **81.3% (73.8-95.7)** | 88.9% (69.7-98.4) |
| Store 1.1.41, animated pack | small | 5.7% (2.1-7.2) | 6.8% (3.7-9.0) | 6.8% (5.0-7.9) | 11.5% (10.1-15.6) |
| Main 1.1.44, default pack (Cyworld Dotti) | heavy | 0.0% (0.0-0.1) | 4.5% (3.9-6.0) | 0.0% (0.0-0.1) | 8.1% (6.1-12.5) |
| Main 1.1.44, 16-frame pack (Honey Bunny) | heavy | 0.0% (0.0-0.0) | 4.7% (3.1-5.6) | 0.0% (0.0-0.0) | 8.4% (6.6-8.7) |

**Is it lagging?** Verdict by case:

- **Store version with the default static pack: no measurable cost.** Still and moving are inside the no-extension range at both speeds.
- **Store version with any animated pack: yes, badly, and all the time.** The animated packs in 1.1.41 are SVG files animated by the browser. With the mouse *not moving* the page's main thread is 22 to 36% busy on an M1 Pro and 74 to 96% busy at a quarter of that speed, on a large page; across all browser processes that is about a third of a core (median 34.7%, against 2.1% with no extension). On a small page it is 2 to 8%. The cost grows with page size and never stops while a tab is visible, so on an old PC a large page (a feed, a long document, a web app) stutters and the fan runs. This matches "certain people have trouble running it on older specs". The limiter: the browser re-renders the animated SVG cursor continuously on the main thread (style time is zero; it is all inside the browser's own task time).
- **Main's 1.1.44 (PNG frames swapped by a timer only on the hovered element, stopped 400 ms after the last move): fixed.** Mouse still 0.0%. Moving is 0.4 to 1.5 points above no extension in the medians, inside the run-to-run range of no extension, so: **no measurable difference** from no extension. It does 53 style recalculations per 8 s while moving, as designed.

**How much memory?**

- JS heap in the page: +0.4 MB on a small page, +5.1 to 5.7 MB on the page with 20 iframes (about 0.25 MB per frame, in every build, because the script loads into every frame). This is the one cost left in 1.1.44.
- The extension's own process: about 97 to 116 MB resident while its service worker is awake (every extension that has one costs about this; Chrome puts it to sleep when idle).
- Whole browser: +100 to 250 MB resident against no extension in these runs (764 to 813 MB without). Resident-memory totals vary by tens of MB between runs; treat as rough.

**What PCs can run it?**

- Static packs, and every pack in 1.1.44: any PC that runs Chrome. The cost is below what can be measured here.
- Animated packs in the store's 1.1.41: fine on a fast CPU with small pages; a real load on CPUs a few times slower than an M1 Pro, on any large page. How many of the 1,906 users chose an animated pack is unknown (no telemetry, by design).

**Limits of this measurement.** Headless Chromium draws no cursor, so the operating system's cost of swapping cursor images is not included, and nothing here ran on Windows or on a real old PC. CPU throttling slows the main thread only. All-process CPU under throttling is not meaningful (about 80% for every case, including no extension) and is not used. The earlier measurement in the extension's own log (2026-11-01, Chrome for Testing, 3 runs: renderer 4,724 ms to 675 ms per 900 moves on 2,000 elements; mouse still for 15 s, 4.71 s to 0.22 s of renderer time) agrees in direction and size.

**The fix exists and is not shipped.** 1.1.43 and 1.1.44 landed on main in November; the store still serves 1.1.41 from 25 October. Shipping it is the single largest improvement available to the largest group of users, with one condition: 1.1.44 removed the old default pack (section 4.2), which must be restored or migrated first.

## 4. Headless test results

Harness: `tools/fleet-test/` (`sweep.py`, `probes.py`, `cursor_perf.py`, fixture pages generated by `make_fixtures.py`). Everything runs headless; nothing appears on screen.

### 4.1 Do they load

All 19 store folders load in Chromium 149 with **0 manifest errors, 0 install warnings and 0 runtime errors** reported by Chromium itself. Permission prompts a new user sees: 14 of 19 ask for access on all sites; `lovespark-adblock`, `cozy-toolkit`, `porn-blocker-rewire-brain`, `neurodivergent-reader` and `lovespark-read-aloud` also show "Read your browsing history" (from the `tabs` permission in four of them; the ad blocker has no `tabs`, so its warning comes from another permission, most likely `declarativeNetRequestFeedback` `[unverified]`).

### 4.2 Defect probes (each fails on the real defect, passes on the fix)

| Probe | main | October zip | Meaning |
|---|---|---|---|
| Popup blocker cannot be switched off by a web page | **DEFECT** | no zip | one `postMessage` from any page turns the blocker off (`__loveSparkEnabled` True to False) |
| Popup blocker leaves ordinary elements visible | **DEFECT** | no zip | its ad stylesheet hides elements whose class is `thread-container`, `read-container`, `head-wrapper` |
| Cursor pack keeps a stored "retro-pink" choice | **DEFECT** | no zip | v1.1.44 removed that pack; a stored `retro-pink` shows `cyworld-dotti-pointer`. `retro-pink` was the default up to 1.1.41, so most of the 1,906 users would get a different cursor on update, unannounced |
| Cookie blocker shows banners again when paused | **DEFECT** | OK | on main the hiding stylesheet is injected by the manifest regardless of the pause switch |
| Link cleaner keeps relative links in their folder | **DEFECT** (1.0.5) | OK (1.0.6) | `next.html` on `/blog/post.html` is rewritten to `/next.html`: the cleaner breaks relative links on any site that uses them with tracking parameters |
| Sponsor Skip scripts run on YouTube | OK | OK | the audit's "never loads" claim is **refuted** (section 9) |

Evidence: `evidence/probes-main.txt`, `evidence/probes-october.txt`.

### 4.3 Cost on ordinary pages

Fixture: a heavy page of 7,529 elements and 20 iframes; without any extension it loads in 134 to 162 ms of main-thread time, uses 9.4 MB of JS heap and sits at 0.1% main thread when idle. One run per extension, so differences under about 0.5 MB or 20 ms are not findings.

| Extension | Added JS heap | Added listeners | Idle main thread |
|---|---:|---:|---:|
| Cursor pack | +5.6 MB (about 0.25 MB per frame, 21 frames) | +21 | 0.17% |
| Cozy | +0.56 MB | +15 | under 0.2% |
| Cookie blocker | +0.40 MB | | under 0.2% |
| Porn blocker | +0.38 to 0.46 MB | | under 0.2% |
| Popup blocker | +0.31 MB | +8 | under 0.2% |
| Pomodoro | +0.21 MB | | under 0.2% |

**No store extension runs a polling timer on an idle page** (all at or under 0.17%). The costs the audits predicted are therefore per-event (per mutation, per page load), not constant, and need event-driven fixtures to measure; those are listed as static in section 5.

### 4.4 Pages and popups (58 page views, three widths)

Run on the unmodified code with the corrected visibility check (section 9, item 5). Full table: `evidence/sweep-summary.txt`. Counts are per extension, summed over its pages and widths.

| Finding | Where | Confirmed how |
|---|---|---|
| 164 console errors and 160 failed requests | Notes: its pages request Google Fonts, which its own CSP blocks | console text read |
| Controls overlapping | Porn Blocker only: footer links wrap onto each other at 375 px (dashboard, options) | looked at the screenshot |
| Page scrolls sideways at phone width | Pink Ad Blocker settings (378 px), Anti Brainrot settings (420), Porn Blocker options (410), Notes popup (380) | measured widths |
| Popup taller than the 520 px rule | Anti Brainrot 936 px, Doomscroll 877, Focus Blossom 816, Cozy 745, Pomodoro 698, Sponsor Skip 681, Reader 618, Flappy 617 | measured; Chrome caps a popup near 600 px, so these scroll |
| Touch targets under 32 px | Pomodoro 45, Notes 22, Sponsor Skip 22, Anti Brainrot 17, Reader 17, Cozy 12, Flappy 12; 3 to 6 in most others (mostly the shared footer links: 120x18, 147x24, 126x28 px) | measured boxes |
| Controls with no accessible name | Sponsor Skip 16 (category selects), Pomodoro 11 (number inputs), Notes 5, Reader 4, Focus Blossom 4, Porn Blocker 4, Cookie 2 | DOM read |
| No mascot on a page | Dreamy Garden (all 3 pages), Cookie settings, Pomodoro blocked page, Flappy game page | DOM read |
| Wrong-case file name | Are You Cooked: `mascot.png` referenced, `Mascot.png` on disk (2 pages) | static check; works on macOS, breaks on Linux and ChromeOS |
| Settings gear in the theme menu's row | Anti Brainrot, Cozy | looked at the screenshots |

Not findings: the first sweep's "overlaps" on the cursor pack and Sponsor Skip popups (closed-menu items, section 9); the Porn Blocker popup "could not be opened" (it redirects to onboarding and closes itself by design). The theme control is a menu button in every popup looked at; whether any of them cycles instead of opening a list was not tested by clicking.

## 5. Per-extension findings

Full detail with `file:line` in `findings/<folder>.md`. "Confirmed" = shown in a browser run here; "static" = read in code, needs a run before it is called broken.

| Extension | Worst findings | Status |
|---|---|---|
| Cursor pack | Fix for the CPU cost is on main, not on the store. Update silently changes most users' cursor. `html, body, body *` with `!important` and a script in every frame (0.25 MB each). No animation-off or reduced-motion setting. Listing says 21 packs, package has 14 | confirmed (first three); static (rest) |
| Pink Ad Blocker | Block lists are 86 days old with no refresh path. GPL-3.0 and CC BY-SA derived rules shipped inside an MIT package. Listing claims pop-up and cookie blocking the code does not do. YouTube layer hooks every `JSON.parse` and `Map.prototype.set` on the page. 18 MB folder | static; licence point read in source |
| Anti Brainrot | Does not cover `/shorts/<id>` pages. Runs on every `*.youtube.com` subdomain. Hiding the sidebar also hides live chat. Three overlapping 5 s autoplay polls. Popup is 936 px tall | static; selectors need a check on live YouTube |
| Cookie Banner Blocker | Pause cannot bring a banner back (fixed in the live October build). 53 KB injected per page. Observer runs 67 selector tests per added node, no debounce. No coverage for the largest consent dialogs | first confirmed; rest static |
| Pomodoro | Content script on every page while the listing says none. A `stateSave` alarm every 5 s. "Today" resets at UTC midnight. "Go Back" on the blocked page is dead (inline handler against CSP) (fixed in the October build per its notes) | static |
| Cozy | 15 scripts (69 KB) in every tab. 13 sliders and 5 selects without labels. Voice: first voice in the list, no language match (section 6) | static; voice path read in source |
| Porn Blocker | Privacy text says nothing is stored; URLs, bypass reasons and a journal are. Any site can detect the extension. Every page is hidden until the service worker answers (up to 1.5 s). A 5.5 MB model runs on the page's main thread. Footer links overlap at phone width | last confirmed; rest static |
| Reddit Ad Blocker | Store is 24 versions behind. 12 selector queries per DOM mutation. Selectors 229 days old, unverified against today's Reddit | static |
| Flappy Waifu | 2.7 MB music file decodes to about 43.5 MB in memory. Gold-medal challenge can never complete (`1 >= 'Gold'`). Physics tied to frame rate | static |
| Notes | 46 font requests to Google blocked by its own CSP on every page open (console errors; fonts fall back). Ships a placeholder OAuth client id. Popup is 380 px wide and scrolls sideways | first and third confirmed |
| Dreamy Garden | Store is 31 versions behind. Render loop never idles on the new-tab page. Replaces the new tab. No mascot | mascot confirmed; rest static |
| Neurodivergent Reader | Never applies on page load. Cozy does everything it does | static |
| Aaron | Looks up DOIs at OpenAlex automatically while the privacy text says it does not "transmit any personal data" (the lookup itself is disclosed further down) | read in source |
| Focus Blossom | Unblock "friction" is enforced in the page, not the service worker, so it can be skipped. Loose domain matching | static |
| Link Cleaner | Breaks relative links (fixed in the unshipped 1.0.6). Source not in the repo | confirmed |
| Sponsor Skip | Rejected; reason not known (the reviewer's notice is on the dashboard, unread in this audit). Sure point: privacy text against calls to `sponsor.ajay.app`. 16 unlabelled selects | privacy point read in source |
| Popup Blocker | Any page can turn it off. Hides ordinary page elements. Rules from 2026-02-20. Top frame only | first two confirmed |
| Read Aloud (draft) | Highlighter does nothing. Listing claims features that are absent | static |
| Are You Cooked (drafts) | `mascot.png` referenced, file is `Mascot.png`: broken image on case-sensitive systems (Linux, ChromeOS). No listing, privacy text or screenshots | first confirmed by the asset check |
| Anti-Doomscroll (draft) | Listeners not registered when it starts disabled; no listing or privacy files | static |

Across the fleet:

- **Listing and privacy text contradict the code** in at least seven items (ad blocker, Pomodoro, porn blocker, Sponsor Skip, Aaron, Read Aloud, cookie blocker). This is the likeliest cause of a rejection and the cheapest thing to fix.
- "Today" counters reset at UTC midnight (02:00 or 03:00 in Finland) in several items.
- The shared theme menu has no `aria-expanded` and no keyboard handling; the shared footer links are under the 32 px touch-target rule; a 150 KB mascot image is shown at 32 px.
- Unused files ship in every package: a polyfill stub, shared-lib scripts the extension never loads, about 1 MB of fonts, 54 duplicate locale folders.

## 6. Reading voices

Question: the Cozy reader's voice is robotic; is there an open-source or free way to get fluent voices that stays lightweight? Notes with quotations: `research/tts-notes.md`.

**Why it sounds robotic today (read in source).** `Accessibility/cozy-toolkit/content/agents/TTSAgent.js:196-219`: the default voice setting is empty, so the browser's first voice is used; no language is set; the whole text is one utterance. `neurodivergent/lovespark-read-aloud/content/speech.js` follows the same pattern. On most systems the first voice in the list is the oldest, most robotic one, even when better voices are installed.

**What the options are.**

| Option | Size | Text leaves the device | Licence | Verdict |
|---|---|---|---|---|
| Pick the best *installed* voice (rank local voices, match the page language, read sentence by sentence) | 0 | no | n/a | **do first**. Large gain on macOS and ChromeOS, which ship natural voices; little gain on stock Windows Chrome, whose natural voices are Edge-only and online |
| Chrome's "Google" voices, Edge "Online (Natural)" voices | 0 | **yes** | n/a | reject: page text is sent to Google or Microsoft |
| Any "free API" (edge-tts, Google Translate TTS, Hugging Face Inference, Puter.js, ResponsiveVoice, StreamElements) | 0 | **yes** | mostly unsanctioned, rate-limited or paid | reject: breaks the no-data rule, and several break the no-paid-API rule |
| Kokoro-82M, 8-bit ONNX, in the browser | 88 to 92 MB download | no | model and library Apache-2.0, **but** its phonemizer package embeds eSpeak-ng, GPL-3.0-or-later (re-checked: `phonemizer` 1.2.1 on npm, 1.3 MB bundle contains an eSpeak-ng worker) | candidate, blocked by licence and speed: about twice slower than real time on one M1 Max thread in WASM, so worse on an old PC |
| Pocket TTS (int8 ONNX) | about 125 MB | no | CC-BY-4.0, no phonemizer | candidate; no browser speed measurement found |
| Piper | 20 to 60 MB per voice | no | GPL engine, voices of mixed licences (many non-commercial) | hold |
| Supertonic | 263 to 398 MB | no | OpenRAIL-M (use restrictions) | hold |

**What the papers say** (abstracts and one full text read by the agent; full texts of most were paywalled): text-to-speech gives a modest comprehension benefit for readers with reading difficulties (a meta-analysis effect near 0.35). No study found shows that a *more natural* voice improves comprehension, and two comparisons of word highlighting found no difference. So a better voice is a comfort and fatigue improvement, which is a fine reason to do it, but the listing must not claim it improves comprehension.

**Store limits.** A package may be up to 2 GB; Chrome's policy forbids remotely hosted *code*, and says nothing explicit about downloading model *data* after install `[unverified: unanswered in the pages read]`. Running a model needs an offscreen document and `wasm-unsafe-eval` in the CSP.

**Conclusion.** There is no free API that fits LoveSpark's rules: every one of them uploads the text being read. The lightweight answer is in two tiers: (0) use the best voice already on the machine, properly, in one speech module shared by Cozy and Read Aloud; (1) an optional, on-device "natural voice" download, only after a model passes three gates: a licence compatible with MIT distribution, measured faster than real time on a low-end PC, and store policy confirmed.

## 7. Store names and search

Notes, 49 competitor query tables and sources: `research/seo-notes.md`.

- Google states the inputs (re-checked against the raw pages): "Search ranking and recommendations are ordered based on the item name, description relevancy, popularity, and user experience", "The number of ratings and the average rating are taken into account", and ranking uses "usage statistics, such as the number of downloads vs. uninstalls over time". So **the name matters, ratings matter, and uninstalls count against an item**: fixing the cursor pack's CPU cost and the ad blocker's 3-star rating is search work too.
- Limits: name at most 75 characters, short description at most 132. Guidance: a keyword at most about 5 times; no misleading or repeated metadata.
- The only quantitative evidence on renames is practitioner data (a rank-tracking vendor: of 381 extensions that changed title, 54% moved a keyword by 3 or more positions within 14 days, against 14% of 1,184 that did not). No peer-reviewed study of Chrome Web Store ranking was found. Nobody has measured the causal effect of a rename on installs with a control, so **our own before-and-after data is the best evidence available**, and `queryMetrics` now provides it.
- **The cursor pack's rename is consistent with all of this**: "Aesthetic Pink Retro Cursor Pack" puts three searched words in the name, and it is a decorative item where the aesthetic *is* the query. It is first for its phrases today; do not touch it.
- Three items were renamed on 2026-10-02 (Cookie, Pomodoro, Cozy). That is a second natural experiment: their installs before and after can be read from the API before any further rename.
- **Repetitive-content rule** (Google's spam policy): "you cannot submit multiple extensions that provide the same experience". The fleet has overlapping pairs: Cozy and Neurodivergent Reader; Pink Ad Blocker, Popup Blocker and Reddit blocker; Pomodoro and Focus Blossom; two Are You Cooked drafts; Link Cleaner and the unpublished UTM Stripper. Merging removes a policy risk and concentrates users and ratings on fewer items.
- Four items cannot win their head query on any name ("ad blocker", "popup blocker", "sponsor skip", "read aloud" are held by rivals with 300,000 to 65,000,000 users). Their only route is a niche phrase or a merge.
- The agent's proposed names are in `research/seo-notes.md` section (c); the plan reconciles them with the names the October batch already chose.
- A script that reads the public store search pages to track rank was written (`research/cws_rank_probe.py`, read-only, no sign-in). The developer agreement's clause 4.4.2 restricts accessing the store "by any means other than through the interface that is provided by Google", so it is not run on a schedule without Joona's decision; `queryMetrics` (installs, impressions, page views) is the sanctioned measure.

## 8. What limits a fully automatic loop

1. Listing text, screenshots and privacy answers have no API (section 2).
2. Each submission is reviewed by Google; a rejection needs a changed package, and repeated rejections put the account at risk. Widening permissions triggers a deeper review and disables the extension for existing users until they accept.
3. New items are limited ("two extension slots" by default since August 2026), so growth comes from improving and merging existing items, not from publishing the drafts as new ones `[unverified: whether existing drafts count as slots]`.
4. Staged rollout by percentage is not available under 10,000 users, so a bad update reaches everyone at once. The guard has to be before publishing (tests, probes, a low-user canary item first) and after (`rollback`, which needs no review).
5. The dashboard account's 2-Step Verification, the service account and anything involving a password stay with Joona.

## 9. Corrections to claims made during this audit

1. **Sponsor Skip "never runs" is refuted.** An audit agent reported that duplicate declarations stop the content script and service worker with a SyntaxError, from a Node `vm` reproduction. In Chromium, on a live YouTube watch page, the service worker starts and no declaration error is logged, on main 2.0.36 and on the October 2.0.37. The reproduction did not model how Chrome scopes content-script files. The rejection has another cause.
2. **Aaron's privacy text** was reported as saying it transmits nothing. It does disclose the OpenAlex lookup (PRIVACY.md line 15); only its opening sentence (line 7, no "personal data" transmitted) is too strong.
3. **"Uninstalls feed ranking"**: Claude's first re-check did not find the sentence and marked the agent's quote unconfirmed. That re-check read a different page. The raw text of `developer.chrome.com/docs/webstore/discovery` and `/best-listing` contains it. The agent was right.
4. **Cursor benchmark, first run**: a race in Claude's harness let the extension's install defaults overwrite the pack under test, so some "animated" runs measured the static default (idle all-process CPU 0.9%, 26.2%, 24.7% across three runs gave it away). The harness now waits for the default write and asserts the applied pack on the page; the numbers in section 3 are from the rerun.
5. **Layout sweep, first run**: the overlap check counted items of closed menus and collapsed sections (4 "overlaps" each on the cursor pack and Sponsor Skip popups were not visible). The check now ignores elements hidden by a transparent or clipping ancestor; one overlap it still reports (Porn Blocker footer at 375 px) was confirmed by eye.
6. **Anti Brainrot "English-only Shorts selectors"** is weaker than stated: "Shorts" is a brand word in most locales. It needs a check on live YouTube before it is treated as a defect.
7. **"No store id is recorded anywhere"** (an earlier draft of this file) was wrong: eleven ids sit in the October batch's listing table.

## 10. What was read, by whom

- **By Claude, in full**: cursor pack source on main and at the store commit (content script, frame table, background, manifest) and its `BUGS_AND_ITERATIONS.md`; `TTSAgent.js` and `speech.js` voice paths; `scripts/cws-upload.py` at the lines cited; the October batch's `READ_ME_FIRST.md`, `LISTING-UPDATES.csv` and the link-cleaner, cookie and sponsor-skip zips as loaded in the probes; Google's reference pages for `publish`, `rollback`, `queryMetrics`, the 20 August 2026 blog post, manifest `name` and `description` limits, and the raw text of `/discovery` and `/best-listing` for the ranking sentences.
- **By Claude, in part**: the 20 findings files (headings, top findings and upgrade lists, not every line); the three research notes (tables, recommendations, source lists); `phonemizer` 1.2.1 on npm (package metadata and a search of its bundle).
- **By agents** (Sonnet), not re-read by Claude: every extension's full source (20 audits), and the web sources listed at the end of `research/store-api-notes.md`, `research/tts-notes.md` and `research/seo-notes.md`, each split there into read in full, read in part and not read. Most web pages reached the agents through a condensing fetch tool, and their quotations were not script-checked against source text.
- **Not read by anyone**: full texts of the paywalled TTS papers (Giannouli and Banou 2020, Wood et al. 2018, Keelor et al. 2023, Grunér 2018); Firefox and Edge store API reference pages beyond extractions; the developer agreement beyond clauses 4.4, 4.8 and 7.2; the store's `fetchReviews` and rating methods; any Google Cloud pricing page for this API; the Retro Pink theme's source; user reviews of any item (the 3-star reviews of the ad blocker in particular).
- **Not measured**: anything on Windows, on a real low-end PC, or with a visible cursor (headless Chromium draws none); any TTS model's speed or memory; Firefox or Edge behaviour of any extension; per-event costs (mutations, YouTube navigation).
