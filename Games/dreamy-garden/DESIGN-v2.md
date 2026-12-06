# Dreamy Garden v2: design (2026-12-06)

Joona: "Can you make it a lot more complex? Like, I feel like it's just so basic right now."

The v1 game is one board with mushrooms, three power-ups and a best score. v2 keeps that game as a mode and builds on it: a journey with stages, a garden that grows as you play, combos, new foods and power-ups, a butterfly transformation, and things to unlock between runs. It stays cozy and calm, works with no account and keeps everything on the device (`localStorage` only, no new permissions).

## Modes (picked on the start screen)
| Mode | Rules |
|---|---|
| **Journey** | 12 stages in 4 biomes, 3 stages each: Meadow, Moonlit Pond, Crystal Cave, Starlight Clouds. Each stage has a goal (eat N mushrooms; N rises from 6 to 16) and a hand-made layout of blocking tiles. Clearing a stage plays a short celebration, banks the score and starts the next stage with a length-3 caterpillar. The highest unlocked stage is saved, and you can start from any unlocked stage. |
| **Zen** | No game over. Walls wrap. Biting yourself trims the tail behind the bite instead of ending the run. Endless and calm. |
| **Classic** | The v1 rules unchanged; its best score stays in `dg_best`. |
| **Daily Dream** | One layout per day, seeded by the date (same for everyone, made on the device): a random biome, obstacles and a goal score. The best score per day is saved. |

## Biome mechanics (Journey and Daily)
- **Meadow**: stones and hedges, plus a sleepy **snail** that wanders slowly. Bumping into it costs 2 tail segments, not the run.
- **Moonlit Pond**: **lily pads** drift along their rows and block like stones. Water edges are drawn but don't kill.
- **Crystal Cave**: **crystals sprout** on random free cells (never next to the head) every few seconds, last about 12 s, then fade. They block.
- **Starlight Clouds**: paired **portals**: enter one, come out of its twin in the same direction.

## Scoring and combos
- Normal mushroom: 10 points × combo multiplier.
- **Combo**: eating again within 4 s raises the combo. Multiplier x1 → x5 (combo 0–1 x1, 2–3 x2, 4–5 x3, 6–7 x4, 8+ x5). A meter on the canvas drains over the 4 s window.

## New foods
- **Golden mushroom**: about 8% of spawns, disappears after 6 s, 50 points.
- **Moon mushroom**: appears once length is over 12. Shrinks you by 3 segments, 5 points. Makes long runs playable.
- **Berry trail**: 3 berries in a short line. Eating all 3 within 8 s gives a 40-point bonus.

## Power-ups (v1 Speed, Ghost, Wrap, plus)
- **Magnet**: food within 4 cells slides one cell toward the head each step.
- **Slow-mo**: steps take 1.6× as long, for 6 s.
- **Bloom**: every cell you pass plants a flower, for 6 s.

## The garden
Every mushroom eaten leaves a flower that blooms over about 2 s where it was. Flowers are decoration and never block. In Journey they stay for the whole stage, so a cleared board is a garden you grew. Flowers count toward petals.

## Metamorphosis
At length 20, 40, 60 … (every mode but Classic) the caterpillar flashes into a cocoon, then flies as a **butterfly** for 8 s. Wings are drawn, it passes over obstacles and itself, and points are doubled. Then it's a caterpillar again at the same length.

## Between runs
- **Petals**: earned per run as floor(score/10) + flowers grown. Saved.
- **Garden Shop**: 6 caterpillar skins (palettes): Dreamy (default), Strawberry Milk, Matcha, Midnight Moth, Cotton Candy, Sunset. Each costs petals; the chosen skin is saved.
- **Dream Journal**: 15 achievements, for example: first mushroom; combo x5; a golden mushroom; first butterfly; clear the Meadow; clear every Journey stage; 3 Daily Dreams on different days; a Zen run reaching length 50; 1000 petals in total; and similar. Unlocks are announced with a polite live region.

## Rules held
- No new permissions, no network, no remote code. Storage is `localStorage` (`dg_best` kept; new data under `dg_meta`).
- Keyboard is first: every new control is a real button, focus is managed in panels, and Escape closes them. Arrow keys, WASD and Space work as before. Swipe on the canvas for touch.
- `prefers-reduced-motion` turns off decorative motion as in v1. The frame loop still stops on idle screens (no idle redraws), and no `setInterval`.
- Layout: nothing overlaps; the 500 px canvas and header fit at 1024 and 1280 widths; text stays in its boxes.
