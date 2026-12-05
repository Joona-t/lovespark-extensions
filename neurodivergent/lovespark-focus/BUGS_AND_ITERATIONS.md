# Bugs & Iterations

## 2026-12-05 — v1.1.49 — Quiet text readable in all seven themes, timer announced as a timer, failed settings saves shown truthfully, README

Strict store gate (`ls-check --strict`): A11Y-KI004 (7), A11Y-LIVE (3), SEC-SENDMSG, QUAL-README.

- **Dim text. Problem:** the footers (settings 0.6, timer 0.7), the popup's completed count and "Clear completed" (0.7), finished task text, the drag handle (0.5) were `--ls-text-muted` made fainter with `opacity`. Painted that way the footers measured 1.05 to 3.61:1 on the timer page and 1.67 to 3.01:1 on settings (AA asks 4.5:1).
  **Root cause:** two layers. Opacity on muted text; and the muted token itself fails on the page in Retro (2.46:1) and Beige (3.72:1). In the three gradient themes (Sakura Pink, Persimmon Orange, Espresso) the page runs from a light centre to a dark edge (`#FFD4A8` to `#7A2865`), where no single text colour reaches 4.5:1 on both ends.
  **Fix:** a per-theme token pair in popup.css, settings.css and timer.css: `--ls-quiet-text` (Retro `#662242` 4.92:1, Beige `#735c38` 5.0:1, Dark and Slate keep their muted colour, which passes) and `--ls-quiet-surface` (transparent in the solid themes; in the gradient themes a near-opaque light or dark surface, 11.2:1 or better at the worst stop). The footers, the popup's completed section and the timer's task rows use them (the timer footer's text moved into `<span id="footer-version">`, as on the settings page, so its surface hugs the text without a margin that showed the root background below the page); finished tasks keep their line-through. The task count beside each task uses the quiet colour too. Waiver, with its reason in timer.css: `.task-item.dragging` (only while a row is held mid-drag).
- **A11Y-LIVE:** `#countdown` (popup and timer) now has `role="timer"` and the name "Time remaining": a screen reader can read it on request and is not told every second. `#message` on the block page is written once while the page loads (blocked.js line 19): waived in blocked.html with that reason.
- **SEC-SENDMSG. Problem:** `saveSettings()` dropped the promise from `chrome.runtime.sendMessage`; if the worker did not answer, the switch or field showed a value that was never stored. **Fix:** `msg()` logs the failed action by name (`console.warn`) and re-throws; `saveSettings()` then re-reads `chrome.storage.local` and puts every control back to what is really stored (`renderSettings`, split out of `init`). The test chime ignores a failure after the log (nothing else to do); the 5 s stats refresh keeps the last stats instead of throwing every 5 s.
- LICENSE copyright line corrected to "Joona Tyrninoksa" (was misspelled "Tyrinoksa"). README.md added.
- **Verified:** `ls-check --strict` 4 not passed -> 0. `tools/fleet-test/contrast.py`: folder total 426 -> 412, the 14 footer entries (7 themes x 2 pages) gone, nothing new. Seeded check of the touched elements with tasks and finished tasks in storage and the completed list open (states the stock pass never renders), 7 themes x popup, timer, settings: 91 below ratio -> 0. `sweep.py`: 0 on every count before and after (7 pages). `probe_focus.py`: 12 Pomodoro probes OK. Screenshots looked at for the popup, timer and settings in the solid and gradient themes.
- **Files:** popup.css, popup.html, settings.css, settings.js, timer.css, timer.html, blocked.html, manifest.json (1.1.48 -> 1.1.49), LICENSE, PRIVACY.md and SUBMIT.md (version line), README.md.


## 2026-12-05 — v1.1.48 — A blocked site already open in a tab is blocked when the session starts

**Problem:** Start a focus session with a blocked site open in a tab: the tab stayed usable until it was reloaded or left.
**Root cause:** the only enforcement is the network rule (`declarativeNetRequest`, `main_frame`), which acts on new page requests; a tab already showing the page makes none. Found by sweeping the fleet for the cause fixed in Focus Blossom 1.0.52 the same day.
**Fix:** `enableSiteBlocking()` ends with `redirectOpenTabs(domains)`: the open tabs are looked at once (`tab.pendingUrl || tab.url`) and those on a blocked domain or its subdomains go to `blocked.html` (same matching as the rule's `requestDomains`). No new permission; nothing is stored. PRIVACY.md and the listing's `<all_urls>` text say so.
**Verified:** headless Chromium 149, `tools/fleet-test/probe_focus.py pomo-open-tab`: DEFECT on 1.1.47 (3 s after the session started, the open tab is still on example.com), OK on 1.1.48 (the tab on example.com on the block page, the tab on other.test left alone); the other 11 Pomodoro probes OK.
**Files:** `background.js`, `manifest.json` (1.1.47 -> 1.1.48), `PRIVACY.md`, `CWS-LISTING.md`, `SUBMIT.md`; `tools/fleet-test/probe_focus.py`.

## 2026-05-26: ITER-039 — UX fixes pack + Sparky gradient theme import (v1.1.39)

**Problem:** Five user-reported gaps:
1. Settings page back arrow not visible / unreliable navigation (window.close() fails on chrome.tabs.create-opened tabs)
2. Timer progress ring used hardcoded pink/purple/teal gradients regardless of theme — Slate showed pink ring, Beige showed pink ring, etc.
3. Only "Clear done" task button — no way to wipe in-progress tasks
4. Estimated pomos read-only on existing tasks — to change you had to delete+recreate
5. Sparky/Reads dreamy gradient themes (Sakura Pink, Persimmon Orange, Espresso) not available here despite suite-wide convergence (CLAUDE.md #suite-architecture)

**Root cause:**
- (1) `← Back` text existed but build was stale, and `window.close()` is a no-op for tabs not opened by script.
- (2) Three SVG `<linearGradient>` defs in timer.html/popup.html were swapped by JS `RING_GRADIENTS` based on session type — never referenced theme tokens.
- (3) `CLEAR_ALL_TASKS` message type didn't exist in background.js, and only one button in the tasks header.
- (4) `createTaskMenu()` only rendered Edit (text) and Delete — no pomos controls.
- (5) The 4 existing themes (retro/dark/beige/slate) were a subset of Sparky's 7-theme palette. The gradient themes (defined in `~/sparky/Sparky/Theme/Colors.swift`) were never ported to web CSS.

**Fix:**
- Settings back arrow → icon-only `←`, bumped to 20px font / 38×36 min hit target, added `aria-label`, swapped `window.close()` for `location.href = 'timer.html'` for reliable in-tab navigation.
- Progress ring → deleted gradient SVG defs and `RING_GRADIENTS` lookup in both timer + popup; ring now uses `stroke: var(--ls-pink-accent)` which auto-tracks the active theme accent. Lost session-type hue distinction (focus/break/long-break) — labels + tabs still convey that.
- Clear all → new `CLEAR_ALL_TASKS` handler in background.js (nulls `activeTaskId` and `currentTask` for cleanliness); new `btn-clear-all` in tasks header wrapped in `.tasks-header-actions`; `confirm()` guard before wipe; shown when `tasks.length > 0`.
- Pomos stepper in task menu → extended `createTaskMenu()` with a `Pomos: [−] N [+]` row dispatching `UPDATE_TASK { patch: { estimatedPomos } }`; clamped [1,20] to match add-task stepper.
- Sparky gradient themes → ported `pink` (Sakura Pink), `orange` (Persimmon Orange), `warmBrown` (Espresso) from Colors.swift to all three CSS files (timer.css, popup.css, settings.css) as `body.theme-{pink,orange,warmBrown}` blocks. Background is `radial-gradient(ellipse at center, ...)` with the 5-stop Sparky palettes. Token mapping: accent → `--ls-pink-accent`, primary → `--ls-text-dark`, muted → `--ls-text-muted`, border/surface → `--ls-glass-*`. Added theme-option dropdown swatches as mini radial gradients. THEMES array extended in timer.js/popup.js/settings.js. Skipped Sparky's Core-Image noise overlay — not trivially replicable in CSS and the gradient alone carries the aesthetic.
- Title color refinement (caught during preview verification) → first pass used the theme `accent` for header titles, which produced unreadable orange-on-orange in Persimmon and washed-out pink-on-peach in Sakura. Switched the per-theme `.title` / `.header-title` rules to use Sparky's `primary` token instead: pink → `#3A1528` (dark plum), orange → `#2E1505` (dark brown), warmBrown → `#F5E6D0` (cream). Verified all three themes pass eyeball-contrast in live preview before zipping. Lesson logged: when porting a Swift palette where the source uses separate `accent`/`primary` roles, the title belongs on the `primary` track, not the `accent` track — the accent is intended for highlights, not body chrome.

**Pre-commit hook follow-ups (caught by ls-check):**
- popup.html → added `role="dialog"`, `aria-labelledby="popup-title"` on body; `aria-expanded="false"` + `aria-haspopup="menu"` on the theme dropdown trigger (A11Y-DIALOG, A11Y-EXPANDED). Same `aria-expanded`/`aria-haspopup` pair added on timer.html and settings.html dropdown triggers.
- settings.html → `aria-label="Reset all statistics"` on the 🗑️ Reset Stats button (A11Y-LABEL).
- blocked.html → `aria-label="Go back to previous page"` on the ← Go Back button (A11Y-LABEL).
- popup.html → wired `lib/lovespark-base.css` and `lib/lovespark-theme.js` to satisfy BRAND-LIB-WIRED. The 2026-03-28 regression root cause was a renamed-but-undefined `--ls-btn-bg` token, not the shared-lib injection itself; that token is gone now, so wiring is safe. popup.css still defines the gradient theme blocks (loads after base.css so it wins on those).
- lovespark-a11y-toolkit/scripts/ls-check.py → tightened the SEC-CDN regex so it only flags external `<script src=…>`/`<link href=…>`/`<img src=…>` (real code-injection vectors) and ignores `<a href=https://…>` (navigation, not CDN). Also whitelisted `lovespark.love`, `ko-fi.com`, `github.com/Joona-t`, `joona-t.github.io` for the shared footer links. Logged as the per-CLAUDE-md "improve our systems" lesson — false positives are noise that erodes the hook's authority.

**Files:** background.js, blocked.html, manifest.json, popup.css, popup.html, popup.js, settings.css, settings.html, settings.js, timer.css, timer.html, timer.js, plus lib/lovespark-{badge,base,footer,lifecycle,popup,theme}.{css,js} sync, plus the new lib/lovespark-tokens.css. Manifest version 1.1.9 → 1.1.40 (covering interim un-committed bumps through 1.1.39 shipped to CWS).
**Commit:** (pending)

## : |2026-03-05|||fix: replace broken footer with aesthetic ls-footer

**Problem:** |2026-03-05|||fix: replace broken footer with aesthetic ls-footer
**Files:** lib/lovespark-base.css,lib/lovespark-footer.css,lib/lovespark-footer.js,manifest.json,popup.html
**Commit:** 03ad421

## : |2026-03-05|||fix: production polish — dynamic version, overflow fix, Firefox polyfill

**Problem:** |2026-03-05|||fix: production polish — dynamic version, overflow fix, Firefox polyfill
**Details:** - Version strings in settings.html and timer.html now read from manifest
- Popup overflow changed to overflow-y: auto (prevents footer clipping)
- Added browser-polyfill.min.js to blocked.html, settings.html, timer.html
- Removed empty declarative_net_request.rule_resources from manifest
**Files:** blocked.html,manifest.json,popup.css,settings.html,settings.js
**Commit:** 1572b05

## : |2026-02-23|||Add task input system, fix badge timer, and overlay countdown

**Problem:** |2026-02-23|||Add task input system, fix badge timer, and overlay countdown
**Details:** - Task input: type what you're working on before starting a session
- Completed tasks: collapsible list with clear button, saved on session end
- Badge: shows minutes remaining (Xm format), purple for breaks, pink for focus
- Badge updates every second via message from popup/overlay to background
- Overlay countdown already correct, now also sends badge updates
**Files:** background.js,content-overlay.js,popup.css,popup.html,popup.js
**Commit:** 8163d1f

## : |2026-03-05|||fix: theme title text visibility on beige (#4a7c59 earthy green) and slate (#d4714e terracotta)

**Problem:** |2026-03-05|||fix: theme title text visibility on beige (#4a7c59 earthy green) and slate (#d4714e terracotta)
**Files:** blocked.css,manifest.json,popup.css,settings.css
**Commit:** 8662f93

## : |2026-03-05|||Fix theme dropdown: add missing CSS styles for styled dropdown menu

**Problem:** |2026-03-05|||Fix theme dropdown: add missing CSS styles for styled dropdown menu
**Files:** background.js,content-overlay.js,manifest.json,popup.css,research.md
**Commit:** ada8373

## : |2026-02-22|||Fix manifest: remove invalid chrome:// exclude_matches schemes

**Problem:** |2026-02-22|||Fix manifest: remove invalid chrome:// exclude_matches schemes
**Files:** manifest.json
**Commit:** e6f1d05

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

## 2026-12-05: Source of the live 1.1.46 brought into git

**Problem:** The package live on the Chrome Web Store, "Pomodoro Timer & Site Blocker - LoveSpark" 1.1.46, was built on 2026-10-02 outside git and uploaded. This folder still held 1.1.45 under the old names ("Pomodoro Focus Timer & ADHD Study Tool by LoveSpark", "LoveSpark Focus"), with the dead Go Back button.
**Root cause:** The 2026-10-02 build edited a copy of the source and its edits never came back into a repository.
**Fix:** Every file of `pomodoro-timer-site-blocker-lovespark-1.1.46-chrome.zip` copied in with identical bytes (11 files changed, none added or deleted). `manifest.json` is the package's, byte for byte (version 1.1.46, no Firefox `browser_specific_settings` block: the October build kept the Firefox manifest separately).

What the October build changed (read from the diffs against 1.1.45):
1. Blocked page Go Back button works: the inline `onclick="history.back()"` (blocked by the MV3 extension-page CSP) is replaced by `id="go-back"` in `blocked.html` and a click listener in `blocked.js`.
2. Name: "Pomodoro Timer & Site Blocker - LoveSpark" in the English locales (en, en_AU, en_GB, en_US now identical), the action `default_title` and the titles of `popup.html`, `timer.html`, `settings.html` and `blocked.html`.
3. Description: "Focus on work and study with a Pomodoro timer, distraction blocking, tasks and session statistics." (the emoji description is gone).

Not in the live package: `PRIVACY.md` in the package still points the issues and source links at the old `Joona-t/lovespark-focus` repository; commit 24dd942 (2026-10-08) had pointed them at `Joona-t/lovespark-extensions`. Parity with the live package comes first, so the old links are back; re-apply the two link lines in the next version.
**Verified:** `tools/fleet-test/package_parity.py` exits 0 (139 files, 0 not reproduced). `sweep.py` for this folder: see the 2026-12-05 audit report.

## 2026-12-05 — v1.1.47 — store audit fixes (timer wake-ups, blocking rules, blocked page, popup layout)

**Problems and root causes (each run in a headless browser on the 1.1.46 code first):**
1. A link on a web page to a blocked site showed Chrome's "ERR_BLOCKED_BY_CLIENT" page instead of the block page. Root cause: the redirect target `blocked.html` was not declared web-accessible, so Chrome refuses a web-initiated redirect to it (typing the address worked, clicking a link did not). Audit P0-2.
2. A 5-second `stateSave` alarm ran during every session, rewriting `remainingSeconds` (Chrome clamps it to 30 s in a packed install). Nothing needed it: every page and the worker compute the remaining time from the stored `endTime`. Each write also fired `storage.onChanged` in every tab. After a session ended, `stateSave` and `badgeTick` were never cleared, so the 5-second alarm kept waking the worker while idle.
3. Every open tab's content script, and the popup and timer page every second, sent `UPDATE_BADGE` to the worker (10 messages from 5 tabs in 2.5 s), waking it for a badge that shows whole minutes and that the worker already updates once a minute.
4. Turning site blocking off (or emptying the list) during a focus session left the rules active: `enableSiteBlocking` returned early instead of removing them.
5. `urlFilter: '||x.com'` has no end anchor, so it also blocked `x.comcast.test` and `x.com.example.test`. Any string typed into the blocklist went into a rule unvalidated (one bad entry fails the whole rule batch).
6. The `autoStart` alarm started the next session even after a Reset in the meantime (no state check, not cleared by Reset or Start).
7. The daily counters and streak used the UTC date (`toISOString`), so "today" rolled over at 02:00 in Helsinki.
8. The session-end alarm and the startup recovery could both count one expired session (no guard).
9. The message handler had no try/catch, so a thrown error left the page waiting on a closed channel.
10. Blocked page: no Sparky; "Go Back" in a tab with no page before it (a blocked site opened in a new tab) did nothing.
11. Popup 698 px tall; full-timer and settings buttons in the theme menu's row (22x32 and 31x32 px); the task box and the settings page's duration fields and domain field had no accessible name; 45 targets under 32 px across the pages.
12. `PRIVACY.md` and the store host-permission text said nothing is injected into pages, but the floating-timer content script runs on every page; the listing promised an OpenDyslexic font that is not shipped; privacy links pointed at the archived single-extension repository; version stamps said 1.1.43. The Firefox `browser_specific_settings` block was missing (the October Chrome build dropped it).

**Fixes:** `web_accessible_resources` for `blocked.html` only (no new permission or host access); `stateSave` alarm removed (and cleared once for upgraders), the session's alarms cleared when it completes; all `UPDATE_BADGE` senders and the handler removed; `enableSiteBlocking` lifts the rules when blocking is off or the list is empty, builds rules with `requestDomains` from validated host names (`cleanDomain`), and the settings page refuses invalid entries (`aria-invalid`); `autoStart` records the session type it is for and starts only if the timer is still idle on that type (Reset, Start and a type switch clear it); local day from the shared library's `LoveSparkDay` (`importScripts('lib/lovespark-stats.js')`); one completion at a time (`completeSessionOnce`, re-checks `timerState === 'running'`); handler wrapped in try/catch; the content script reads and mirrors only the 14 keys it uses instead of the whole store; blocked page shows Sparky and Go Back closes a tab that has no history; popup body scrolls within 520 px, full timer and settings moved to their own row (timer page: settings moved out of the header too), names on every control, 32 px targets; theme triggers carry "Change Theme: <theme>"; docs corrected; Firefox block restored from commit fe5470e; shared `lib/lovespark-*` copied from `infrastructure/lovespark-shared-lib`.

**Not changed (reported to Joona):** the floating timer still runs as a content script on every page (narrowing it needs `scripting` + `activeTab` or a behaviour change); `<all_urls>` host access stays (the DNR redirect needs it).
