# Audit: dreamy-garden ("Dreamy Garden", 17 users, store v1.0.0, repo 1.0.31)

1. A new-tab-override Snake game (one permission, no network, no remote code) whose canvas loop never stops: it redraws a 500x500 canvas every display frame even when idle, behind a full-viewport animated gradient and animated box-shadow, on every new tab.
2. Real bugs: pressing Space/Enter in the 620 ms after dying starts a new game and then a stale "Oh No" overlay covers it, fast double-turns are dropped (one queued direction per step), `ctx.roundRect` kills the loop on Firefox 109-111 although the manifest allows 109, and the canvas ignores devicePixelRatio (blurry on scaled Windows screens).
3. Fleet gaps: no Sparky mascot anywhere (a 150 KB `mascot.png` ships unused), all 55 locales are the same English text, 1.04 MB of fonts that the new-tab page never loads, and the "Show on New Tab" toggle shows a nap screen instead of restoring Chrome's own new tab.

Evidence rules: `file:line` + quote = proven by reading; speed, memory and on-screen behaviour = `NEEDS-RUN`. "Computed" numbers come from the code's own constants.

## Facts

| Item | Value |
|---|---|
| Version | 1.0.31 (`Games/dreamy-garden/manifest.json:5`), store still 1.0.0 (Feb 2026). `CHANGELOG.md` stops at 1.0.10 (31 versions behind its own manifest); last manifest commit 2026-07-09 |
| Package (my zip: no `*.md`, no `screenshots/`) | 1,267,077 B zip, 1,332,964 B raw, 191 files. `lib/fonts` = 1,037,688 B (78% of raw) |
| permissions | `storage` (manifest.json:7-9). Used: `chrome.storage.local` for `gameOnNewTab` (newtab-gate.js:8,16, popup.js:26,33) and theme (lib/lovespark-theme.js). Note CHANGELOG 1.0.3 says "Removed unused storage permission (Chrome Web Store rejection fix)"; it was re-added when the toggle was built, which is fine but the store listing text should say why |
| `chrome_url_overrides` | `"newtab": "newtab.html"` (manifest.json:10-12): replaces the user's new tab page |
| host_permissions / content_scripts / web_accessible_resources | none |
| CSP | `script-src 'self'; object-src 'self'; font-src 'self'` (manifest.json:27-29) |
| Hosts contacted | none (no `fetch`, no `http` in own JS; footer links `https://lovespark.love/`, `https://ko-fi.com/joonat` on click, `mailto:`) |
| `innerHTML` / `eval` / `new Function` | none in own code; `insertAdjacentHTML` with the constant footer string only (popup.js:49) |
| Shared-lib hashes (`lib/`) | base.css 3c756e4fc8adb1a3455ba34baa0b0854a9e96c2f; theme.js a139cc97429474d774db9c4af5f8a19cbdb9bce7; tokens.css a5246e1b502493503af09f6196d81518031289f1 (identical to the other two audited extensions) |
| Name | "Dreamy Garden 🐛", 15 chars |
| Description | "🌸 A psychedelic fuzzy caterpillar Snake game with cozy dreamy vibes. Your new favorite new tab! 🐛✨", 98 chars (limit 132) |
| Locales | 55 directories; all 55 `messages.json` byte-identical (md5 c87aca7416bc70923b16f39ab1162294) = English in every locale, although CHANGELOG 1.0.6 advertises "i18n localization support (55 languages)" |
| API style | `chrome.*` directly (newtab-gate.js, popup.js); polyfill loaded by popup.html:45 and unused |
| Theme selector | popup: dropdown with header "Change Theme" (popup.html:21-24), correct; list Retro Pink/Dark/Beige/Slate. The new-tab game page does not use the theme at all |
| Mascot | none: `grep -rn mascot` finds no `<img>` in popup.html or newtab.html; `mascot.png` (149,896 B, 400x266) ships unused. Violates the fleet rule "Sparky mascot with alt text" |

## Game loop, canvas, assets, input, storage (requested checks)

**Loop.** game.js:943-987 `gameLoop(ts)` ends with `requestAnimationFrame(gameLoop)` unconditionally; `init()` (game.js:991-997) starts it at page load, in every phase (`idle | playing | paused | dead`). Each frame runs `drawBoard()` (400 grid-dot `arc()` fills, game.js:210-216), particles, the food mushroom with `shadowBlur = 14` (game.js:253), the snake with per-segment halo circles, 9 hair strokes per segment (`drawHairs`, game.js:390-409) and per-link gradients (game.js:537). On the idle title overlay it still does all of this at the display refresh rate (144 fps on a 144 Hz monitor). Hidden tabs are throttled by the browser; a visible new tab is not. NEEDS-RUN: Performance panel on an idle new tab at 60 and 144 Hz, GPU/CPU % over 60 s; expected nonzero continuous CPU/GPU. Fix: stop `requestAnimationFrame` when `phase` is `idle`/`paused`/`dead` after one final draw (restart on input), and skip the snake redraw unless something changed.

**Timing.** Snake steps are time based but quantised to frames: game.js:955-956 `if (gs.phase === 'playing' && ts - gs.lastTick >= effMS) { gs.lastTick = ts; tick(); }` with `MOVE_MS = 140` (game.js:22). Because `lastTick` is set to `ts` (not `+= effMS`), the real step interval is ceil(140 / frame) x frame: 150.0 ms at 60 Hz, 145.8 ms at 144 Hz, 141.7 ms at 240 Hz, 166.7 ms at 30 fps (computed), and 200 ms at 15 fps. The speed power-up (`SPEED_MULTIPLIER = 0.6`, 84 ms) becomes 100 ms at 60 Hz, 90.3 ms at 144 Hz (computed): the boost is 1.5x on a 60 Hz screen and 1.6x on 144 Hz, not the intended 1.67x. Playable everywhere, but speed differs by machine. All visual effects are per-frame, not per-time: `p.x += p.vx; p.life -= p.decay` (game.js:156-158), float texts (game.js:182-183), `Math.sin(frame * 0.1)` pulses (game.js:228, 285, 297, 601), ambient particle spawn `gs.frame % 5` (game.js:151). On 144 Hz these animate 2.4x faster than on 60 Hz. Fix: `lastTick += effMS` (with a cap on catch-up) and scale effects by dt.

**Canvas size and DPR.** `newtab.html:53-58`: `<canvas id="gameCanvas" width="500" height="500">`; `styles.css:213-217`: `#gameCanvas { display:block; width:500px; height:500px; }`. `grep -n "devicePixelRatio\|dpr" game.js` returns nothing: the 500x500 bitmap is upscaled by the browser on Windows at 125-200% scaling (blurry text/emoji/hairs). The canvas is also a fixed 500 CSS px (no responsive sizing, so it overflows small windows). Fix: size the backing store to `500 * dpr`, `ctx.scale(dpr, dpr)`, and CSS-size with `min(500px, 90vmin)`.

**Assets.** No images or audio; all drawn procedurally. Fonts: `newtab.html` loads only `styles.css` (no `lovespark-fonts.css`), the canvas uses `system-ui` (game.js:187, 913-919), so the 1,037,688 B of woff2 serve only the toolbar popup. Mascot unused (above).

**Audio.** None.

**Input latency.** `document.addEventListener('keydown', ...)` (game.js:846-880): direction is read on keydown and applied at the next step; latency is up to one step (150 ms) by design. Bug: `gs.dirLocked = true` after the first accepted key (game.js:878-879) and the check at game.js:872 `if (phase!=='playing' || gs.dirLocked) return;` drop every further direction key until the next step. Two quick turns (Up then Left within 150 ms, a normal U-turn move) lose the second press, so the snake runs on and often dies. Fix: queue up to 2 directions and consume one per step.

**High-score storage.** `loadBest/saveBest` use `localStorage` key `dg_best` (game.js:116-117), not `chrome.storage` (the permission and the toggle use the latter). Extension-origin `localStorage` is cleared by "Clear browsing data: cookies and other site data" (NEEDS-RUN to confirm for `chrome-extension://` origins) and is not synced across the extension's contexts the way `storage.local` is. Use `chrome.storage.local` for `best` too.

## Findings

### P0 (broken or policy risk)
None confirmed. The new-tab override (manifest.json:10-12) is a store-review sensitivity: it must be disclosed in the listing (the description does: "Your new favorite new tab!") and should offer a real way back (see P1-3).

### P1 (user-visible or performance)

**P1-1. Continuous full redraw + repaint-heavy CSS on every new tab (idle CPU/GPU).**
Besides the JS loop above: `.bg-layer-1` animates `background-position` of a `400% 400%` gradient (`styles.css:28-40`, `@keyframes bgShift1` 61-65) and `.bg-layer-2` the same on three radial gradients (42-58), both on the main thread and repainting the whole viewport every frame (`background-position` is not compositor-only). `.canvas-wrap` animates a 3-layer `box-shadow` with 40-90 px blur (`styles.css:196-211`) forever. `backdrop-filter: blur(6px/12px)` is on the header (174) and overlays (227, 350). Twelve text sparkles animate with `transform` (cheap). `prefers-reduced-motion` turns the CSS animations off (styles.css:386-397) but `game.js` never checks it (no `matchMedia` in the file), so the canvas keeps animating. NEEDS-RUN: Chrome Task Manager GPU process and `chrome://gpu` raster stats on an integrated-GPU laptop with the new tab left open for 5 minutes. Fix: pause when idle (above), animate `transform`/`opacity` on a pre-rendered gradient layer instead of `background-position`, drop the animated box-shadow, replace `backdrop-filter` on the overlay with a flat rgba, honour reduced motion in JS.

**P1-2. Dying then pressing Space/Enter starts a game under a stale "Oh No" overlay.**
game.js:810-814 `setTimeout(() => showOverlay('💔 Oh No! 💔', ...), 620);` is never cancelled. In that 620 ms window `phase === 'dead'`, and game.js:849-851 `if ((e.key==='Enter'||e.key===' ') && phase!=='playing' && phase!=='paused') { e.preventDefault(); startGame(); return; }` starts a new run. `startGame()` calls `hideOverlay()` (game.js:818) and the pending timeout then calls `showOverlay` on top of a running game, which does not change `phase`; the snake keeps moving behind the modal overlay, so the player dies again unseen. Space is also the pause key, so players who mash Space at death hit this. Fix: keep the timeout id and `clearTimeout` it in `startGame()`, or ignore start keys until the overlay is visible.

**P1-3. "Show on New Tab" off does not give the user their own new tab back.**
popup.js:30-34 and newtab-gate.js:10-19: with `gameOnNewTab === false` the override page still loads and shows "Game is taking a nap" with a "Wake Up & Play" button; the browser's normal new tab page never returns while the extension is installed. For a one-purpose override that users did not ask for, this is the likely one-star pattern and a store-review sensitivity. Fix options (not tested; whether an extension can navigate its override tab to the browser's own new tab page is unverified): (a) say plainly in the popup and listing that the only way back is disabling/removing the extension, with a one-click "Disable extension" link (`chrome://extensions/?id=...`), or (b) make the override opt-in (open the game from the toolbar only, drop `chrome_url_overrides`). NEEDS-RUN on the store review feedback; decision belongs to Joona (product direction).

**P1-4. Firefox 109-111 (and Chrome < 99) break completely.**
game.js:205 `ctx.roundRect(0, 0, SIZE, SIZE, 18);` is called every frame from `drawBoard()` (also 237, 242, 310, 314, 909, 928, 936). `CanvasRenderingContext2D.roundRect` needs Chrome 99 / Firefox 112 (MDN/BCD, from memory: verify before relying), but the manifest declares `strict_min_version: "109.0"` (manifest.json:33) and no `minimum_chrome_version`. Where it is missing, `drawBoard()` throws before `requestAnimationFrame(gameLoop)` (game.js:986), so the loop dies and the canvas stays blank. Fix: raise `strict_min_version` to 112 and set `minimum_chrome_version` 99, or add a 6-line `roundRect` polyfill.

**P1-5. Dropped quick turns** (game.js:872-879), described above; matters for playability on the first minute.

**P1-6. Blurry on scaled displays** (no DPR handling), described above. NEEDS-RUN: screenshot at 150% Windows scaling.

### P2 (cleanup)

- **P2-1. Mascot and brand missing, 150 KB unused.** Add the Sparky mascot with alt text to the popup (fleet rule) and shrink `mascot.png` to its drawn size (the cursor extension went 150 KB to 24 KB).
- **P2-2. Fonts and lib.** 1,037,688 B of woff2: the popup is the only page using them, and it references Lora and Press Start 2P and DM Mono by name; not referenced anywhere: Playfair 154,516, Rajdhani 46,160, Orbitron 11,768, Comfortaa 166,464, Lexend 296,960, Atkinson 70,800 = 746,668 B. `lib/lovespark-tokens.css` (5,128 B) is not linked by any HTML; `lib/browser-polyfill.min.js` 10,113 B is loaded in popup.html:45 and unused. `icons/icon.svg` ships (source art).
- **P2-3. Locales are English copies.** 55 identical files; CHANGELOG 1.0.6 claims 55-language support. Translate name/description or ship `en` only; game text is English-only (`grep -c i18n *.js` = 0).
- **P2-4. `newtab-gate.js` has no error path**: `const { gameOnNewTab } = await chrome.storage.local.get('gameOnNewTab');` (newtab-gate.js:8) inside an async IIFE without try/catch; if storage rejects the page stays blank with no game and no message. Also the game script is injected after an awaited storage read, delaying first paint of the game on every new tab by one storage round trip (NEEDS-RUN: ms).
- **P2-5. Eat-while-moving-into-tail edge.** `tick()` self-collision loop skips the last segment (`i < snake.length - 1`, game.js:750) even on the step where the snake eats and the tail does not move (game.js:771-787), so moving into the tail cell while eating is allowed and produces overlapping segments. Rare; fix by checking `ate` first.
- **P2-6. `die()` shake uses a forced reflow** (`void canvasWrap.offsetWidth;` game.js:806) once per death; fine, noted only.
- **P2-7. Single large file, no module split;** `game.js` 999 lines with drawing, logic, input and state in one scope; add a small `dt`-based update/draw separation when pause-on-idle is added.
- **P2-8. Docs drift.** CHANGELOG ends at 1.0.10 while the manifest is 1.0.31; README file tree lists `generate_icons.html` (not present) and omits `popup.js`, `newtab-gate.js` and `lib/`. Store listing is 31 versions behind (the repo has never been published past 1.0.0 per the brief), so every fix above needs a release.
- **P2-9. Theme list is Retro Pink/Dark/Beige/Slate** (popup.html:26-29), the set the sibling cursor extension removed; the game page is not themed at all.

## Top 3 upgrades

1. Make the new tab cheap and honest: stop the render loop when idle, replace `background-position`/box-shadow/backdrop-filter animation, honour reduced motion in JS, add DPR scaling; and decide the new-tab policy (opt-in, or an explicit "how to get your tab back").
2. Fix the playability bugs with tests: direction-input queue, cancel the death-overlay timeout, `lastTick += effMS`, dt-based effects, `roundRect` fallback or raised min versions, `best` in `chrome.storage.local`.
3. Bring it to fleet standard and actually publish: Sparky mascot with alt text, single theme mechanism applied to the game page, real locales (or `en` only), drop 750 KB of unused fonts and the unused lib files, update CHANGELOG, and release (the store is at 1.0.0).
