# 🐛 Dreamy Garden

> A psychedelic fuzzy caterpillar Snake game on your new tab, with cozy dreamy vibes: a 12-stage journey through four biomes, a garden that grows as you play, combos, a butterfly transformation and things to unlock between runs.

---

## ✨ Aesthetic

Soft pastel psychedelic palette — pinks, purples, mints, blues — on a deep dreamy dark background. Floating sparkles, breathing glow effects, and a fuzzy multi-colored caterpillar snake. Retro cute, trippy soft.

---

## 🎮 Modes

Pick one on the start screen.

| Mode | What it is |
|------|------------|
| **Journey** | 12 hand-made stages in 4 biomes (Meadow, Moonlit Pond, Crystal Cave, Starlight Clouds). Eat the stage's mushrooms (6 rising to 16) to clear it; the next stage unlocks and is saved. Start from any unlocked stage with **Choose stage**. |
| **Zen** | No game over. Walls wrap, and biting yourself trims the tail behind the bite. |
| **Classic** | The original game, rules unchanged (one point per mushroom, best score kept as before). |
| **Daily Dream** | One garden per day, made on your device from the date: a biome, obstacles and a goal score. Your best for each day is saved. |

### Biomes

- **Meadow**: stones and hedges, and a sleepy snail. Bumping into it costs two tail segments, not the run.
- **Moonlit Pond**: lily pads drift along the water rows and block like stones.
- **Crystal Cave**: crystals sprout on free cells (never next to you), block for about 12 seconds, then fade.
- **Starlight Clouds**: paired portals. Go in one, come out of its twin in the same direction.

### Food, combos and power-ups

- **Mushroom**: 10 points × combo. Eat again within 4 seconds to build the combo: x2 from 2, x3 from 4, x4 from 6, x5 from 8. The combo meter drains over those 4 seconds.
- The power-up timers, combo meter, butterfly timer and event messages sit in a row **under** the board, never on it, so no tile is ever hidden.
- **Golden mushroom**: about 1 in 12 mushrooms, gone after 6 seconds, 50 points.
- **Moon mushroom**: appears once you are longer than 12. Shrinks you by 3.
- **Berry trail**: 3 berries in a row. Eat all 3 within 8 seconds for a 40-point bonus.
- **Power-ups**: Speed ⚡, Ghost 👻 (pass through yourself), Wrap 🌀 (walls wrap), Magnet 🧲 (nearby food slides toward you), Slow-mo ⏳ (steps take 1.6× as long), Bloom 🌼 (every cell you pass plants a flower). Classic has the first three only.

### The garden and the butterfly

Every mushroom leaves a flower that blooms where it was; in Journey the flowers stay for the whole stage, so a cleared board is a garden you grew. At length 20, 40, 60 … (every mode but Classic) the caterpillar becomes a cocoon, then a **butterfly** for 8 seconds: it flies over obstacles and itself, and points are doubled.

### Between runs

- **Petals**: each run earns floor(score / 10) + the flowers you grew.
- **Garden Shop**: six caterpillar skins (Dreamy, Strawberry Milk, Matcha, Midnight Moth, Cotton Candy, Sunset) bought with petals.
- **Dream Journal**: 15 achievements, from your first mushroom to clearing every Journey stage.

---

## ⌨️ Controls

| Action | Keys |
|--------|------|
| Move   | `↑ ↓ ← →` or `W A S D`, or swipe on the board. Two quick turns in a row are both kept. |
| Pause  | `Space`, `P` or `Esc` |
| Start / Continue / Next stage | `Enter` or `Space` on the overlay (or click its main button) |
| Pick a mode, open the Garden Shop, Dream Journal or stage select | `Tab` to the button, `Enter` |
| Close a panel | `Esc` (focus goes back to the button that opened it) |

Every control is a real button. Achievements, stage clears, the butterfly and the daily goal are announced to screen readers through a polite live region. With *reduce motion* set in the system, decorative sparkles, pulses and flaps hold still; the caterpillar still moves.

---

## 📁 File Structure

```
dreamy-garden/
├── manifest.json        Chrome/Firefox extension manifest (MV3)
├── newtab.html          New-tab override: the game page (overlay, panels, run strip)
├── newtab-gate.js       Checks the "game on new tab" toggle, then injects the scripts below in order
├── levels.js            Biomes, the 12 Journey layouts, the Daily Dream generator
├── meta.js              Petals, skins, achievements, progress (localStorage `dg_meta`)
├── game.js              Canvas engine, modes, mechanics, overlay screens and panels
├── styles.css           Animated background, sparkles, layout, panels
├── package-include.txt  Files injected at run time, so the release packager ships them
├── popup.html/.css/.js  Toolbar popup with the "game on new tab" toggle
├── DESIGN-v2.md         The v2 design
└── icons/, lib/, _locales/
```

---

## 🚀 Installation

### Chrome / Edge

1. Go to `chrome://extensions`
2. Enable **Developer mode** (top-right toggle)
3. Click **Load unpacked**
4. Select the `dreamy-garden/` folder
5. Open a new tab → the game appears! 🌸

### Firefox

1. Go to `about:debugging#/runtime/this-firefox`
2. Click **Load Temporary Add-on…**
3. Select `dreamy-garden/manifest.json`
4. Open a new tab → the game appears!

---

## 🧩 Technical Details

- **Pure vanilla JS**: no dependencies, no build step, no network.
- **Canvas 2D**, 500 × 500 px board of 20 × 20 cells. Every segment slides smoothly between cells (each stores its previous cell and is interpolated each frame).
- **One clock**: all game timers (steps, power-ups, combos, crystals, the butterfly) run on play time built from `requestAnimationFrame` timestamps, so pausing never drains them. No `setInterval`.
- **Rests when idle**: the frame loop runs only during a run or while sparkles fade; the start, pause and game-over screens draw once. A hidden tab pauses the run and stops drawing.
- **State**: the top-level `gs` object (game) and `meta` (saved progress).

### State Machine

```
idle ──[Start]──► playing ──[wall/stone/self]──► dead ──[Try again]──► playing
                   │   │                                         ▲
             [Space/P] └──[Journey goal]──► clear ──[Next stage]─┘
                   ▼
                paused ──[Continue]──► playing      paused ──[End run]──► idle
```

---

## 🔒 Privacy and storage

Everything stays on your device. Progress is saved in `localStorage`: `dg_best` (Classic best, as in v1) and `dg_meta` (petals, skins, achievements, Journey progress, daily bests; versioned JSON, and a damaged value falls back to defaults). The `storage` permission is used only for the popup's "game on new tab" toggle and theme. No data is sent anywhere.

---

## 🛠 Browser Compatibility

| Browser | Support |
|---------|---------|
| Chrome 99+ | ✅ Full |
| Edge 99+   | ✅ Full |
| Firefox 112+ | ✅ Full (MV3) |
| Safari | ❌ Does not support MV3 new-tab override |

---

*Dreamy Garden — part of the LoveSpark Suite 🩷*
