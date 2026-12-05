# Store fleet plan, December 2026

For Joona to annotate. Evidence for every line is in `research.md` (section numbers in brackets). Nothing here has been built or uploaded yet: this pass produced the audit, the headless test harness and this plan only.

## The short version

1. **The biggest wins are already written and simply not live.** The cursor pack's CPU fix has sat on main since November. Eight bug-fixed packages from 2 October were never uploaded, and none of that October work is in git [1].
2. **Cursor pack:** the version on the store is fine with its default static pack and **heavy with any animated pack: 22 to 36% of the main thread with the mouse not even moving on a large page, 74 to 96% on a CPU four times slower**. Main's 1.1.44 measures the same as no extension (0.0% still). It needs about 100 MB for its own process while awake and about 0.25 MB per frame on a page. Shipping the fix is the first real release, after restoring the old default pack that 1.1.44 removed [3, 4.2].
3. **Voices:** no free API fits our rules, because every one of them sends the page text to a server. The lightweight fix is to choose the best voice already installed on the machine (today the reader takes the first one in the list, which is usually the worst). An on-device natural voice is possible later as an optional download, once one model passes licence and speed gates [6].
4. **The loop is buildable.** Google's API can upload, publish, roll back and report installs and uninstalls per day. It cannot edit listing text or screenshots. One setup on your Google account is needed, once [2, 8].
5. **Fewer, better items.** Several extensions overlap, Google has a rule against that, and new items are now limited. Merging concentrates users and ratings [7].
6. **Names:** the cursor pack's rename fits what Google says about ranking. The same approach is applied to the other items, a few at a time, measured with the store's own numbers [7].

## Decisions that are yours

Each has my recommendation first. Everything else in this plan I will simply do once you say "implement it all".

| # | Decision | Recommendation | Why it is yours |
|---|---|---|---|
| D1 | Store account setup: a Google Cloud project, one service account and its key, added on the dashboard's Account page | I drive it in the built-in browser while you sign in and approve 2-Step prompts (roughly fifteen minutes, once). Or you follow the checklist in `research/store-api-notes.md` section (d) | creates an access key on your account |
| D2 | Standing permission to publish updates of **existing** items without asking, inside the guards in Phase 6 | yes; rejections, wider permissions and anything unusual still stop and come to you | publishing is outward-facing |
| D3 | Cursor pack: keep the classic packs (Retro Pink, Sakura Peach, Starlight Purple) or move everyone to the Korean Y2K packs | **keep them**, as static packs. Retro Pink was the default until now, so removing it changes the cursor of most of the 1,906 users on update, and the store name says "Pink Retro" [4.2] | product taste |
| D4 | Merge and retire: Neurodivergent Reader into Cozy; Popup Blocker into Pink Ad Blocker; Read Aloud (draft) into Cozy; delete the duplicate Are You Cooked draft | yes to all four. Retiring items keep working and show one in-popup note pointing to the item that replaces them; unpublishing comes later, by your hand | removes listings |
| D5 | Rename round 1 (Phase 5 table) | approve the table | public names |
| D6 | Run a script that reads the public store search pages weekly to track our rank | **no**; the developer agreement restricts automated access to the store, and the API's impressions and page views measure the same thing [7] | account risk |
| D7 | Firefox and Edge: extend the loop to them after Chrome works | yes, as Phase 6b; needs an API key from each store, created by you | new credentials |

One thing outside the plan that needs your eyes: the main checkout of this **public** repo has personal documents staged for commit (ten `.rtf` files and one PDF, none of them extension files). I have not touched them. They should be unstaged and moved out before anyone commits on that branch.

## Phase 0: one source of truth (no store changes)

1. Bring the eleven October packages into git, one commit per extension on a branch per extension, each diffed against main and checked with the probes. Where October and main both changed a file, main's later fixes are kept and the October fix is re-applied on top.
2. Bring Link Cleaner into the monorepo (`privacy/lovespark-link-cleaner`, from the 1.0.6 package). Retrieve the Retro Pink theme's package from the store and add it (`themes/lovespark-retro-pink-theme`).
3. Record the nine missing store ids and confirm the twelve known ones against the dashboard (read from the signed-in browser). `tools/fleet-test/store-items.json` becomes the registry of record: id, folder, live version, approved name.
4. Move the upload tooling into the repo (`tools/ship/`) and fix it against Google's reference: the `publishType` values, polling the upload state, retry on 429 and 5xx, version must be higher than live, manifest name must equal the approved name, `rollback`, `queryMetrics`, no absolute paths. It gets a dry-run test that fails on each of those past mistakes. It is never run against the store to test it.
5. After D1: pull `fetchStatus` and 90 days of `queryMetrics` for every item as the baseline. This also shows what the 2 October renames did to Cookie, Pomodoro and Cozy.
6. Tag every release from now on (`<folder>@<version>`), so a live version always maps to a commit.
7. Read the dashboard's rejection notice for Sponsor Skip and the public reviews of Pink Ad Blocker (3 stars, the only item with a low rating). Both are unread today and both change what gets fixed first.

Done when: every live package can be rebuilt byte-for-byte from a tagged commit, and the registry has 21 ids.

## Phase 1: ship what is already fixed, in order of users

One release per item. Each passes the gate in Phase 6. Lowest-risk items go first so the pipeline is proven before it touches the cursor pack.

| Order | Item (users) | What ships |
|---|---|---|
| 1 | Link Cleaner (9) | 1.0.6: relative links fixed [4.2]. You use this one; it is also the canary for the pipeline |
| 2 | Reddit blocker (22), Notes (17), Aaron (10) | the October packages (24 versions of fixes for Reddit; Notes without the Google Fonts requests; Aaron with click-to-look-up and honest privacy text) |
| 3 | **Cursor pack (1,906)** | 1.1.45 = main's 1.1.44 plus: classic packs restored and a migration so nobody's stored choice changes (D3); an "Animations" switch, off by default when the system asks for reduced motion; listing count corrected (14 or 17 packs, not 21). Acceptance below |
| 4 | Pink Ad Blocker (312) | licence fix first (the rule lists ship under their own licences with a notice; the MIT claim covers our code only); listing claims cut down to what the code does; lists rebuilt and dated. Then what the reviews say |
| 5 | Anti Brainrot (173) | `/shorts/<id>` pages covered, match narrowed to `www` and `m`, one autoplay check instead of three, live chat no longer hidden with the sidebar; every selector checked on live YouTube first [9.6] |
| 6 | Cookie (58), Pomodoro (36), Cozy (29) | already live from October; their source lands in git (Phase 0), then: cookie observer debounced and injection cut; Pomodoro's all-pages script removed and the 5-second alarm dropped; Cozy injected on demand and every control labelled |
| 7 | Porn Blocker (23) | privacy text made true, with export and delete; the page-detectable markers removed; footer overlap fixed |
| 8 | Sponsor Skip (5, rejected) | resubmitted only after the rejection notice is read and its cause fixed; never the same package twice |
| 9 | Flappy Waifu (20), Dreamy Garden (17), Focus Blossom (9) | games: music streamed instead of decoded (about 43 MB saved), medal bug, render loop idles; Focus Blossom: unblock rule enforced in the service worker |

Before any of these: every "static" finding in `findings/` gets a browser probe that fails on it, or it is dropped from the list. Nothing is "fixed" on the strength of a code reading alone [9.1].

Cursor pack acceptance (the reference is a page with no extension):
- mouse still: main thread within 0.2 points of no extension, at normal speed and at a CPU four times slower;
- mouse moving at 60 moves a second on the 7,500-element page: within 1 point at normal speed, within 5 points at four times slower;
- memory: no more than 0.1 MB per frame (today about 0.25 MB), by not running the script in frames that have nothing to animate;
- measured with `tools/fleet-test/cursor_perf.py`, five alternating runs, and once on a real Windows machine with a visible cursor (Ashley PC, when it is free), because headless Chromium draws no cursor.

## Phase 2: merge and retire (after D4)

1. **Cozy absorbs Neurodivergent Reader and Read Aloud.** Cozy is the superset. The Reader's popup theme menu and Read Aloud's sentence queue move into Cozy; the Reader's 14 users get a final update with a note and a link.
2. **Pink Ad Blocker absorbs Popup Blocker** (3 users): the popup engine becomes a switch inside the ad blocker, rebuilt so a page cannot turn it off [4.2].
3. **Drafts:** Read Aloud is not published separately. One Are You Cooked draft is kept, fixed (`Mascot.png`, listing, privacy text) and published only if a slot allows it; the other is deleted. Anti-Doomscroll: its nudge becomes a feature of Anti Brainrot ("capability is a feature in an existing app before it is a new app"), unless you want it as its own item.
4. Pomodoro and Focus Blossom stay separate for now: different experiences (timer against garden), and Focus Blossom has a 5-star rating of its own. Revisit with three months of numbers.

## Phase 3: fleet-wide weight and consistency

One fix each, in the shared library or the build script, synced to all extensions and checked by the sweep.

1. A package builder with an allow-list: only files the manifest reaches go into the zip. Fonts cut to the families each extension uses (about 1 MB less per package); locales cut to English until real translations exist (Phase 5); mascot shipped at 32 and 64 px instead of one 150 KB image; polyfill stubs and unused shared scripts removed.
2. Shared footer: every link at least 32 px tall, and wraps without overlapping at 320 px [4.4].
3. Shared theme menu: `aria-expanded`, arrow keys, Escape. Header rule: settings gear out of the theme menu's row (Anti Brainrot and Cozy break it today).
4. Popups at most 360 px wide and 520 px tall with a scrolling body (Notes is 380 wide; Anti Brainrot 936 tall; Doomscroll 877; Focus Blossom 816).
5. One shared "local day" helper, replacing every UTC-midnight reset.
6. The Sparky mascot on every page that lacks it (Dreamy Garden, the cookie settings page, Pomodoro's blocked page, the Flappy game page).
7. One truth sweep of listing and privacy text against code, for all items, kept true afterwards by a check that compares the manifest's permissions and network hosts with the privacy file.
8. The case-of-filename check and the layout sweep join `ls-check`, so a broken image or an overlap blocks a release.

## Phase 4: voices

1. **Tier 0, in Cozy first.** One shared speech module: rank installed voices (local only, natural and enhanced voices first, matched to the page's language), wait for the voice list to load, read sentence by sentence, highlight the sentence being read with the CSS Custom Highlight API, rate and pitch controls, remember the choice. Sentence-sized utterances also avoid Chrome's reported cut-off of long utterances `[unverified: known from a search snippet only]`. A small help card says how to install a better system voice on Windows, macOS and ChromeOS, and says plainly that Windows Chrome has no natural voice built in. Voices that send text to a server ("Google ...", "Online (Natural)") are filtered out, or offered only behind a clear warning; my recommendation is filtered out.
2. **Tier 1, an experiment, not a promise.** An optional "natural voice" downloaded once, with consent, running on the device. A model ships only if it passes all three gates: (a) licence that allows MIT distribution without pulling in GPL (Kokoro's phonemizer fails this today; Pocket TTS passes on paper); (b) faster than real time on a low-end PC, measured on Ashley PC's CPU with the GPU unused; (c) store policy on downloading model data confirmed in writing. If none passes, Tier 0 stands and the monthly research watch re-checks the field.
3. No claim anywhere that a nicer voice improves comprehension; the evidence supports comfort, not comprehension [6].

## Phase 5: names and listings (after D5)

Rule: an item that already ranks for its phrase keeps its name. One change per item at a time. Measure with `queryMetrics` 14 days before and 28 days after, using impressions and page views (installs are too few per week on most items to tell a change from noise). Unchanged items are the controls.

| Item | Now | Proposed | Round |
|---|---|---|---|
| Cursor pack | Aesthetic Pink Retro Cursor Pack by LoveSpark | keep | control |
| Pink Ad Blocker | Pink Ad Blocker — Block Ads & Trackers | keep (first for "pink ad blocker"; the gain here is ratings) | control |
| Anti Brainrot | Anti Brainrot for YouTube — Block Shorts & Feed | keep for now; it already carries "Block Shorts" | control |
| Focus Blossom | Focus Blossom: Site Blocker & Digital Detox | keep (the October package dropped "Digital Detox"; that change is not taken) | control |
| Cookie, Pomodoro, Cozy | renamed 2 October | no change until their before-and-after numbers are read | measure |
| Retro Pink theme | LoveSpark Retro Pink | Aesthetic Pink Retro Theme by LoveSpark (the cursor pack's pattern, on the closest item to it) | 1 |
| Reddit blocker | LoveSpark Reddit Ad Blocker | Ad Blocker for Reddit - LoveSpark | 1, ships with Phase 1 |
| Link Cleaner | LoveSpark Link Cleaner | Link Cleaner - Remove URL Tracking \| LoveSpark | 1, ships with Phase 1 |
| Notes | LoveSpark Notes | Notes & Checklists - LoveSpark | 1, ships with Phase 1 |
| Aaron | Aaron — Public Knowledge Unblocker | Aaron - Open Access Research Paper Finder | 1, ships with Phase 1 |
| Sponsor Skip | YouTube Sponsor Skip | Sponsor Skip for YouTube - LoveSpark (the "for YouTube" form Google's branding page asks for) | with its resubmission |
| Porn Blocker | Porn Blocker Rewire Brain | Porn Blocker & NoFap Streak Tracker | 2 |
| Flappy Waifu | Flappy Waifu | Flappy Waifu – Kawaii Anime Arcade Game | 2 |
| Dreamy Garden | Dreamy Garden | Dreamy Garden – Cute Snake Game New Tab | 2 |

Also in this phase:
- Short descriptions rewritten to the 132-character limit with the main phrase once (drafts in `research/seo-notes.md`); these need the dashboard, so they are done in one sitting through the signed-in browser.
- **Real translations of the name and short description** for the cursor pack first (Korean and Japanese fit its Y2K Korean packs, then Spanish, Portuguese, German, French). This goes through the package's `_locales`, so it ships through the API. Evidence that localisation brings installs is practitioner-level only, so it is run as a measured test on one item.
- Screenshots regenerated from the headless harness, so they always match the shipped build.

## Phase 6: the loop (after D1 and D2)

Runs on the MacBook as a scheduled Claude Code task; every step is a script, and Claude (through the subscription, no paid API) is used only for the fixing and the research reading.

**Every week**
1. *Pull.* Open pull requests and unmerged branches are listed first (`gh pr list --state open`): work already written for a folder is read before anything new is built for it. Added 2026-12-05, after five open pull requests went unread by this audit. `fetchStatus` for every item (a rejection, a takedown or a warning is caught within the week instead of whenever someone opens the dashboard). `queryMetrics` appended to `fleet/metrics.jsonl`.
2. *Test.* The headless sweep and the defect probes over every folder, and a liveness check of the selectors that depend on other people's sites (YouTube, Reddit, the big consent dialogs), against the live sites.
3. *Refresh data.* Rebuild the block lists, tracking-parameter lists and cookie selectors from their upstream sources, from an allow-list of licences, with a size-change guard.
4. *Fix.* Failing probes first, then the next items of the backlog in `findings/`, at most three items a week.
5. *Ship.* The gate below, then upload, publish, confirm the live version through the API, tag, ledger.
6. *Report.* One line in the brain's project note and NOW.md's shipped list. You hear about it only when something needs you.

**Every month**
7. *Research watch.* Chrome's extension platform notes and store policy updates; deprecations that touch our manifests; the on-device voice field (Tier 1 gates re-run); new papers on reading support for dyslexia and ADHD. Small findings become backlog items; anything large becomes a research and plan file for you.
8. *Review.* Rename results against controls; uninstall rate per item; one optimisation proposed, with its number.

**The ship gate** (a release is held, not forced, when any line fails)
- tests, probes, sweep and `ls-check --strict` green; the package rebuilds from a tagged commit; version higher than live; manifest name equals the approved name;
- no open pull request touches the folder (`tools/ship` holds the release; `--ack-pr` for one that is knowingly left open);
- permissions not wider than the live version's (wider means review risk and a prompt to every user: held for you);
- no listing change needed (if one is, it is queued for a dashboard sitting);
- low-user items first; the cursor pack and the ad blocker never in the same week, and only after that week's first release has passed review;
- at most three submissions a week; a rejected package is never resubmitted unchanged; a rejection stops that item and brings you the reviewer's text;
- after publishing, uninstalls are compared with the item's 28-day baseline on days 1, 3 and 7; at more than double (and at least ten in number) the release is rolled back through the API and you are told.

**What you are needed for after setup:** a rejection, a permission increase, a new item, a rename, a retirement. Nothing else.

**6b.** Firefox and Edge through the adapters that already exist in `ls-shipd` (dry-run tested only), after four clean Chrome weeks (D7).

## What "better" means, in numbers

| Measure | Today | Target |
|---|---|---|
| Live versions that match a tagged commit | 0 of 21 | 21 of 21 |
| Store items behind their best available build | 14 | 0 |
| Defect probes failing | 5 of 6 on main (2 of those already fixed in what is live) | 0 on what is live |
| Cursor pack, mouse still, slow CPU | 74 to 96% busy with an animated pack (store 1.1.41) | within 0.2 points of no extension |
| Package weight that is unused fonts and duplicate locales | about 1 MB each | 0 |
| Items whose privacy text contradicts the code | at least 7 | 0 |
| Age of block lists | 86 to 288 days | 7 days or less |
| Hands-on time for an update | a dashboard session per item | none |

## Order

Phase 0 first (everything else rests on it). Phase 1 and Phase 3 run together, since most Phase 3 fixes ride along in Phase 1's releases. Phase 6 is built during Phase 1, using Phase 1's releases as its first real runs. Phases 2, 4 and 5 follow, each waiting only for its decision. Durations are not given: none has been measured yet, and the first week's releases will give real numbers.
