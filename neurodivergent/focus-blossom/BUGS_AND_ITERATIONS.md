# Bugs & Iterations

## 2026-12-05 — v1.0.52 — A block also holds in a tab already open on the site

**Problem:** Blocking a site left every tab already open on it usable: you could keep scrolling the site you had just blocked until you reloaded or followed a link.
**Root cause:** the only enforcement was the network rule (`declarativeNetRequest`, `main_frame`), and a network rule acts on new page requests. A tab that is already showing the page makes none. Open pull request 13 (2026-11-03) had the fix and was never merged; the audit of 2026-12-05 did not list open pull requests, so 1.0.50 and 1.0.51 were built without it.
**Fix (the first part of pull request 13, written onto 1.0.51's code by hand):** `redirectOpenTabs(gardens)` looks at the open tabs once (`tab.pendingUrl || tab.url`) and sends those on a blocked domain or its subdomains to the block page (`blockedDomainFor`, the same matching as the network rule, never a lookalike). It runs wherever a block comes on: at the end of `blockSite()`, and at the end of `syncBlockingRules()`, which covers a backup import and browser start. No new permission: `<all_urls>` host access already lets the worker read a tab's address. Nothing is stored; PRIVACY.md, the store listing's permission text and CWS-LISTING.md say what the comparison does.
**Blast radius (same root cause, another path):** a backup import can add a garden that is blocked. The first version of this port redirected tabs only in `blockSite()`, so an imported block still left open tabs usable; the probe `blossom-import-open-tab` was written for it and failed on that version.
**Not taken from pull request 13:** its `tabs.onUpdated` listener (compare every tab's address with the block list on every address change). The case given for it, a page restored by Back from the back/forward cache, did not reproduce: with the cache switched on in the test browser and a control page shown to come back from it, Back to a site blocked meanwhile already landed on the block page on 1.0.51. In-app navigation cannot move a tab onto another host. The listener would wake the service worker on every address change in every tab, and the privacy text would have to say that every address is compared; without it the extension looks at tabs only at the moment a block comes on.
**Verified:** headless Chromium 149, `tools/fleet-test/probe_focus.py`. On 1.0.51: `blossom-open-tab` DEFECT (3 s after blocking news.test the open tabs on news.test and m.news.test are still on it), `blossom-history-back` OK. On the first version of the port: `blossom-import-open-tab` DEFECT. On 1.0.52: all 12 Focus Blossom probes OK (the three above and the nine of 1.0.51); `probe_oct_b.py blossom-base-css blossom-theme-js` OK. `ls-check`: see the commit message.
**Files:** `background.js`, `manifest.json` (1.0.51 -> 1.0.52), `CHANGELOG.md`, `PRIVACY.md`, `cws-listing.json`, `CWS-LISTING.md`, `SUBMIT.md`; `tools/fleet-test/probe_focus.py`.

## 2026-12-05 — v1.0.50 — October 2026 package brought into git

**Problem:** The package built on 2026-10-02 (`focus-blossom-website-blocker-1.0.49-chrome.zip`) was made outside git and never uploaded.
**Root cause (the bug the package fixed):** `.zipignore` excluded `lib/lovespark-base.css` and `lib/lovespark-theme.js`, but `popup.html` loads both, so the zip built by `scripts/build-zips.sh` shipped a popup that requested two missing files. Every JS file was identical between the package and the repo: this packaging fix is the package's only code-level change.
**From the October package:** the two lines removed from `.zipignore` (with a comment saying why); the new short description ("Block distracting websites and grow a flower garden as you stay focused. Manage blocked sites and track your progress.") in `_locales/en`, `en_AU`, `en_GB`, `en_US`. Only the description value was changed; the package's reformatting of those JSON files was not taken (same content).
**Not taken from the package:** the rename to "Focus Blossom - Website Blocker" in the locales, page titles and `action.default_title` (store-audit plan Phase 5: the current name stays). Removal of `background.scripts` and the gecko block: both are Firefox keys that `scripts/build-zips.sh` strips from the Chrome zip.
**Kept from the repo:** commit 24dd942 (2026-10-08) pointed PRIVACY.md's and settings.html's GitHub links at `lovespark-extensions`; the package still had the old `focus-blossom` repo links, so the repo's files stay as they are.
**Version:** repo 1.0.48, package 1.0.49 -> 1.0.50.
**Verified:** `tools/fleet-test/probe_oct_b.py blossom-base-css blossom-theme-js` (builds the Chrome package the way the build script does, honouring `.zipignore`, then opens its popup): DEFECT on the unmodified code, OK after. Sweep: see the 2026-12-05 audit report.

## 2026-05-08 — v1.0.43 — Twitter/X rename bypass

**Problem:** Typing `https://x.com/...` directly bypassed the blocker. Users who added the "twitter.com" preset only got a `||twitter.com` DNR rule, which never matches `x.com` requests, so the page loaded normally.
**Root cause:** Preset hardcoded `twitter.com` (since 1.0.0) but Twitter renamed to `x.com` in 2023; codebase had no alias mapping, so the two domains were treated as unrelated.
**Fix:**
1. Renamed preset `twitter.com` → `x.com` in `popup.html` and `cws-shots/popup.html`.
2. Added `ALIASES = { "twitter.com": ["x.com"], "x.com": ["twitter.com"] }` to `popup.js` — `addSite()` and the preset click handler now route through `blockWithAliases()`, which blocks every aliased host in one go.
3. Added a one-shot `migrateAliases()` step at the top of `syncBlockingRules()` in `background.js` — on next startup, existing users with stale `twitter.com` gardens automatically get `x.com` blocked too (and vice versa).
**Files:** popup.html, cws-shots/popup.html, popup.js, background.js, manifest.json

## 2026-04-27 — v1.0.41 — Remove dead shared lib files

**Problem:** BRAND-DEAD-LIB warning — 4 lib files (lovespark-popup.js, lovespark-badge.js, lovespark-lifecycle.js, lovespark-stats.js) shipped in lib/ but never referenced from any HTML. Bloated bundle and tripped fleet-audit.
**Root cause:** sync-shared-lib.sh copies the full canonical set; focus-blossom only consumes base/theme/footer/tokens.
**Fix:** Deleted the four unused lib files. Bumped manifest 1.0.40 → 1.0.41. Health 83 → 84 (39/39 checks pass).

## : |2026-03-05|||fix: replace broken footer with aesthetic ls-footer

**Problem:** |2026-03-05|||fix: replace broken footer with aesthetic ls-footer
**Files:** lib/lovespark-base.css,lib/lovespark-footer.css,lib/lovespark-footer.js,manifest.json,popup.html
**Commit:** 25f0693

## : |2026-03-05|||Fix theme dropdown: add missing CSS styles for styled dropdown menu

**Problem:** |2026-03-05|||Fix theme dropdown: add missing CSS styles for styled dropdown menu
**Files:** manifest.json,popup.css
**Commit:** 6ece18a

## : |2026-03-05|||fix: theme title text visibility on beige (#4a7c59 earthy green) and slate (#d4714e terracotta)

**Problem:** |2026-03-05|||fix: theme title text visibility on beige (#4a7c59 earthy green) and slate (#d4714e terracotta)
**Files:** manifest.json,popup.css,settings.css
**Commit:** 8a158f3

## : |2026-02-26|||Fix blocked page redirect: add web_accessible_resources

**Problem:** |2026-02-26|||Fix blocked page redirect: add web_accessible_resources
**Details:** declarativeNetRequest redirect to blocked.html requires the page
and its dependencies to be listed in web_accessible_resources,
otherwise Chrome shows ERR_BLOCKED_BY_CLIENT instead of the garden.
**Files:** manifest.json
**Commit:** ad6a9c4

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

## 2026-07-08: CWS/AMO submission bundle committed (P0-4-commit-3)

**Problem:** Focus Blossom had no committed CWS Web Store / AMO submission package — CWS-LISTING.md, PRIVACY.md, SUBMIT.md, and cws-shots/ existed only as generator output on disk, never landed in git, so the extension wasn't submission-ready from a clean checkout.
**Root cause:** `fleet-to-store` generates these artifacts locally but a separate commit step was needed to land them, bump the patch version, and rebuild the store zips.
**Fix:** Verified PRIVACY.md is truthful (local-storage-only, zero external transmission) and CWS-LISTING.md's single-purpose + per-permission + host-permission justifications match the actual manifest.json permissions. Bumped manifest.json to v1.0.45. Rebuilt *-chrome.zip / *-firefox.zip via the canonical `scripts/build-zips.sh`; Firefox zip passed `amo-validate.py`. Committed the bundle.
**Files:** CWS-LISTING.md, PRIVACY.md, SUBMIT.md, cws-shots/, manifest.json

## 2026-07-08: R-cws-a11y-3 — land stranded shared-lib sync files + confirm A11Y-CONTRAST blocker

**Problem:** `lib/lovespark-badge.js`, `lib/lovespark-lifecycle.js`, `lib/lovespark-popup.js`, `lib/lovespark-stats.js` sat on disk as untracked files (byte-identical to canonical `Extensions/infrastructure/lovespark-shared-lib/`) — a prior sync pass wrote them but never `git add`ed them. `ls-check .` also reported `A11Y-CONTRAST: 3 failure(s)`.
**Root cause:** Leftover uncommitted sync output (same class as the 2026-07-08 P0-4-commit-3 pattern seen fleet-wide). Separately, `A11Y-CONTRAST` is a fleet-wide defect in canonical `lovespark-shared-lib/lovespark-tokens.css` itself: beige hint-text at 0.8 opacity (4.26:1, needs 4.5:1), slate muted-text on glass-strong (4.17:1, needs 4.5:1), slate slider-thumb on track (2.65:1, needs 3.0:1) — matches documented KI-002/KI-003/KI-004. Confirmed real (not a false alarm from the checker): running `audit-contrast.py --hardcoded` (old fallback values) passes clean, so the live canonical values are the actual regression.
**Fix:** Committed the four already-correct, already-on-disk lib files (finishes the prior sync, no content change). `A11Y-CONTRAST` is out of scope for this repo — the fix belongs in the canonical `lovespark-shared-lib` repo (not one of this unit's assigned repos); flagged separately.
**Files:** lib/lovespark-badge.js, lib/lovespark-lifecycle.js, lib/lovespark-popup.js, lib/lovespark-stats.js, manifest.json (1.0.45 → 1.0.46)

## 2026-07-08: P2-sync-3 — re-sync canonical tokens.css after KI-002/003/004 contrast fix, rebuild zips

**Problem:** `ls-check .` was blocked on `A11Y-CONTRAST` (3 failures: beige hint-text 0.8-opacity 4.26:1, slate muted-on-glass-strong 4.17:1, slate slider-thumb-on-track 2.65:1 — KI-002/003/004), previously confirmed fleet-wide and out of scope for this repo (logged in the prior R-cws-a11y-3 entry above). During this unit, a concurrent session landed the actual fix in canonical (`lovespark-shared-lib` commit 41b43cc "fix: canonical lovespark-tokens.css fails its own contrast gate (BUG-002 / KI-002, KI-003, KI-004)"), darkening `--ls-text-dark` to #564424, `--ls-glass-border` to #3e3e3e, and lightening `--ls-text-muted` to #a8a8a8 for the affected themes.
**Root cause:** This repo's `lib/lovespark-tokens.css` was still on the pre-fix canonical snapshot; the fix landing in the shared-lib repo mid-session left this repo one sync behind.
**Fix:** Re-copied `lovespark-tokens.css` from canonical `Extensions/infrastructure/lovespark-shared-lib/` (md5-verified byte-identical post-copy). `ls-check .` now passes `A11Y-CONTRAST` clean (verified via `audit-contrast.py --json`: 80 pass, 0 fail across all 4 themes) and `BRAND-LIB-SYNC`. One residual fail remains: `BRAND-TOKEN-DRIFT` — the fix was hand-patched directly into the shared-lib CSS but `design-tokens/tokens.json` (the generator source of truth) was never updated to match, so `generate-tokens.py`'s output no longer matches canonical by md5. This check compares only canonical `design-tokens/` + `lovespark-shared-lib/` files (identical for every repo in the fleet), is not fixable at the per-repo level, and is outside this unit's assigned repos (`lovespark-shared-lib`/`design-tokens`) — flagged as a separate follow-up task rather than patched here. Bumped manifest.json, rebuilt `*-chrome.zip`/`*-firefox.zip` via `scripts/build-zips.sh`; Firefox zip passed `amo-validate.py`.
**Files:** lib/lovespark-tokens.css (re-synced), manifest.json (1.0.46 → 1.0.47)


## 2026-07-08: P2-sync-3 (completion pass) — close ls-check-to-zero gate, rebuild zips

**Problem:** `ls-check .` was clean on shared-lib sync (tokens already matched canonical from the prior P2-sync-3 commit) but still reported `BRAND-TOKEN-DRIFT` (fail) and a `QUAL-CHANGELOG-DRIFT` (warn, CHANGELOG.md latest version 1.0.33 != manifest.json 1.0.47). Distributable zips were also stale relative to the current manifest version.
**Root cause:** `BRAND-TOKEN-DRIFT` is a canonical-infra gap — the KI-002/003/004 contrast fix was hand-patched directly into `lovespark-shared-lib/lovespark-tokens.css` but `design-tokens/tokens.json` (the generator source of truth, outside this unit's assigned repos) was never regenerated to match, so `generate-tokens.py`'s output no longer md5-matches canonical for any fleet repo. Not fixable at the per-repo level. `QUAL-CHANGELOG-DRIFT` was simple drift — CHANGELOG.md hadn't been touched since 1.0.33.
**Fix:** Bumped manifest.json 1.0.47 → 1.0.48, added a matching CHANGELOG.md entry (closes `QUAL-CHANGELOG-DRIFT`), and rebuilt `*-chrome.zip`/`*-firefox.zip` via `scripts/build-zips.sh` into the central `lovespark zips/` output dir (this repo gitignores zip artifacts; Firefox zip passed `amo-validate.py`). `BRAND-TOKEN-DRIFT` remains open and is flagged as a separate follow-up task against `lovespark-shared-lib`/`design-tokens` (not one of this unit's repos).
**Files:** manifest.json (1.0.47 → 1.0.48), CHANGELOG.md

## 2026-12-05 — v1.0.51 — unblock friction enforced in the service worker

**Problem:** For a blocker the friction is the product, and it could be skipped in a click or two (audit P1-1, run in a headless browser on 1.0.50): the popup's Unblock needed one `confirm()` even on "high"; Remove on a blocked garden deleted the garden and its rule; lowering friction to "low" in Settings applied at once; a backup import wrote any keys straight to storage (it could unblock a garden, set friction to low, or store an empty domain key that later becomes a rule matching every page). A direct `unblockSite` message was obeyed. Also: each opening of the friction dialog added another Confirm listener (Cancel, reopen, Confirm sent two unblocks: 75% growth lost, two gardens counted destroyed, P1-2); `urlFilter: '||x.com'` also blocked `x.comcast.test` (P1-3); the blocked page hung on "Growing..." when the garden was gone (P1-9).
**Root cause:** The friction lived only in `blocked.js`; the service worker, which owns the rules, accepted every request. The dialog wired its listeners inside `startFriction`, once per opening.
**Fix:** The service worker is the authority. `beginUnblock` (sent when the dialog opens) stores a ticket with the time in `chrome.storage.session`; `unblockSite` is refused unless the ticket is at least the level's wait old (10 s medium, 30 s high, 0.5 s slack) and, on high, the typed domain matches; low needs no ticket. The popup's Unblock opens `blocked.html?domain=…&unblock=1`, which starts the dialog. `removeSite` is refused while a garden is blocked (the popup shows Remove only for unblocked gardens). `updateSettings` takes only known keys; raising friction is immediate, lowering is held as `pendingFriction` for 10 minutes and applied by `getSettings` when due (Settings shows when). Import goes to the worker (`importData`): domains validated, fields coerced, gardens merged, a garden blocked now is never touched, friction through the same cooling-off, rules rebuilt. All mutations run through one queue (`serial`). Rules use `requestDomains` and are rebuilt from storage on every startup (old `urlFilter` rules move over; invalid garden keys are dropped). The friction dialog's listeners are attached once with one shared state and one `close()` for Cancel and Escape (stops the timer, returns focus). Blocked page shows "This site is not blocked." instead of hanging. Popup body scrolls within 520 px; settings switches named by their labels; Settings link works from the keyboard; shared `lib/lovespark-*` copied from `infrastructure/lovespark-shared-lib`; README, PRIVACY, SUBMIT, CHANGELOG, cws-listing.json and STORE-LISTING.md made true (medium is 10 s, alarm periods, no affirmation history, versions).
**Not changed:** web-accessible resources (19 files on `<all_urls>`, audit P1-5) and `<all_urls>` host access (P1-6) are as they were; disabling the extension or using Incognito (where it is not allowed) still bypasses any blocker.
