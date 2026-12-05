# Audit: lovespark-flappy-waifu ("Flappy Waifu", 20 users)

1. A clean, single-permission game (no network, no content scripts) whose loop is frame-rate independent in distance but not exact; it is playable at 144 Hz and slows to about half speed below 30 fps rather than breaking.
2. The real problems are a 2.7 MB BGM that decodes to about 43 MB of PCM and keeps playing in a hidden tab, per-frame `shadowBlur` and gradients on a 1024x1024 sprite, and three game-logic bugs (daily "Gold medal" challenge can never complete, streak hearts are paid every run, day boundary is UTC).
3. Fleet gaps: popup/game/settings use three different theme mechanisms (settings has a dark-mode cycling button), five dead shared-lib files and ~0.7 MB of unused fonts ship, and game strings are English-only.

Evidence rules: `file:line` + quote = proven by reading; speed, memory and behaviour that needs a browser = `NEEDS-RUN`. Numbers marked "computed" were produced offline from the code's own formulas.

## Facts

| Item | Value |
|---|---|
| Version | 1.0.41 (`Games/lovespark-flappy-waifu/manifest.json:5`); store version not checked |
| Package (my zip: no `*.md`, no `generate_icons.py`) | 4,484,634 B zip, 4,623,534 B raw, 194 files. Audio 2,717,205 + 26,001 + 26,001 B = 59% of it; `sprite.png` 456,301 B; `mascot.png` 149,896 B |
| permissions | `storage` only (manifest.json:22-24). Used: `chrome.storage.local` in game.js, popup.js, settings.js. `chrome.tabs.create` (popup.js:98, settings.js:103) needs no permission |
| host_permissions / content_scripts / web_accessible_resources | none |
| CSP | `script-src 'self'; object-src 'self'; font-src 'self'` (manifest.json:25-27) |
| Hosts contacted | none. Network calls are 3 `fetch()` of bundled files (game.js:260, 269, 310); footer opens `https://lovespark.love/` and `https://ko-fi.com/joonat` on click |
| `innerHTML` / `eval` / `new Function` | none in own code (`grep`); `insertAdjacentHTML` only with constant footer string (popup.js:164) |
| Shared-lib hashes (`lib/`) | base.css 3c756e4fc8adb1a3455ba34baa0b0854a9e96c2f; theme.js a139cc97429474d774db9c4af5f8a19cbdb9bce7; tokens.css a5246e1b502493503af09f6196d81518031289f1 (same as the other two audited extensions) |
| Name | "Flappy Waifu 💖", 14 chars |
| Description | "Kawaii neon Flappy Bird with anime bunny girl, progressive difficulty, combo streaks, and medals. Free, no ads, open source.", 124 chars (limit 132) |
| Locales | 54 directories, 52 distinct `messages.json` (two identical pairs); real translations for name/description only. `grep -c i18n *.js` = 0, so all game/popup strings are hard-coded English |
| API style | `chrome.*` directly; `lib/browser-polyfill.min.js` (10,113 B) is shipped but no HTML loads it |
| Theme selector | popup and game: dropdown with header "Change Theme" (popup.html:25, game.html:22), correct. Settings page: a cycling dark/light toggle button `btnDarkMode` (settings.html:18, settings.js:9-16), violates the fleet rule and uses a different storage key (`darkMode`) than popup/game (`theme`) |
| Mascot | popup.html:14 and settings.html:13 `alt="Sparky — LoveSpark mascot"`; game page has no mascot. Drawn at 42 px (popup.css:42) from a 400x266, 149,896 B PNG |

## Game loop, canvas, assets, audio, input, storage (the requested checks)

**Loop timing: delta-time, clamped.** game.js:1608-1617:
```
let dt = ts - lastTime; ... dt = Math.min(dt, MAX_DT); update(dt); draw();
```
with `FRAME_MS = 16.667`, `MAX_DT = 33` (game.js:54-55) and every motion multiplied by `t = dt / FRAME_MS` (game.js:1196). So distance per second is independent of refresh rate: 144 Hz is not too fast. Remaining dependence, computed from `v += GRAVITY*t; y += v*t` (game.js:1245-1247) with `JUMP_FORCE = -7.8`, `GRAVITY = 0.32`: jump apex is 91.2 px at 60 Hz, 93.4 px at 144 Hz (+2.5%), 94.1 px at 240 Hz, 87.4 px at 30 fps or lower (-4%). Below 30 fps, `MAX_DT` makes the whole game run in slow motion: 66% speed at 20 fps, about 50% at 15 fps (computed). Not unplayable, but not a fixed timestep: results differ slightly by machine. NEEDS-RUN: confirm on a 144 Hz display and with CPU throttling 6x in DevTools.

**Canvas size and DPR.** game.js:97-100: `dpr = Math.min(window.devicePixelRatio || 1, 2); canvas.width = 480 * dpr; canvas.height = 640 * dpr; ctx.scale(dpr, dpr);` read once at load. CSS fits it to `#canvas-container {width:480px; max-width:100%; aspect-ratio:3/4}` (game.css:149-158, 160-165). Fine on first load; not re-evaluated if the window moves between monitors or the browser zoom changes (blur). The game is 480 CSS px wide even on a 4K monitor (small, not wrong).

**Asset loading.** `sprite.png` is 1024x1024 (456,301 B) drawn at about 76x109 px (game.js:1495 `ctx.drawImage(playerImg, -w * 0.95, -h * 1.05, w * 1.9, h * 2.1)`), i.e. downscaled 13x every frame, once for the player and up to 5 more times for trail ghosts (game.js:986, 5 `TRAIL_SIZE`). Decoded it is 4 MB. Fix: ship a 256x256 (or 2x of the drawn size) sprite; pre-scale once into an offscreen canvas. Audio: three `fetch()` + `decodeAudioData` run on the first user gesture (game.js:248-256, 258-274, 308-318).

**Audio.** BGM is 123.19 s, 44.1 kHz stereo MP3 (afinfo). `decodeAudioData` expands it to float32: 123.19 s x 44,100 x 2 ch x 4 B = about 43.5 MB resident for the life of the tab (game.js:310-316). Fix: stream it through an `<audio loop>` element + `createMediaElementSource`, or re-encode as a 20-30 s loop. `milestone.mp3` and `uwu.mp3` are the same file (md5 87de60628a01441704a74c576abe69e6, 26,001 B each); keep one. NEEDS-RUN: Chrome Task Manager memory of the game tab before/after first click.

**Input latency.** Desktop flap is bound to `click` on the canvas (game.js:1842 `canvas.addEventListener('click', handleInput)`), which fires on mouse-up; keyboard uses `keydown` (good, game.js:1844-1850); touch uses `touchstart` with `preventDefault` (game.js:1852-1855, good). Use `pointerdown` for mouse/pen to save the press duration (typically 50-100 ms). NEEDS-RUN: measure keydown/pointerdown to first rendered frame with the Performance panel.

**High-score storage.** `bestScore` is written inside `saveStats`'s get-then-set (game.js:692-755): `chrome.storage.local.get(STORAGE_KEYS, cb)` then `set(updated)` with a fully rebuilt object. Two open game tabs, or the 120 ms freeze + 200 ms death timer racing the async callback (game.js:1644, 1209, 1237 vs 692), can overwrite each other; `showGameOverOverlay` may print `runHearts = 0` if storage is slow (reads `runHearts` that the callback fills later). Local storage is not quota-limited at this size (about 25 small keys).

## Findings

### P0 (broken or policy risk)
None. One permission, no hosts, no remote code, no network.

### P1 (user-visible or performance)

**P1-1. The "Earn Gold medal or higher" daily challenge can never be completed and shows NaN%.**
game.js:201 `{ type: 'medal', target: 'Gold', desc: 'Earn Gold medal or higher', hearts: 80, ... }`, game.js:775 `else if (c.type === 'medal' && medal && medal.name === c.target) progress = 1;`, game.js:779 `if (progress >= c.target && !dailyChallengeComplete)` where `target` is the string `'Gold'`: `1 >= 'Gold'` is `false`, so the challenge never completes and 80 hearts are never paid. Also `name === 'Gold'` excludes Diamond/Crown/Ultra despite the text "or higher". Display: game.js:1772 `(dailyChallengeProgress / dailyChallenge.target) * 100` and popup.js:144,146 give `NaN` ("NaN%" in the popup). The challenge is only selectable at best score >= 30 (game.js:588-593), i.e. exactly for the players who care. Fix: numeric target (medal threshold 30), compare thresholds, share one challenge table (see P2-2).

**P1-2. Streak hearts are paid on every run of the day, not once.**
game.js:723-729: `if (streak === 3) streakH = ...; ... if (streakH > 0 && newTotalGames > (data.totalGames || 0)) { ... runHearts += streakH; }`. The second condition is always true (`newTotalGames = data.totalGames + 1`, line 696). `streak` is set once per page load (line 677) and stays 3 for the day, so every run at streak 3/7/14/30 adds 25/75/150/300 hearts. Fix: store a `streakRewardDate` and pay once per day. Hearts have no sink in the code (no spend/unlock path found by grep), so this only inflates a displayed number, but the number is a headline stat.

**P1-3. Day boundary and streak use UTC, not the player's day.**
game.js:586 `function getTodayStr() { return new Date().toISOString().slice(0, 10); }`, popup.js:125 same. For users east/west of UTC the "day" flips at a odd local hour, so the daily challenge and streak reset mid-evening or morning, and a player can lose a streak despite playing every local day. Fix: build `YYYY-MM-DD` from local `getFullYear/getMonth/getDate`.

**P1-4. BGM keeps playing in a hidden tab while the game is frozen.**
game.js:1857-1866: the `visibilitychange` handler cancels `requestAnimationFrame` but never touches `audioCtx` or `bgmSource`. Looping music continues from a background tab. Fix: `audioCtx.suspend()` on hidden, `resume()` on visible; auto-pause the run and show the overlay instead of resuming mid-flight (currently `lastTime` is reset and the bird falls immediately). NEEDS-RUN: confirm audible audio from a hidden tab.

**P1-5. Per-frame canvas cost that scales badly on integrated GPUs.** All NEEDS-RUN (DevTools Performance, frame time on the target PC with 6x CPU throttle and GPU raster on/off):
- `drawPipe` (game.js:1434-1478) creates a `createLinearGradient` plus 5 colour stops per pipe per frame and sets `ctx.shadowBlur` 6-12 before filling both pipe halves (lines 1455-1464). `shadowBlur` is one of the slowest canvas 2D features, especially with software rasterisation.
- `drawPlayer` sets `shadowBlur = 28 + ... ` (about 28-43, game.js:1491-1493) and draws a 1024x1024 image scaled down, plus trail ghosts (game.js:971-990, each with `save/translate/rotate/drawImage`).
- `drawZoneVignette` creates a radial gradient every frame (game.js:1040) when combo >= 8; floating texts set `shadowBlur = 8` with font parsing per item (game.js:1532-1544).
- Per-frame allocations: `particles.filter` (1182), `floatingTexts.filter` (1191), `state.pipes.filter` (1378), `Object.entries(CLOUD_CONF)` only at reset. Small, but avoidable GC.
Fix: cache pipe gradients per pipe (or draw pipes from a pre-rendered tile), pre-render the player with its glow into an offscreen canvas once, keep one gradient per vignette, add a "Low graphics" switch (no shadows, no trail) defaulted by `prefers-reduced-motion`/`deviceMemory`.

**P1-6. No high-DPI adaptation after load; no pause on blur.** See DPR above (game.js:97 read once). Also `window` blur does not pause; alt-tab on a visible window keeps the game running.

### P2 (cleanup)

- **P2-1. Dead code and stubs.** `startPulse/stopPulse/updatePulseTempo/updateAudioLayers/updateTensionAudio/stopTensionAudio` are empty functions still called 12 times (game.js:1049-1056, "Background music removed — stubs keep update calls from crashing", while BGM now exists). `updateDailyChallenge` assigns `progress` twice for `games` and `pipes` (game.js:770-771 then 776-777) and reads `data._dcStartGames`, a key nothing writes (game.js:770). Hearts (`hearts`, `heartsLifetime`) and the streak-shield counter have no spending or unlock feature anywhere in the code.
- **P2-2. Four copies of game data.** `MEDALS` (game.js:60 and settings.js:18), `MASTERY_TIERS` (game.js:205, popup.js:47, settings.js:27), `CHALLENGE_POOL` (game.js:191, popup.js:58), `hashDate` and `pickDailyChallenge` (game.js:580-596, popup.js:73-92). The medal bug above exists in two copies. Extract `shared-data.js`.
- **P2-3. Three theme implementations.** Game inline (game.js:3-50), popup inline (popup.js:3-45), and the shared `lib/lovespark-theme.js` which popup.html loads (popup.html:83) but nothing calls (`LoveSparkTheme.init` never invoked). Theme names `Retro Pink/Dark/Beige/Slate` (game.html:23-26) are the set the sibling cursor extension removed; settings has a separate cycling button. Pick one mechanism and one theme list for the fleet.
- **P2-4. Shipped but unused files.** `lib/lovespark-badge.js`, `-lifecycle.js`, `-popup.js`, `-stats.js`, `lib/lovespark-tokens.css`, `lib/browser-polyfill.min.js` (10,113 B): none referenced by any HTML (popup.html loads footer + theme only). `generate_icons.py` (dev script) sits next to the sources; exclude it from the store zip (no `.zipignore` exists in this folder).
- **P2-5. Fonts: 1,037,688 B in `lib/fonts/`.** Families referenced by name in own CSS/JS/HTML: Orbitron, Rajdhani, Press Start 2P, DM Mono, Lora (counts by `grep -l`). Not referenced by name in own sources or in `lib/lovespark-base.css`/`-footer.css`: Playfair 154,516 B, Comfortaa 166,464 B, Lexend 296,960 B, Atkinson 70,800 B = 688,740 B. `game.html` loads `lovespark-fonts.css` (54 `@font-face`) but only canvas text uses Orbitron: confirm `document.fonts.load("bold 28px Orbitron")` runs before first canvas draw (canvas text drawn before the font is ready falls back to monospace). NEEDS-RUN.
- **P2-6. Mascot 149,896 B for a 42 px image.** Resize to about 96 px wide (about 10-25 KB; the cursor extension already did this: 150 KB to 24 KB).
- **P2-7. `viewport ... user-scalable=no`** (game.html:5) blocks zoom; low-vision users cannot enlarge the page. Remove it (the canvas is already responsive).
- **P2-8. First-frame negative `dt`.** `startGame` sets `lastTime = performance.now()` (game.js:1819) but the first `requestAnimationFrame` timestamp can be earlier; `dt` may be a few ms negative on frame 1 (game.js:1610-1613, `Math.min` does not clamp below). Clamp with `Math.max(0, ...)`.
- **P2-9. Locales.** Strings in game.js (speech, medals, overlay) are English only; 54 locale folders translate only the store name/description. Either i18n the UI or say so.
- **P2-10. `chrome.storage.local.set` without error handling** throughout (game.js:34, 401, 680, 755). Add `lastError` checks; add `chrome.storage.onChanged` guard for `theme` too (only bgm keys are observed, game.js:1885-1895).
- **P2-11. Volume slider writes storage on every `input` event** (settings.js:142-145), each write fires `onChanged` in the open game tab. Debounce to `change`.

## Top 3 upgrades

1. Fix the three economy/logic bugs together (medal challenge, per-run streak hearts, UTC day) with one shared data module used by game, popup and settings, and add a test for each.
2. Cut the memory and GPU cost: stream the BGM (saves about 43 MB resident), shrink `sprite.png` to the drawn size, cache gradients and pre-render the glowing player, add a Low-graphics setting; suspend audio and auto-pause on hidden/blur. Add a fixed-timestep accumulator (1/120 s steps) so physics stop depending on frame rate.
3. Align with the fleet: one theme mechanism (dropdown labelled "Change Theme", also on the settings page), delete the five dead lib files and ~690 KB of unused fonts, shrink the mascot, drop `user-scalable=no`, and add `pointerdown` input.
