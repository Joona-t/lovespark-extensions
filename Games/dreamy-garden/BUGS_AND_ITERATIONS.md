# Bugs & Iterations

## 2026-12-06: FIX — the run HUD covered blocking tiles; it now lives off the board (v1.0.33)

Review of 85474a4: in Journey 4-2 the "Combo" pill (bottom left) covered the cloud tiles in that corner and the SLOW-MO pill sat on the top-left cloud row. Clouds block, so a player could die on a tile they could not see; the same held for any layout, the Daily generator, crystals, food, power-ups, lily paths, portals and the snail.

- **Root cause.** The power-up, combo and butterfly pills and the event banner were drawn on the 500x500 canvas, whose every pixel is a game cell. The earlier mitigation (near-opaque pills that fade near the head) hid the cells better, not less.
- **Fix at the source.** The HUD moved out of the canvas into a page row under the board (`#run-hud`: power-up chips left, combo meter and butterfly timer right) plus an event line (`#run-event`). Nothing is drawn over the board but the short "+10" texts, so no layout, seed or spawner needs a reserved zone. With 4+ power-ups the chips show icons only, so the row always fits 500 px. The row is `aria-hidden`; its events are still announced in the polite live region. Values are written to the DOM only when they change.
- **Check that fails on the defect.** `probe_games.py dreamy-hud`: for all 12 Journey stages and 3 Daily seeds, with all six power-ups, a combo, the butterfly and a banner on, it spies on the canvas (`roundRect` pills, `fillText` HUD words) and checks the page HUD lies outside the canvas. On 85474a4: DEFECT, 15/15 boards, worst stage 2-3 (the probe's "journey 6"), 9 distinct pills covering 38 gameplay cells. After: OK 15/15.

**Verified:** `probe_games.py dreamy` 12 OK; `ls-check --strict` 0 fail; 34 screenshots plus the worst HUD case (6 power-ups + combo + butterfly + event) at 1280x800 and 1024x768, layout check 0 issues, looked at.
**Files:** game.js, newtab.html, styles.css, README.md, CHANGELOG.md; tools/fleet-test/probe_games.py.

## 2026-12-06: ITER — Dreamy Garden v2: modes, biomes, combos, garden, butterfly, shop and journal (v1.0.33)

Joona: "Can you make it a lot more complex? Like, I feel like it's just so basic right now." Built to `DESIGN-v2.md`, every section.

- **Modes.** Journey (12 hand-made 20x20 layouts in `levels.js`, goals 6 to 16 mushrooms, highest unlocked stage saved, start from any unlocked stage), Zen (walls wrap, a self-bite trims the tail behind it), Classic (v1 rules: +1 per mushroom, v1's three power-ups, `dg_best` kept), Daily Dream (mulberry32 seeded by the local date: biome, mirrored obstacles, goal 100-300, best per day).
- **Biomes.** Meadow snail (bump = -2 segments, it crawls off), Moonlit Pond lily pads drifting along water rows (block), Crystal Cave crystals sprouting away from the head and its next 4 cells (12 s), Starlight Clouds portal pairs (each portal's four neighbours kept open in every layout, checked by script).
- **Scoring.** 10 × combo (x1-x5 on a 4 s window, meter on the board), golden 50 (8%, 6 s), moon -3 segments 5 pts (length > 12), berry trail +40 within 8 s. Magnet, Slow-mo, Bloom power-ups.
- **Garden and butterfly.** A flower blooms (2 s) on every mushroom eaten; Journey keeps them for the stage, other modes fade them after 25 s. Cocoon 0.7 s then butterfly 8 s at length 20/40/60: flies over everything, walls wrap, points x2, lands only on a clear cell.
- **Between runs.** `meta.js`: `dg_meta` versioned JSON, sanitised field by field (corrupt JSON and wrong types fall back to defaults; checked). Petals = floor(score/10) + flowers, banked at death, stage clear, End run and `pagehide`. Garden Shop (6 skins), Dream Journal (15 achievements), unlocks announced in a polite live region and a banner on the board.
- **UI.** Overlay screens (start with mode grid, pause with End run, game over, stage clear, journey complete) and three panels (shop, journal, stage select) that take focus, trap Tab, close on Escape and return focus. Status strip under the board (mode, goal, petals). Swipe on the canvas. A two-deep turn queue replaces v1's one-turn lock (P1-5 from the store audit).
- **Fixed on the way.** Power-up timers ran on wall time, so a pause drained them: all timers now run on `gs.clock`, play time from rAF timestamps. Interpolation streak across the board fixed for every segment after a wrap or portal (v1 fixed only the head). Hidden overlay buttons stayed in the tab order (`visibility: hidden` after the fade). `#score` keeps v1's `aria-live="polite"` (ls-check A11Y-LIVE failed when it was removed); events go to a separate polite region. Footer (3.69:1) and score labels raised to AA (5.97:1 and 9.21:1 against the lightest sampled page pixel); panels made opaque after a screenshot showed the start screen's text through the journal.

**Verified:** `probe_games.py dreamy`: 11 OK (4 v1 probes + 7 new: modes, zen-trim, journey-clear + reload, combo, butterfly, meta persist, panels). The 7 new probes report DEFECT on v1.0.32 (`git archive HEAD`). A scripted mechanics pass (20 checks: portal, snail, lily, crystal, stone, butterfly over stone, golden, golden expiry, moon, berries, magnet, slow-mo, bloom, walls, Classic scoring, x5 combo, daily seed, sanitising) matched the design; a 7-mode random-play fuzz raised 0 page errors. Screenshots of 17 screens at 1280x800 and 1024x768 looked at one by one, with a DOM layout check (overlap, clipping, 8 px gaps, 32 px targets, page scroll) that was shown to fail on injected defects: 0 issues on all 34. `ls-check --strict` 0 fail.
**Not done:** the CSS background-position/box-shadow animations (P1-1 CSS part), DPR (P1-6), `roundRect` on Firefox 109-111 (P1-4; README now states Firefox 112+ and Chrome 99+, the manifest's `strict_min_version` is unchanged), fonts and locales (P2). Daily Dream obstacles are seeded; food, crystals and power-ups are random per run.
**Files:** game.js, levels.js (new), meta.js (new), newtab.html, newtab-gate.js, styles.css, package-include.txt (new), DESIGN-v2.md (new), manifest.json, CHANGELOG.md, README.md; tools/fleet-test/probe_games.py.

## 2026-12-05: FIX — render loop rests when idle and hidden, reduced motion on the canvas, stale death overlay, Sparky (v1.0.32)

Store audit of December 2026 (`docs/store-audit-2026-12/findings/dreamy-garden.md`).

- **Loop never stopped.** Root cause: `gameLoop` ended with an unconditional `requestAnimationFrame(gameLoop)`, started at page load, so every idle new tab redrew the 500x500 board (400 dots, glows, hair strokes) at the display's refresh rate, and ambient sparkles were spawned on every screen. Fix: `requestFrame()`/`wantsAnotherFrame()`: frames run only during a run or while death sparkles and "+1" texts fade; ambient sparkles only spawn during a run; input, the button and becoming visible request one frame.
- **Hidden tab.** A hidden tab now pauses a run (the Paused overlay) and cancels the frame loop.
- **Reduced motion.** `game.js` never checked `prefers-reduced-motion`. Now ambient and death sparkles are off and mushroom pulses hold still (the power-up's end-of-life blink too, so it stays visible); the snake still moves.
- **P1-2 stale "Oh No".** The 620 ms death-overlay timer is kept and cancelled by `startGame()`, so a quick Space/Enter restart is no longer covered by the old overlay.
- **Mascot.** Sparky with alt text on the popup header (mascot and title left, theme menu right), the new-tab header and the "taking a nap" screen. Popup is 320 px wide (was 240), the "Show on New Tab" switch is 52x32 with an accessible name, the theme trigger is 32 px tall. Shared lib synced to 75c7ca1.

**Verified:** `tools/fleet-test/probe_games.py` dreamy-idle, dreamy-hidden, dreamy-motion, dreamy-overlay: DEFECT on 1.0.31 (`git archive HEAD`), OK on 1.0.32; `sweep.py` before and after; `ls-check` 0 fail.
**Not done:** CSS background-position/box-shadow animations (P1-1 CSS part), dropped quick turns (P1-5), DPR (P1-6), `roundRect` on Firefox 109-111 (P1-4), the new-tab policy (P1-3, Joona's call), fonts and locales (P2).
**Files:** game.js, newtab.html, styles.css, popup.html, popup.css, manifest.json, CHANGELOG.md, lib/lovespark-*.


## : |2026-03-05|||fix: theme title text visibility on beige (#4a7c59 earthy green) and slate (#d4714e terracotta)

**Problem:** |2026-03-05|||fix: theme title text visibility on beige (#4a7c59 earthy green) and slate (#d4714e terracotta)
**Files:** manifest.json
**Commit:** abf5bdc

## : |2026-03-05|||Fix theme dropdown: add missing CSS styles for styled dropdown menu

**Problem:** |2026-03-05|||Fix theme dropdown: add missing CSS styles for styled dropdown menu
**Files:** manifest.json,popup.css
**Commit:** d58439b

## : |2026-03-05|||fix: replace broken footer with aesthetic ls-footer

**Problem:** |2026-03-05|||fix: replace broken footer with aesthetic ls-footer
**Files:** lib/lovespark-base.css,lib/lovespark-footer.css,lib/lovespark-footer.js,manifest.json,popup.html
**Commit:** de48c6c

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

---

## 2026-07-09: Remove duplicate lovespark-tokens.css load from `popup.html` (fleet 2026-03-28 regression)

**Problem:** `popup.html` carried a direct reference to `lovespark-tokens.css` even though
`lovespark-base.css` (loaded by the same page) already `@import`s it — the token sheet
loaded twice. This is the fleet-wide 2026-03-28 injection regression; `guard-fleet-sync.sh`
Gate 4 blocks all fleet shared-lib syncs while any such reference exists in extension HTML.

**Fix:** Removed the redundant `<link>` (a one-line deletion; no other markup touched). Also refreshed `lib/lovespark-tokens.css` to the canonical
deterministic-header build (token values byte-identical to the 80/80-audited canonical;
shared-lib ITER-003 / lovespark-shared-lib@7690133) and bumped the manifest patch version.

**Verification:** zero `lovespark-tokens.css` references remain in this extension's HTML;
`origin/main`'s `lib/lovespark-base.css` confirmed to `@import url('lovespark-tokens.css')`,
so removal is cascade-neutral — zero visual change. Fleet guard Gate 4 green on the live
tree 2026-07-09; `ls-check` samples (lovespark-breathe 41 pass / 0 fail,
lovespark-task-anchor 42 pass / 0 fail) after the fleet-wide sync.
