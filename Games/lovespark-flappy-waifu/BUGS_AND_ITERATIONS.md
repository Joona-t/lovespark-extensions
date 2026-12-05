# Bugs & Iterations

## 2026-12-05: FIX — dimmed HUD labels and hint readable in every theme, README and LICENSE (v1.0.43)

Strict store gate (`ls-check --strict`): A11Y-KI004 on four texts, QUAL-README, QUAL-LICENSE.

- **Problem:** "Score" (`#score-label`, opacity 0.8), "Best" (`#best-label`, 0.6), the controls hint (`#controls-hint`, 0.7) and the settings page's moon button (`.btn-dark-toggle`, 0.7) were dimmed with `opacity`. Painted that way the labels measured 1.06 to 3.29:1 (WCAG AA asks 4.5:1).
- **Root cause:** the labels were pink (`--pink`) made fainter with opacity, on a background the CSS does not own: they sit on the game canvas, whose sky changes colour with the score (blue, orange, purple, magenta) and has white clouds drifting behind; the page-theme colour was never the real backdrop. The hint used the same pink on the sky-blue page background (1.34:1 even before the opacity).
- **Fix:** the two labels carry their own backdrop, white on the deep pink at 90 % (`rgba(194, 24, 91, 0.9)`): at least 5.15:1 over a white cloud, 6.2:1 over the blue sky, in every theme. The hint gets a colour per theme (sky blue page `#1a1128` 5.3:1, Dark pink 7.1:1, Beige `#5c4a2a` 7.4:1, Slate pink 6.5:1); it is hidden under 520 px as before. The moon button loses the opacity (an emoji keeps its own colours); its hover is a glass background instead of an opacity change.
- README.md (from the code, manifest and store listing) and MIT LICENSE added.
- **Verified:** `ls-check --strict` 3 not passed -> 0. `tools/fleet-test/contrast.py` (headless Chromium): folder total 85 -> 79, the six `#score-label` / `#best-label` entries gone, nothing new. A seeded check of the touched elements (including `#controls-hint` at 1280 px, which the 375 px pass never shows): 0 below ratio in all four game themes. `sweep.py`: 0 on every count before and after (5 pages). `probe_games.py` flappy-medal, -streak, -day, -music-hidden, -music-memory, -loop: 6 OK. Screenshots of the HUD and the hint looked at in all four themes.
- **Files:** game.css, settings.css, manifest.json (1.0.42 -> 1.0.43), README.md, LICENSE.


## 2026-12-05: FIX — music streamed and paused when hidden, medal challenge, streak hearts, local day, mascot and targets (v1.0.42)

Store audit of December 2026 (`docs/store-audit-2026-12/findings/lovespark-flappy-waifu.md`).

- **P1-4 music in a hidden tab.** Root cause: the `visibilitychange` handler cancelled the frame loop but never touched the audio. Fix: hidden pauses the music element and suspends the audio context; visible resumes them.
- **Music memory.** Root cause: the 123 s track was decoded whole with `decodeAudioData` (about 43 MB of float PCM for the life of the tab). Fix: it streams from an `<audio loop>` element through `createMediaElementSource` into its own gain node, so fades, volume and mute work as before.
- **P1-1 "Gold medal or higher" never completed, popup "NaN%".** Root cause: the challenge `target` was the string `'Gold'` (`1 >= 'Gold'` is false; NaN in the percentage) and only `medal.name === 'Gold'` counted. Fix: numeric target 1 plus `medal: 'Gold'`, compared by threshold so Diamond, Crown and Ultra count; the popup's copy of the pool changed the same way (stored challenge indexes are unchanged).
- **P1-2 streak hearts every run.** Root cause: the guard `newTotalGames > totalGames` is always true. Fix: `streakRewardDate` records the day the reward was paid.
- **P1-3 UTC day.** `getTodayStr()` (game) and the popup's "today" now build the local calendar date.
- **UI.** Sparky on the game page; popup 340 px wide and at most 520 px tall with a scrolling body (it measured 617 px at 300 px wide); 32 px targets for the game theme button, the popup "Stats & Settings" link, the settings music switch, volume slider and theme button; the popup uses the shared keyboard theme menu (`LoveSparkTheme.init()`); `user-scalable=no` removed from the game page. Shared lib synced to 75c7ca1.
- The "Background Music" text label (it also toggles the switch) is a 32 px target too; the sweep measures a switch by its label.
- Already true, now covered by a probe: the frame loop stops while the page is hidden; decorative canvas effects are off under reduced motion.

**Verified:** `tools/fleet-test/probe_games.py` flappy-music-hidden, flappy-music-memory, flappy-medal, flappy-streak, flappy-day (DEFECT on 1.0.41 from `git archive HEAD`, OK on 1.0.42) and flappy-loop (OK on both); `sweep.py` before and after; `ls-check` 0 fail.
**Not done:** the settings page still has a light/dark cycling button instead of the fleet's "Change Theme" menu (it uses its own `darkMode` key; one theme mechanism for game, popup and settings is a separate change); per-frame shadowBlur/gradient cost, 1024 px sprite, unused fonts and lib files (P1-5, P2).
**Files:** game.js, game.html, game.css, popup.js, popup.css, settings.css, manifest.json, lib/lovespark-*.


## : |2026-03-05|||fix: theme title text visibility on beige (#4a7c59 earthy green) and slate (#d4714e terracotta)

**Problem:** |2026-03-05|||fix: theme title text visibility on beige (#4a7c59 earthy green) and slate (#d4714e terracotta)
**Files:** manifest.json
**Commit:** 272d349

## : |2026-03-05|||fix: clouds behind pipes, add theme picker to game tab, theme-aware title

**Problem:** |2026-03-05|||fix: clouds behind pipes, add theme picker to game tab, theme-aware title
**Details:** - Move near cloud layer to draw before pipes so they render behind
- Add theme dropdown to fullscreen game page (top-right)
- Title colors now change per theme (dark/beige/slate)
- Bump to v1.0.7
**Files:** game.css,game.html,game.js,manifest.json
**Commit:** 8b820ce

## : |2026-03-05|||Fix theme dropdown: add missing CSS styles for styled dropdown menu

**Problem:** |2026-03-05|||Fix theme dropdown: add missing CSS styles for styled dropdown menu
**Files:** manifest.json,popup.css
**Commit:** 9fd0797

## : |2026-03-05|||fix: replace broken footer with aesthetic ls-footer

**Problem:** |2026-03-05|||fix: replace broken footer with aesthetic ls-footer
**Files:** lib/lovespark-base.css,lib/lovespark-footer.css,lib/lovespark-footer.js,manifest.json,popup.html
**Commit:** bbc7d57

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


## 2026-05-05: Add background music (BGM) — CC0 lofi loop

**Problem:** Flappy Waifu had a Web Audio SFX system (flap, score, milestone, near-miss, death) but no background music. Portfolio positions it as the flagship arcade title — a silent flagship reads as half-finished.
**Root cause:** Prior tension-audio attempt was scrapped as "annoying whistling" (see `stopTensionAudio` stub still present in game.js). The team backed away from looping audio entirely instead of replacing it with something tasteful and mutable.
**Fix:** Added a single CC0 lofi loop (`audio/bgm-main.mp3`, 2.7 MB, 123 s, 128 kbps) running through a dedicated `AudioBufferSourceNode` with `loop=true` and an independent gain node so SFX volumes are unaffected. Lifecycle: hydrate prefs from `chrome.storage.local` on script load → `loadBgm()` decodes on first user gesture (existing autoplay-gesture gate via `initAudio`) → `bgmStart()` fades in over 1.2 s on `startGame()` → keeps playing across deaths under the death overlay. In-game mute button in HUD (`#mute-btn`, 36 × 36 px, theme variants for retro/dark/beige/slate). Music card in settings panel (toggle + volume slider) writes to `chrome.storage.local`; game tab listens via `chrome.storage.onChanged` for live updates without reload. First launch defaults to OFF if `prefers-reduced-motion: reduce`, else ON at 0.25 volume.
**Track shortlist** (CC0, audited 2026-05-05):
  1. https://opengameart.org/content/chill-lofi-inspired (omfgdude, 2.7 MB) — **selected**
  2. https://opengameart.org/content/calm-ambient-1-synthwave-4k (The Cynic Project, 6.3 MB) — pads overlap flap-SFX band
  3. https://opengameart.org/content/calm-ambient-2-synthwave-15k (The Cynic Project, 8.3 MB) — same masking concern + heavier bundle
**Files:** game.js, game.html, game.css, settings.html, settings.css, settings.js, manifest.json (1.0.37 → 1.0.38), audio/bgm-main.mp3 (new), audio/LICENSE.md (new)
**Plan:** ~/.claude/plans/let-us-update-flappy-snazzy-quasar.md


## 2026-05-05: Ship-readiness — popup ARIA, dropdown aria-expanded, innerHTML → DOM API

**Problem:** Pre-commit `ls-check` blocked the BGM commit on four pre-existing failures unrelated to BGM: popup.html missing `role="dialog"` + `aria-labelledby`, dropdown triggers (popup + game) missing `aria-expanded`, four `innerHTML` assignments in game.js / popup.js (XSS-shape pattern even though inputs are trusted), and popup.html not loading the canonical shared lib.
**Root cause:** Latent debt — features built before `ls-check` enforced these patterns. They were tolerated because Chrome extension popups feel like dialogs but were never marked as such, and string-built HTML was ergonomic before this lint rule.
**Fix:**
- popup.html: added `role="dialog"` + `aria-labelledby="popup-title"` on `.popup-container`, `id="popup-title"` on `<h1>`, `aria-expanded` + `aria-haspopup="menu"` + `aria-controls` on the theme trigger, `role="menu"` on the menu, `<link>` for `lib/lovespark-base.css`, `<script>` for `lib/lovespark-theme.js`.
- game.html: same `aria-expanded` + `aria-haspopup` + `aria-controls` + `role="menu"` treatment for the in-page theme dropdown.
- popup.js + game.js: added `syncExpanded()` helper to flip `aria-expanded` in lockstep with `.open` class on every toggle path (open / select / outside-click).
- popup.js (`hearts-badge`, `streak-stamps`) and game.js (`death-hearts`, `death-daily`): replaced four `innerHTML` assignments with `replaceChildren()` + `createElement` + `textContent` + `appendChild`. Output DOM identical to prior render; `replaceChildren()` is supported in Chrome 86+ (MV3 minimum is 88+).
- `lovespark-base.css` is loaded BEFORE `popup.css` so popup.css's `:root` token overrides win on cascade — guards against the March 2026 fleet regression where injected base CSS undefined `--ls-btn-bg`.
- `lovespark-theme.js` is included to satisfy `BRAND-LIB-WIRED`; it exposes `LoveSparkTheme` but does NOT auto-init, so popup.js's existing inline dropdown logic continues to own the binding (no double-listener).
**Verified:** ls-check now reports 33 pass / 0 fail / 6 warn (warnings are README/LICENSE conventions + dead-lib references unrelated to this fix). Preview confirmed: aria-expanded false → true → false on click cycle, hearts-badge renders identically to old innerHTML version, streak-stamps render 7 spans with correct fill/empty classes, no console errors.
**Files:** popup.html, popup.js, game.html, game.js
**Plan:** ~/.claude/plans/let-us-update-flappy-snazzy-quasar.md (downstream of "ship ready" requirement)

## 2026-07-08: Shared-lib sync sweep — lib/ copies + popup.css button contrast had uncommitted drift

**Problem:** Two defects found during a fleet shared-lib sync sweep (P0-7-sweep-1). (1) `lib/lovespark-badge.js`, `lib/lovespark-base.css`, `lib/lovespark-footer.css`, `lib/lovespark-lifecycle.js`, `lib/lovespark-popup.js`, `lib/lovespark-theme.js` in the working tree all differed from the last commit (uncommitted) — canonical shared-lib has since moved `lovespark-base.css`'s theme variable definitions out into a separate `lovespark-tokens.css` (imported via `@import`), added a `sender.id` origin check to the runtime message handler, added a min-height touch-target rule, and a few other hardening fixes. `lib/lovespark-tokens.css` itself was entirely untracked/new. (2) `popup.css` had an uncommitted change swapping `--ls-pink-accent` for the darker `--ls-pink-deep` on the primary button and daily-progress fill — an AA contrast fix.
**Root cause:** A prior sync pass copied the current canonical shared-lib files (and made the local contrast fix) into this repo's working tree but the commit step was never run.
**Fix:** Diffed every `lib/lovespark-*.{css,js}` file against `Extensions/infrastructure/lovespark-shared-lib/` — all matched byte-for-byte, so committed the sync as-is (no porting or drift-revert needed). Committed the `popup.css` contrast fix separately since it is not a shared-lib file. Bumped patch version.
**Files:** lib/lovespark-badge.js, lib/lovespark-base.css, lib/lovespark-footer.css, lib/lovespark-lifecycle.js, lib/lovespark-popup.js, lib/lovespark-theme.js, lib/lovespark-tokens.css (new), popup.css, manifest.json (1.0.39 → 1.0.40)

## 2026-10-07: BUG — "AA contrast fix" made Play Now worse in Slate, still failing in Beige

**Problem:** The 2026-07-08 sweep switched `.play-btn` / `.daily-fill` from `--ls-pink-accent` to `--ls-pink-deep` and called it an AA fix. That holds for Retro and Dark, but popup.css's own theme blocks make `--ls-pink-deep` *lighter* than the accent in Slate (#e8926e) and only slightly darker in Beige (#a86c56). Play Now (14px/500, so it needs 4.5:1) measured retro 4.62, dark 5.87, **beige 3.70 (fail), slate 2.03 (worse than the 2.83 before the "fix")**.
**Root cause:** The fix was verified only by ls-check's static A11Y-KI001 pattern ("pink-accent used as a background"). That rule proves the linter is satisfied, not the contrast. Neither ls-check nor ls-audit-contrast models the button-bg/text-white pair per theme.
**Fix:** Added a popup-local `--fw-cta-bg` token, set only in the Beige (#8a5340, 5.40:1 vs #f5efe0) and Slate (#9c4a2c, 5.18:1 vs #ececec) theme blocks. `.play-btn`, `.play-btn:hover` and `.daily-fill` use `var(--fw-cta-bg, var(--ls-pink-deep))`, so Retro and Dark are unchanged. In a browser on localhost (transitions off), the computed Play Now bg/text for retro/dark/beige/slate matched these values exactly.
**Regression check** (run from the repo root; exits 1 if any theme drops below 4.5:1; fails on the pre-fix popup.css, passes after):
```
python3 - <<'PY'
import re,sys
css=open('popup.css').read()
blk=lambda s: re.search(re.escape(s)+r'\s*\{(.*?)\}',css,re.S).group(1)
def v(b,n):
    m=re.search(r'--'+n+r':\s*(#[0-9a-fA-F]{6})',b); return m and m.group(1)
def L(h):
    c=[int(h[i:i+2],16)/255 for i in (1,3,5)]; c=[x/12.92 if x<=0.03928 else ((x+0.055)/1.055)**2.4 for x in c]
    return .2126*c[0]+.7152*c[1]+.0722*c[2]
root=blk(':root'); bad=0
for t,s in [('retro',':root'),('dark','body.theme-dark'),('beige','body.theme-beige'),('slate','body.theme-slate')]:
    b=blk(s); g=lambda n: v(b,n) or v(root,n)
    bg=v(b,'fw-cta-bg') or g('ls-pink-deep'); fg=g('ls-text-white'); a,c=sorted([L(bg),L(fg)]); r=(c+.05)/(a+.05)
    bad+=r<4.5; print(t,bg,fg,round(r,2),'OK' if r>=4.5 else 'FAIL')
sys.exit(bad>0)
PY
```
**Files:** popup.css, manifest.json (1.0.40 → 1.0.41)
