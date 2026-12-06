# Bugs & Iterations — lovespark-extensions (monorepo root)

Per-extension logs live in each folder's own `BUGS_AND_ITERATIONS.md`. This file covers repo-wide changes.

## 2026-10-08: ITER-001 — 116 extensions merged into one monorepo (65 repos with history + 51 never in git)

**Problem:** 263 GitHub repos, dozens of them single extensions; 51 extensions had never been in git at all
(only on one Mac); most repos had work stranded on unmerged branches; store privacy links pointed at ~70
separate repos (several of which never existed).
**Fix:** Each repo's latest-work branch was snapshot-committed, pushed, then imported with full history via
`git filter-repo --to-subdirectory-filter` (home paths rewritten to `~`, author email mapped to the GitHub
noreply address). Local-only extensions were imported as first commits. Store/privacy links now point here.
Old repos are archived (read-only), not deleted. Scripts + gate reports: `docs/monorepo/`.
**Verified:** backup gate, snapshot gate, assembly gate (tree + history fidelity, build parity, public-exposure
audit), pre-publish gate — independent verifier agents at each step.

## 2026-12-05: ITER-002 — Store fleet audit, headless test harness and plan

**Problem:** 21 Chrome Web Store items had not been looked at for months. Nothing recorded which commit a live
version came from; a batch of eleven fixed packages from 2026-10-02 sat outside git (three of them live); the
cursor pack's CPU fix had been on main since November without being shipped; no tool could test an extension
without opening a browser window.
**Done:** `docs/store-audit-2026-12/` (research.md, plan.md, 20 per-extension findings, research notes on the
store API, reading voices and store names, measurement evidence) and `tools/fleet-test/` (headless sweep, defect
probes, cursor benchmark, package-parity check, store item registry). No extension code changed in this entry.
**Measured:** all 19 store folders load in Chromium 149 with 0 manifest errors, install warnings or runtime
errors. 5 of 6 defect probes fail on main (popup blocker x2, cursor pack migration, cookie pause, link cleaner).
Cursor pack, 5 alternating runs: store 1.1.41 with an animated pack keeps the main thread 22 to 36% busy with the
mouse still on a 7,500-element page (74 to 96% on a CPU four times slower); main's 1.1.44 measures 0.0%.
**Corrections made along the way (all caught before reporting):** the first benchmark run measured the wrong pack
in some runs (install defaults overwrote the pack under test; the harness now asserts the applied pack); the
first layout sweep counted closed-menu items as overlaps (visibility test now follows ancestors); an audit
agent's claim that Sponsor Skip never loads was refuted by a probe on live YouTube.
**Run record:** seven Sonnet agents for audits and web research (store API 175,635 tokens; focus and YouTube
audits 115,103 plus six sub-agents; voices 220,282; cursor and games 291,741; reading tools 111,047; blockers
360,671; names 257,911), two page-fetch checks (23,772 and 17,759). Their web quotations were not script-checked
against source text; research.md section 10 says what was read by whom.
**Not covered:** Windows, a real low-end PC, a visible cursor, Firefox and Edge, any voice model's speed, user
reviews, the Sponsor Skip rejection notice.
RSI: 1 h 20 min of session (04:36 to 05:55) and 1.57 M agent tokens, six sub-agents not counted -> top loss: two wrong first measurements (benchmark race,
overlap over-count) each cost a rerun -> fix: both checks now assert what they measure; next automation: the
weekly loop in plan.md Phase 6.

## 2026-12-05: ITER-003: Fleet upgrade, built by Opus agents and verified by Fable

**Why:** Joona's go-ahead on the plan of ITER-002 ("imlement with opus"). Opus agents build one folder set each;
Fable checks every claim with its own probe runs, runs the commit gate and makes the commits. Nothing is uploaded
to any store in this work: no credentials exist and publishing is Joona's decision (plan D1, D2).

**Landed so far (branch `fleet/2026-12-upgrade`), each with its own commit message and folder log:**
- `tools/ship/` (store API client, release gate, dry run by default; 61 of 61 tests) and `tools/build/`
  (deterministic package builder; 10 of 10 tests).
- Shared library: keyboard theme menu, 32 px footer targets, reduced motion, local-day helper
  (`probe_sharedlib.py` 5 ok on my run).
- Sources of two live packages, tagged: Pomodoro 1.1.46 (139 of 139 package files identical) and Cozy 1.1.38
  (115 of 115).
- Reddit ad blocker 1.0.31, Focus Blossom 1.0.50, Aaron 1.0.28 (`probe_oct_b.py`: 8 DEFECT on the previous code,
  8 ok on the new, both my runs).
- The sweep now reports the commit gate per folder; `store-items.json` has approved names from the listing
  table of 2026-10-02.

**Mistake and fix:** six folders came back from the first wave failing the repo's commit hook (`ls-check`),
because the agent brief did not name the hook and nothing in the harness ran it. Cost: one follow-up round to
three agents. Fix: the brief carries the gate; `sweep.py` runs it per folder (commit f839670). A false positive
in the gate itself (BRAND-GRADIENT on an extension with no HTML page) was fixed in lovespark-a11y-toolkit with a
test that failed first (0.1.4).

**Not possible without a bypass, so not done:** a byte-identical commit of the live Cookie Banner Blocker 1.0.39
source. The folder reproduced the package (131 of 131 files) but fails the gate on five rules, and the hook has
no exception. Its 1.0.40 starts from that code and records the parity in its folder log; until then the only
copy of the 1.0.39 source is the package of 2026-10-02 outside git.

**Landed later the same day (one commit per extension, each with the coordinator's own before and after run in
its message):**
- Dyslexia Reader 1.0.36, Notes 1.0.45 and 1.0.46, Link Cleaner 1.0.8 (new in this repo) and 1.0.9, Sponsor Skip
  2.0.39, Pink Ad Blocker 1.1.3, Popup Blocker 1.0.4, Cozy 1.1.39, Cookie Banner Blocker 1.0.40, Pomodoro 1.1.47 and
  1.1.48, Focus Blossom 1.0.51 and 1.0.52, Porn Blocker 2.4.8 and 2.4.9, Flappy Waifu 1.0.42, Dreamy Garden 1.0.32,
  Are You Cooked 2.1.37, Anti Brainrot 1.0.44, cursor pack 1.1.45. Unified package builder and fuller release gate
  (`tools/ship` 92 of 92 tests, `tools/build` 15 pass, 1 skipped).
- Shared library synced to 94 folders (`scripts/sync-shared-lib.sh`, outside this repo, run against this worktree).
  On the way: a duplicate stylesheet link in `lovespark-gentle-timer/popup.html` blocked the sync's guard (removed);
  the script would have created nine unused library files in `dopamine-control` (it now skips folders that do not
  use the library); it rewrote the fleet registry from the worktree (it now leaves the registry alone for another
  checkout, and the registry was recomputed).

**Mistakes in this work, each with the check that now catches it:**
1. Gate false positive: MV3-SETTIMEOUT took a Node test file (`tests/background.test.js`) for the service worker and
   refused Sponsor Skip. Fixed in lovespark-a11y-toolkit 0.1.5 with a test that failed first.
2. Gate false positive: PERM-MISSING asked Are You Cooked for the `tabs` permission although it reads no tab URL or
   title. Fixed in 0.1.6 the same way.
3. Test queue (`tools/fleet-test/locked.py`): a waiting run blocked on one fixed slot, so when a cursor update probe
   hung (11 minutes, 0.6 s of CPU) six runs queued behind it for up to 13 minutes with two slots empty. Fixed in
   7b76712: first free slot, and every run is stopped after `LOVESPARK_TEST_TIMEOUT` (45 minutes by default).
4. The sync made every popup about 26 px taller (three footer links, each now 32 px, stacked). Sixteen popups already
   over Chrome's 600 px popup limit grew and four crossed it. My before/after comparison of the sync (98 folders, no
   folder worse, small targets 181 -> 86, gate failures 133 -> 35) did not count popup height, so it said "no folder
   worse". Found by reading the popup sizes afterwards. Fixed at the source: the shared footer puts its two buttons
   on one row (177 px -> 137 px; 909babf), `probe_sharedlib.py footer` requires it, and `sweep.py` now counts
   `tall_popup`.
5. No sweep had ever checked the Porn Blocker's popup: it closes itself until onboarding is done, the sweep logged
   one "could not open", and because that 1 was the same before and after, nobody opened it. The popup was 934 px
   tall with an unnamed field and a 2.05:1 link. `sweep.py` can now set the storage a folder needs first
   (`PRESET_STORAGE`); a self-closing page in another folder would still show only as one "could not open".
6. The release gate ran the plain `ls-check`, but the rule before a store submission is `ls-check --strict`
   (warnings are failures). By hand, 15 of the 20 store folders fail the strict check. The gate now holds a folder
   with any warning (test failed first). Those 15 folders are therefore not releasable yet; see below.
7. The audit of ITER-002 never listed the repository's open pull requests. Five were open (numbers 1, 2, 7, 13, 14,
   from October and November 2026), with fixes for the cursor pack, Focus Blossom, the cookie blocker, Notes, the ad
   blocker, Link Cleaner and 18 gate-failing folders. Found when listing pull requests before opening this one.
   Focus Blossom 1.0.52 ports number 13's fix (a block also holds in a tab already open on the site); the same gap
   was then found by probe in Pomodoro (1.1.48) and the Porn Blocker (2.4.9). Notes 1.0.46 and Link Cleaner 1.0.9
   port two fixes of number 7. The release gate now holds a folder while an open pull request touches it
   (`tools/ship`, five tests that failed first; run against this repository it holds Focus Blossom on number 13),
   and the plan's weekly loop starts by listing open pull requests. The comparison of all five against this branch
   is in the pull request's description.
8. Test queue again: `locked.py` searched every argument for "perf", "bench" or "cost" to decide that a run measures
   and must run alone. A sweep that named the folder `lovespark-hyperfocus-guard` matched, ran alone and held three
   probe runs behind it for 18 minutes. Only the script's name is looked at now (doctest that fails on the old code).
9. A probe that could not fail: the first "Back to a cached page" probe for Focus Blossom ran in a browser that
   Playwright starts with the back/forward cache off, on pages served by request interception. It said OK on the old
   code and would have said OK on any code. It now runs with the cache on, against a real local server, with a
   control page that shows the cache is in use. Result: the old code already blocked that case, so the listener
   written for it (in pull request 13) was not taken.

**Found, not fixed here (each needs its own pass):**
- Strict gate: 15 of 20 store folders fail `ls-check --strict`, 45 failures in all (A11Y-LIVE in 12 folders,
  MV3-STORAGE-KEY 10, A11Y-KI004 8, SEC-SENDMSG 5, QUAL-README 5, QUAL-LICENSE 3, QUAL-CHANGELOG-DRIFT 2). Some are
  likely false positives ("may need aria-live"); each needs a fix or a rule correction with a test before any
  upload.
- Contrast, static: the sync's audit lists 606 call sites where white text sits on `--ls-pink-deep` (3.7:1 in Beige,
  2.03:1 in Slate; 4.5:1 needed). 228 are one rule, the shared footer's Ko-fi button. The audit names a token,
  `--ls-fill-on-white-text`, that the library does not define.
- Contrast, measured in the browser (`tools/fleet-test/contrast.py`, new): see the numbers under "Final
  verification". Header titles in white on the pink gradient and accent-coloured text are the common cases.
- 15 folders still fail the commit gate for older reasons (57 failures); 14 were left on the old library: `_archive/`
  `lovespark-fidget-clicker` and `lovespark-quick-save`; `privacy/` `lovespark-referrer-shield`,
  `lovespark-twitch-adblock`, `lovespark-email-guard`, `lovespark-fingerprint-shield`, `lovespark-metadata-scrubber`;
  `productivity/` `lovespark-link-saver`, `lovespark-planner`, `lovespark-yt-digest`; `reading/`
  `lovespark-reading-progress`; `infrastructure/lovespark-bridge`; `neurodivergent/` `lovespark-stim-board`,
  `lovespark-stretch-reminder`. The fifteenth is `neurodivergent/dopamine-control` (8 failures; it does not use the
  shared library). Open pull request 2 addresses 13 of the 14 and dopamine-control.
- Popups taller than Chrome's 600 px limit: 14 folders (document height 604 to 1,251 px). Two are on the store:
  `neurodivergent/lovespark-doomscroll` (863 px) and `neurodivergent/neurodivergent-reader` (604 px, which also has
  the store folders' last 14 small targets and 4 unnamed controls).
- Not ported from the old pull requests: number 2's fixes for the gate-failing folders (among them real bugs:
  Stretch Reminder has no `notifications` permission, Link Saver and quick-save store an undefined address and
  title), number 1's PRIVACY.md for 70 folders (its text is no longer true for the cursor pack, cookie blocker, Cozy
  and Notes), number 7's bundled fonts for the Notes popup.
- `Games/lovespark-color-match` and `Games/lovespark-word-scramble` do not load in Chromium: the manifest names
  icons that were never generated. Neither is on a store.
- The two copies of `ls-check` (the toolkit repo and `scripts/ls-check.py` beside the checkout) are kept in step by
  hand.

**Run record, Opus agents (tokens as reported by the harness at hand-back):** ship 233,250; sharedlib (with
tools/build) 220,586; oct-live 188,012; oct-b 326,881; oct-c 348,769; ship2 214,827; cozy 336,376; cookies 263,112;
adblock 290,734; focus 364,620; games 204,666; cursor 369,184; brainrot 311,550; one page-fetch check 17,644;
comparison of the five open pull requests 192,051 (read-only; it ran no build and no ls-check, and read 5 of the 71
privacy texts of number 1). Sum 3,882,262. Every hand-back was checked by the coordinator's own probe run on the previous and the new code before
its commit; where a sweep was the builder's, the commit message says so.

**Final verification (coordinator's runs, headless Chromium 149, MacBook M1 Pro, 2026-12-05 09:04 to 10:05):**
- Sweep of all 115 folders, twice (once alone for its timings, once for popup height): 113 load with no manifest
  error, install warning or runtime error; the two that do not are the unpublished games above. The 20 store folders:
  0 overlaps, 0 sideways scroll, 0 clipped text, 0 broken images, 0 commit-gate failures, 0 popups over 600 px except
  the two named above; the only console errors and failed requests are in Notes' prototype page `index.html`, which
  is not in the package. Fleet totals: 110 small targets, 36 unnamed controls, 5 overlaps, 5 pages with sideways
  scroll, 14 tall popups, 57 gate failures in 15 folders.
- Probes on the committed code: cursor pack 16 OK; Focus Blossom 12 OK; Pomodoro 12 OK; Porn Blocker 10 OK; Notes 7 OK;
  Link Cleaner 12 OK. Each fix of this entry failed its probe on the code before it.
- Contrast, measured in the browser (`contrast.py`, every page and theme of the 20 store folders): 1,187 texts whose
  declared colours are below their ratio (4.5:1, or 3:1 large). The count is an upper bound: on a gradient the worst
  colour stop is used. Largest: Pomodoro 421 (its three accent themes about 90 each), Notes 156, Pink Ad Blocker 90,
  Flappy Waifu 82. By theme: Beige 320, Retro 302, Dark 33. Most common colours: plum `rgb(158, 77, 110)` (233) and
  brown `rgb(139, 111, 71)` (166) on pink and beige gradients. This is a baseline; nothing was changed for it.
- Cursor pack benchmark (`cursor_perf.py`, page of 18,900 nodes and 21 frames, 480 mouse moves in 8 s, 5 alternating
  runs per case, median and range of the main thread's busy share; the machine's load average was 2 to 4):
  mouse still: no measurable difference from no extension (0.0 to 0.1% in every case, 1.1.44 and 1.1.45).
  Mouse moving, normal speed: no extension 4.3% (3.4 to 4.5); 1.1.45 with a static pack 4.7% (4.0 to 4.9), no
  measurable difference; 1.1.45 with an animated pack 5.6% (5.1 to 5.9), slower by 1.3 points; 1.1.44 animated 5.3%
  (4.8 to 6.0), no measurable difference from 1.1.45. The animated pack's cost is bound by the frame changes: about
  6.5 style recalculations a second (0.45% style, 0.26% script; the rest is not attributed). The plan's target for a
  moving mouse (within 1 point of no extension) is missed by 0.3 for animated packs and met for static ones; the
  builder's own run had measured +0.9. Page memory: 9.9 MB of script heap with 1.1.45, 15.2 MB with 1.1.44, 9.5 MB
  without the extension (the script no longer runs in the 20 inner frames). With the CPU slowed four times the
  measured share went down, not up (2.1% without the extension), so those rows say nothing about a slow machine and
  are not reported. Headless Chromium draws no cursor; a real Windows machine has not been measured.
RSI: about 4 h 10 min of session for ITER-003 (05:55 to 10:05) and 3.88 M agent tokens -> top loss: checks that
could not fail or did not look (a sweep that never opened one popup, a probe in a browser with the cache off, a gate
that was not strict, an audit that never listed pull requests), each found late by hand -> fix: each now has a check
that failed first; next automation: `contrast.py` and the popup-height count into the release gate, so a contrast or
height regression holds a release instead of waiting for a sweep to be read.

## 2026-12-05: ITER-004: Strict gate, 20 of 20 store folders clean

**Result.** `ls-check --strict` (the rule before a store submission) on the 20 store folders: 45 not passed in 15 folders this morning, 0 now. Branch `fleet/2026-12-strict-gate`, 13 commits. Nothing uploaded.

**How the 45 were resolved.**
- 21 were rule false alarms, fixed in the checker, not waived in the folders: toolkit `lovespark-a11y-toolkit` 0.1.7, entry LS-6 (A11Y-LIVE, A11Y-KI004, SEC-SENDMSG, MV3-STORAGE-KEY now read structure instead of lines; seven tests failed first; old and new rules over all 115 folders, every removed finding has a named reason). Waivers now exist and need a reason: `ls-check-ok RULE-ID: reason` / `ls-check-ok RULE-ID #id: reason`.
- 24 were real, fixed by two Opus agents (one folder set each) and verified by my own runs before each commit: Flappy Waifu 1.0.43, Pomodoro 1.1.49, Anti-Doomscroll 0.1.40, Read Aloud (CHANGELOG only), Are You Cooked 2.1.38, Cookie Banner Blocker 1.0.41, Link Cleaner 1.0.10, Popup Blocker 1.0.5, Reddit ad blocker 1.0.32, Notes 1.0.47, Sponsor Skip 2.0.40. 16 waivers in all, each naming what the element is (an image, an aria-hidden icon, a drag state, a value written once at load, a dialog or listbox that announces itself).
- Browser contrast check, before -> after (texts below AA, upper bound): Flappy 85 -> 79, Pomodoro 426 -> 412, Cookie 46 -> 40, Popup Blocker 21 -> 11, Notes 159 -> 153, Sponsor Skip 62 -> 60, Link Cleaner and Reddit unchanged; none added anywhere.

**Found on the way: Sponsor Skip did not run at all in Chromium** (worker never answered, content script never ran on YouTube): `core.js` declared top-level names that `background.js` and `content.js` declared again, and scripts sharing one scope stop at the second declaration. In the repo since the first import (2026-10-08); the 2.0.37 package saved for the store has it too; whether the rejected store version 2.0.36 has it is unverified. Fixed in 2.0.40.

**Mistakes, with the check that now catches each.**
1. *A probe that could not fail, again (repeat of ITER-003 mistake 9).* `probes.py sponsor-skip` was written for exactly this defect but read errors from `chrome://extensions` (headless Chromium never lists a worker's start-up error) and took "worker registered" as "worker running", so ITER-003 reported Sponsor Skip 2.0.39 as verified. Check: the probe now asks the worker (`ping`) and the content script (`getPageState`); DEFECT on 2.0.39, OK on 2.0.40.
2. *The sweep's "113 folders load with no runtime error" (ITER-003, PR 15) was not true for Sponsor Skip*, for the same reason. Check: `tools/fleet-test/shared_scope.cjs`, run by the sweep for every folder (`scope_redeclared`): it found all three places on 2.0.39 and none on 2.0.40 or the other 114 folders.
3. *The contrast check ignored opacity*, so text dimmed with `opacity` was measured at full strength (Pomodoro footer passed in Dark; really 2.59:1). Check: `contrast.py` paints opacity on the text and every ancestor.

**Found, not fixed.** Pomodoro gradient themes: most text still fails in the contrast model (about 84 to 96 per theme), and its PRIVACY.md says only LoveSpark Planner and Mission Control can request data while `background.js` answers `EXPORT_STATE` from any extension once Companion Apps is on. Sponsor Skip `tests/check-package.js` custody check fails on `lib/lovespark-footer.css` (shared-library sync without updating `evidence/preexisting-lib.sha256`); `saveModes()` still drops a failed save. Notes: calendar day cells and backlink items are `div`s a keyboard cannot reach. Read Aloud: a shared-library sync changed six packaged files with no version bump (recorded under Unreleased). 8 LICENSE files elsewhere in the fleet still spell the surname "Tyrinoksa" (4 corrected here: Pomodoro, Link Cleaner, Popup Blocker, Reddit ad blocker).

**Run record.** Two Opus agents: set A 282,259 tokens (134 tool calls), set B 276,115 tokens (128 tool calls); the session's own tokens are not known. Every agent result was re-run by me: strict check, contrast before/after, sweep, 82 probes (0 DEFECT, 0 SKIP), agent B's switch probe (14 DEFECT on main, 22 OK) and Notes probe (crashes on main, 14 OK), screenshots looked at in solid and gradient themes.

RSI: 45 strict failures held every store folder -> top loss was a check claiming what it could not see (chrome://extensions errors, registration as liveness, opacity) -> fixed by checks that ask the running code and paint what the browser paints; next automation: run `shared_scope.cjs` in the commit hook, not only the sweep.

## 2026-12-06: ITER-005: Store key set up; the ship tool could not read it from the Keychain

**Result.** Joona created the service account in Google Cloud and added it to the developer dashboard. Claude put the key in the Keychain item `lovespark-cws-sa` at his request and deleted the downloaded file once the stored copy read back byte for byte. `tools/ship/cws.py` now loads it.

**Bug.** `_keychain_read` returned what `security find-generic-password -w` printed. That command prints the value as hex when it holds a newline, and the JSON key Google downloads is multi-line. So the documented setup command stored a key that the tool's own reader turned into "service-account key is not valid JSON". It was never caught because every test mocks `_keychain_read` (the tests must never read the Keychain), so the real command's output format was never exercised.

**Fix.** The reader decodes an all-hex value back to text when the result is a JSON object, and leaves any other value alone. Three tests (`TestKeychainHex`); the multi-line case failed before the fix. Ship tests 95 of 95. The real Keychain item loads through `load_service_account` (type and service-account email checked; the key was never printed).

**Still open.** Publisher id not recorded. No call has been made to the store yet. Store ids: 12 of 21 items have them.

RSI: one round trip lost on the first real run -> a test double stood in for an OS command whose output format nobody checked -> the test now feeds the real hex shape.

**Later the same day: the first real store calls.** With the publisher id, `ship.py status` failed with `CERTIFICATE_VERIFY_FAILED`: the python.org Python 3.14 on this Mac has no CA certificates loaded. It passed with `SSL_CERT_FILE=/etc/ssl/cert.pem`. Fixed in the tool, not on the machine: `cws._tls_context()` adds the system bundle when Python has no CA loaded and `SSL_CERT_FILE` is unset; verification stays on. The publisher id is kept in the Keychain item `lovespark-cws-publisher` (not secret, but kept out of the public repo), read after the flag, the environment variable and the registry. Tests `TestTlsAndPublisher` (3); ship tests 98 of 98. The real `status` call with no environment variables returned all 12 items with a store id: every one PUBLISHED, none taken down or warned. YouTube Sponsor Skip shows 2.0.36 published and a submission of 2.0.36 REJECTED. No billing account was needed.

## 2026-12-06: ITER-006: First store round prepared; the permission check judged keys, not warnings

**Joona's words:** "just push everything. Then just submit", and later, answering two questions: download the live packages "Yes", weekly cap "All 12 now". Cursor pack: keep the name, remove the three Classic packs (1.1.46, its own log).

**Live packages.** All 12 items with a store id were downloaded from Google's update server (`clients2.google.com`, crx3, about 12 MB) and converted to zips in `tools/ship/state/packages/` (git-ignored). Their versions match `fetchStatus`.

**The permission check was too strict, in the wrong way.** It held 5 of 12 because a manifest key was wider than the live one, although only a new install *warning* disables an extension for existing users (Chrome docs, permission-warnings page). New `tools/fleet-test/perm_warnings.py` asks Chromium (`chrome.management.getPermissionWarningsByManifest`) for the warnings of both manifests. The gate now passes a key-wise widening only when that comparison was recorded for exactly those manifests with nothing added (`gate.check_warnings_evidence`, 6 tests). Calibrated on a real defect: main's Dyslexia Reader 1.0.36 (`tabs` added by an automated pass) shows ADDED "Read your browsing history", so it would have been disabled for its users. Fixed in 1.0.37. Cozy's `tabs` was covered by its `<all_urls>` (Chrome docs: the tabs warning "won't show if the extension also requests <all_urls>") and was removed as redundant (1.1.40). All 12 now: same warnings as live.

**Notes held.** The live Notes 1.0.42 is a New Tab page app that stores its list under `note_index`. The repo's Notes is a popup app reading `ls_notes_index`, and it migrates only an older localStorage format. An update would show existing users an empty list and take their New Tab page away. Not submitted. It needs a migration from `note_index`, with a probe that fails on 1.0.47.

**Settings carried over.** The other 11 were compared by storage keys, live against main. The only keys the live versions use and main no longer does: an old `darkMode` preference (falls back to the default theme) and the cookie blocker's per-site tally (dropped on purpose in 1.0.40).

**Package files settled** in the registry (`ship_exclude` / `ship_include`): unused shared-library scripts, build scripts, prototype pages, unused font and footer copies left out; Cozy's guide pages and the Dyslexia Reader's font licence kept. Focus Blossom gets a `package-include.txt` for its computed `blocked.html` path.

**`--lift-cap`** added (recorded in `state/skips.jsonl`). Ship tests 105 of 105.

RSI: one false hold class (key-wise permissions) -> the gate had no way to ask Chrome -> perm_warnings.py plus recorded evidence; it caught a real disabling update on its first run.

**Submitted, 2026-12-06 13:4x.** `ship.py release --yes-publish` for 11 items (Notes held). Upload `SUCCEEDED` and publish state `PENDING_REVIEW` for every one, confirmed by `fetchStatus` after each: cursor pack 1.1.46, Pink Ad Blocker 1.1.3, Cookie Banner Blocker 1.0.41, Pomodoro 1.1.49, Cozy 1.1.40, Reddit 1.0.32, Dyslexia Reader 1.0.37, Aaron 1.0.28, Focus Blossom 1.0.52, Link Cleaner 1.0.10, Sponsor Skip 2.0.40. The live versions stay published until each passes review. The gate passed all 11 with recorded browser runs for the exact packages: 16 runs, 239 OK, 0 DEFECT, 1 SKIP. The SKIP is the cursor probe `update-1.1.44-*`, whose "old" commit is now 1.1.46 itself; the real update from 1.1.41 passed. Open pull requests 1, 2, 7, 13 and 14 were acknowledged with `--ack-pr`, and the weekly cap was lifted with Joona's words; both are recorded in `tools/ship/state/skips.jsonl`.

## 2026-12-06: ITER-007: Notes 1.0.48 built and uploaded; publish refused for missing dashboard justifications

**Notes migration (PR 20, merged d01b09a).** The store's Notes 1.0.42 is a New Tab app with its own storage keys (`note_index`, plain-string `note_<id>`). The repo's Notes would have shown every existing user an empty list and taken back their New Tab page. `shared/migrate-newtab.js` copies the old notes into the new index on install and update and before every index load. It is idempotent and never deletes `note_index`. The `newtab` override is kept. New probe `tools/fleet-test/probe_notes_update.py` runs the real update from the live zip: DEFECT on 1.0.47, OK on 1.0.48. Gate: 13 checks pass, with probe_oct_b 13 OK, probe_notes_update 1 OK and perm_warnings SAME (both show only the New Tab warning). The sweep's 26 console errors and 22 failed requests all come from the prototype `index.html`, which the package excludes.

**Refused at publish.** The upload succeeded (1.0.48 is the draft), then `:publish` returned HTTP 400 `INVALID_ITEM_METADATA`: "does not meet the requirements ... Check the Developer Dashboard". Live stays 1.0.42 (fetchStatus: PUBLISHED, nothing submitted). Cause, not yet confirmed on the dashboard [unverified]: 1.0.48 adds `unlimitedStorage`, `alarms` and `contextMenus`, and each new API permission needs a written justification on the Privacy tab, which the API cannot set. Why it was missed: the gate checked whether a permission adds an install warning, not whether the store needs paperwork for it.

**Prevention, enforced.** New gate check `justifications` (`gate.check_justified`): every API permission the live package lacks must be listed in the registry item's `justified_permissions`, written once the justification is saved on the dashboard. Run over all 12 live items, it holds only Notes and passes the 11 that published, so it fails on the real defect and on nothing else. Ship tests: 109 of 109.

RSI: one wasted publish (draft uploaded, refused) -> the gate modelled Chrome's warnings but not the store's dashboard requirements -> `justifications` check, proven against the store's own accept/refuse history.

**Resolved without the dashboard, 2026-12-06 evening.** The store API cannot set justifications (v2 has only upload, publish, cancel, rollback and deploy percentage), Claude's access to Chrome is read-only, and the Browser pane cannot load the Web Store. So Notes 1.0.49 (PR 22) ships with only `storage`, as the live 1.0.42 does. Version snapshots move to the open page, and the alarm and clipper code is removed (in history at 1.0.48). The gate passed all 14 checks, including the new `justifications`. Upload SUCCEEDED and publish returned PENDING_REVIEW, confirmed by fetchStatus (submitted 1.0.49, published 1.0.42). All 12 store items in this round are now in review.

## 2026-12-06: ITER-008: Three upgraded store listings had no store ID; two submitted, review results in

**Found:** of 21 registry items, 9 had `store_id: null`, so they were upgraded but never uploaded. The API can't list a publisher's items. The IDs came from store links on the website, and `fetchStatus` (which answers only for this publisher's items) confirmed four: Anti Brainrot `hjelm…`, Flappy Waifu `abbbd…`, Dreamy Garden `nllak…`, Retro Pink `ohadf…`. Three IDs on the website returned 403: other publishers' listings or old copies. Retro Pink has no folder in the repo, so it wasn't upgraded. Porn Blocker and Popup Blocker are public, but their IDs weren't found. Read Aloud, Are You Cooked and Anti-Doomscroll were never published.

**Registry:** added the four IDs; set store names to the live names (with their emoji); excluded the shared-lib files these extensions never load.

**Submitted:** Anti Brainrot 1.0.44 (probe_brainrot 8 OK) and Flappy Waifu 1.0.43 (probe_games 24 OK). The gate passed all 14 checks for each. Publish state PENDING_REVIEW for both, confirmed by fetchStatus.

**Held:** Dreamy Garden 1.0.32 adds `storage` (used by the shared lib's theme, stats and badge code), which needs a dashboard justification; it will ship with v2.

**Review results for the first round (fetchStatus 2026-12-06 evening):** 9 approved and live (cursor pack 1.1.46, Cookie Banner Blocker 1.0.41, Pomodoro 1.1.49, Cozy 1.1.40, Reddit 1.0.32, Dyslexia Reader 1.0.37, Focus Blossom 1.0.52, Link Cleaner 1.0.10, Sponsor Skip 2.0.40). Pink Ad Blocker 1.1.3 and Notes 1.0.49 are pending. **Aaron 1.0.28 was REJECTED.** The API gives no reason, and none was found in the linked Gmail; the old 1.0.0 stays live.

## 2026-12-06: ITER-009: Dreamy Garden v2 built (PR 26); release ready except one dashboard justification

Joona: "make it a lot more complex". The design (`Games/dreamy-garden/DESIGN-v2.md`) was written by the session model and built by an Opus agent in its own worktree (~316k + ~351k tokens, 2 passes). Verified independently in this session on the merged commits: 12 dreamy probes OK (the 8 new ones DEFECT on 1.0.32), `ls-check --strict` 38/0/0, and the screenshots looked at by eye. The review found a real defect: HUD pills drawn on the board hid blocking cloud and hedge tiles. Fix: the HUD moved under the board. The probe `dreamy-hud` covers 12 stages and 3 Daily seeds; it reports DEFECT on 85474a4 and OK on b30ccb7.

Release gate for 1.0.33: probe_games 12 OK recorded; Chromium shows no new install warning (SAME); `icons/icon.svg` excluded. One hold remains: the `storage` justification on the dashboard, used by the shared lib's theme, stats, badge and lifecycle code; dropping it would mean forking the shared lib. Once Joona saves it: add `"justified_permissions": ["storage"]` to the item and run `release --yes-publish`.
