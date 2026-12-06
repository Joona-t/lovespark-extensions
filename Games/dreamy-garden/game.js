/**
 * Dreamy Garden – Fuzzy Caterpillar Snake (v2)
 * game.js — Canvas engine with smooth per-segment interpolation
 *
 * Loaded after levels.js (biomes, stages, daily dream) and meta.js (petals, skins,
 * achievements, saved progress); newtab-gate.js injects all three in order.
 *
 * Smooth movement: every segment stores (x,y) = current grid pos
 * and (px,py) = previous grid pos. Each frame we lerp between them
 * using the fraction of time elapsed since the last tick. This makes
 * ALL segments slide smoothly, not just the head.
 *
 * Time: every game timer (steps, power-ups, combos, crystals, the butterfly) runs
 * on gs.clock, play time built from requestAnimationFrame timestamps. It stops
 * while paused, so a pause never drains a power-up or a combo. No setInterval.
 *
 * Performance: shadowBlur is used sparingly (only for food glow and
 * the single head glow). Body segments use layered transparent circles
 * for the fuzzy halo instead of the GPU-heavy blur filter. The frame loop
 * runs only while something moves; idle, paused and game-over screens draw once.
 */

'use strict';

// ─── Constants ──────────────────────────────────────────────────────────────

const GRID     = 20;           // cells per row/col
const CELL     = 25;           // px per cell → canvas 500×500
const SIZE     = GRID * CELL;  // 500
const MAX_PART = 50;           // cap on canvas particles

/** Step time per mode (ms). Journey stages use stageMoveMs(i) from levels.js. */
const MODE_MOVE_MS = { classic: 140, zen: 150, daily: 135 };

const MODE_INFO = {
    journey: { name: 'Journey',     icon: '🗺️' },
    zen:     { name: 'Zen',         icon: '🧘' },
    classic: { name: 'Classic',     icon: '🍄' },
    daily:   { name: 'Daily Dream', icon: '📅' },
};

const COMBO_WINDOW_MS = 4000;
const GOLDEN_CHANCE   = 0.08;
const GOLDEN_LIFE_MS  = 6000;
const MOON_MIN_LENGTH = 13;      // appears once length is over 12
const MOON_LIFE_MS    = 14000;
const BERRY_WINDOW_MS = 8000;
const BERRY_BONUS     = 40;
const BERRY_LIFE_MS   = 14000;
const EXTRA_EVERY_MS  = 6000;    // how often a moon mushroom or berry trail may appear
const COCOON_MS       = 700;
const BUTTERFLY_MS    = 8000;
const META_EVERY      = 20;      // butterfly at length 20, 40, 60 …
const FLOWER_BLOOM_MS = 2000;
const FLOWER_LIFE_MS  = 25000;   // outside Journey flowers fade after this
const MAX_FLOWERS     = 90;
const SNAIL_STEP_MS   = 1100;
const LILY_STEP_MS    = 800;
const CRYSTAL_LIFE_MS = 12000;
const MAX_CRYSTALS    = 8;
const BANNER_MS       = 2600;

// Decorative motion (drifting sparkles, death burst, pulsing glows) is off when
// the person asks the system for reduced motion. The snake still moves.
const REDUCED_MOTION = window.matchMedia('(prefers-reduced-motion: reduce)').matches;

/** Mushroom variants [cap, underside, stem, spotColour, glowColour] */
const MUSHROOMS = [
    { cap:'#e84040', under:'#b52f2f', stem:'#f5ead7', spot:'#ffffff', glow:'#ff8080' }, // red
    { cap:'#9333ea', under:'#6b21a8', stem:'#ede9fe', spot:'#f3e8ff', glow:'#c084fc' }, // purple
    { cap:'#2563eb', under:'#1d4ed8', stem:'#eff6ff', spot:'#dbeafe', glow:'#7dd3fc' }, // blue
    { cap:'#ea580c', under:'#c2410c', stem:'#fff7ed', spot:'#ffedd5', glow:'#fdba74' }, // orange
    { cap:'#16a34a', under:'#15803d', stem:'#f0fdf4', spot:'#dcfce7', glow:'#86efac' }, // green
];
const GOLDEN_MUSH = { cap:'#facc15', under:'#ca8a04', stem:'#fef9c3', spot:'#fffbeb', glow:'#fde047' };
const MOON_MUSH   = { cap:'#c7d2fe', under:'#818cf8', stem:'#eef2ff', spot:'#ffffff', glow:'#a5b4fc' };

const SPARK_COLS  = ['#f9a8d4','#c084fc','#86efac','#7dd3fc','#fbcfe8','#ffffff'];
const FLOWER_COLS = ['#f9a8d4','#fbcfe8','#c4b5fd','#fda4af','#fde68a','#a5f3fc','#f0abfc'];

// ─── Power-Up Definitions ───────────────────────────────────────────────────

// The first three are v1's and the only ones Classic spawns.
const POWERUP_TYPES = [
    { id: 'speed',  label: 'SPEED',   icon: '⚡', duration: 6000, color: '#facc15', glow: '#fde68a' },
    { id: 'ghost',  label: 'GHOST',   icon: '👻', duration: 7000, color: '#a78bfa', glow: '#c4b5fd' },
    { id: 'wrap',   label: 'WRAP',    icon: '🌀', duration: 8000, color: '#34d399', glow: '#6ee7b7' },
    { id: 'magnet', label: 'MAGNET',  icon: '🧲', duration: 7000, color: '#f87171', glow: '#fca5a5' },
    { id: 'slowmo', label: 'SLOW-MO', icon: '⏳', duration: 6000, color: '#7dd3fc', glow: '#bae6fd' },
    { id: 'bloom',  label: 'BLOOM',   icon: '🌼', duration: 6000, color: '#f9a8d4', glow: '#fbcfe8' },
];
const CLASSIC_POWERS = 3;

const POWERUP_SPAWN_INTERVAL = 8000;   // ms between spawn attempts
const POWERUP_SPAWN_CHANCE   = 0.6;    // 60% chance each attempt
const POWERUP_DESPAWN_MS     = 10000;  // disappear after 10s if uneaten
const SPEED_MULTIPLIER       = 0.6;    // 60% of the step time when speed-boosted
const SLOWMO_MULTIPLIER      = 1.6;    // steps take 1.6x as long
const MAGNET_RANGE           = 4;
const POWERUP_RAINBOW = ['#f9a8d4','#c084fc','#facc15','#34d399','#7dd3fc','#fb923c'];

// ─── State ──────────────────────────────────────────────────────────────────

const gs = {
    phase:       'idle',  // idle | playing | paused | dead | clear
    screen:      'start', // overlay on show: start | pause | dead | clear | complete | null
    mode:        'journey',
    stage:       0,
    level:       null,    // parsed layout (levels.js)
    moveMs:      140,
    snake:       [],      // [{x,y,px,py}, …] head-first
    dir:         {x:1,y:0},
    nextDir:     {x:1,y:0},
    dirQueue:    [],      // up to two buffered turns
    food:        {x:0,y:0,mush:0,kind:'normal',spawnedAt:0},
    score:       0,
    best:        0,       // Classic best (dg_best)
    frame:       0,
    clock:       0,       // play time in ms (rAF based, stops while paused)
    lastTs:      0,
    lastTick:    0,
    particles:   [],
    floatTexts:  [],
    dirLocked:   false,
    // Power-ups
    powerup:        null,   // on-board: {x, y, type, spawnedAt}
    activePowers:   [],     // active: [{type, expiresAt}]
    lastPowerSpawn: 0,
    speedMultiplier: 1,
    // v2
    eaten:        0,        // mushrooms eaten this stage / run
    goal:         0,        // Journey: mushrooms to clear the stage
    goalScore:    0,        // Daily: the day's goal score
    goalReached:  false,
    combo:        0,
    lastEatAt:    -1e9,
    moon:         null,     // {x,y,born}
    berries:      null,     // {cells:[{x,y,got}], born, first}
    lastExtraAt:  0,
    flowers:      new Map(),// 'x,y' → {x,y,born,col,until}
    flowersGrown: 0,
    snail:        null,     // {x,y,dir,nextAt}
    lilies:       [],       // [{x,y,dir}]
    nextLilyAt:   0,
    crystals:     [],       // [{x,y,born,dies}]
    nextCrystalAt: 0,
    morph:        null,     // {stage:'cocoon'|'fly', until}
    nextMeta:     META_EVERY,
    butterflies:  0,
    banner:       null,     // {text, until}
    bankedScore:  0,        // score already turned into petals
    bankedFlowers: 0,
    runPetals:    0,
    runUnlocks:   [],
    overlayTimer: 0,
};

/** What the start screen will launch. */
let selectedMode  = meta.lastMode;
let selectedStage = meta.startStage;

// ─── DOM ────────────────────────────────────────────────────────────────────

const canvas      = document.getElementById('gameCanvas');
const ctx         = canvas.getContext('2d');
const elScore     = document.getElementById('score');
const elBest      = document.getElementById('best-score');
const elBestLabel = document.getElementById('best-label');
const elOverlay   = document.getElementById('overlay');
const elTitle     = document.getElementById('overlay-title');
const elMsg       = document.getElementById('overlay-msg');
const elBtn       = document.getElementById('action-btn');
const elSecondary = document.getElementById('secondary-btn');
const elModeGrid  = document.getElementById('mode-select');
const elJourneyRow = document.getElementById('journey-row');
const elJourneyStart = document.getElementById('journey-start');
const elMetaRow   = document.getElementById('meta-row');
const elControls  = document.getElementById('overlay-controls');
const elRunMode   = document.getElementById('run-mode');
const elRunGoal   = document.getElementById('run-goal');
const elRunPetals = document.getElementById('run-petals');
const elAnnouncer = document.getElementById('announcer');
const canvasWrap  = document.querySelector('.canvas-wrap');
const modeButtons = [...document.querySelectorAll('.mode-btn')];
const panels = {
    shop:    document.getElementById('shop-panel'),
    journal: document.getElementById('journal-panel'),
    stage:   document.getElementById('stage-panel'),
};

// ─── Utilities ──────────────────────────────────────────────────────────────

function lerp(a, b, t) { return a + (b - a) * t; }

function hexRGB(h) {
    const n = parseInt(h.slice(1), 16);
    return [(n>>16)&255, (n>>8)&255, n&255];
}
function rgba(hex, a) {
    const [r,g,b] = hexRGB(hex);
    return `rgba(${r},${g},${b},${Math.max(0, Math.min(1, a)).toFixed(2)})`;
}
function lighten(hex, t) {
    const [r,g,b] = hexRGB(hex);
    return `rgb(${Math.round(r+(255-r)*t)},${Math.round(g+(255-g)*t)},${Math.round(b+(255-b)*t)})`;
}
function rndInt(n) { return Math.floor(Math.random()*n); }
const key = (x, y) => `${x},${y}`;
const inside = (x, y) => x >= 0 && x < GRID && y >= 0 && y < GRID;
const segCols = () => currentSkin().cols;

// ─── LocalStorage ───────────────────────────────────────────────────────────

function loadBest()  { try { return +localStorage.getItem('dg_best')||0; } catch { return 0; } }
function saveBest(n) { try { localStorage.setItem('dg_best', n); }      catch {} }

function bestFor(mode) {
    if (mode === 'classic') return gs.best;
    if (mode === 'daily') return meta.daily[todayKey()] || 0;
    return meta.best[mode] || 0;
}
function recordBest() {
    if (gs.score <= bestFor(gs.mode)) return;
    if (gs.mode === 'classic') { gs.best = gs.score; saveBest(gs.best); }
    else if (gs.mode === 'daily') meta.daily[todayKey()] = gs.score;
    else meta.best[gs.mode] = gs.score;
    elBest.textContent = gs.score;
}

// ─── Announcements and banners ──────────────────────────────────────────────

/** Polite live region: achievements, stage clears, the butterfly, daily goals. */
function announce(text) {
    // The same text twice in a row would not be re-read; a trailing space changes it.
    elAnnouncer.textContent = elAnnouncer.textContent === text ? text + ' ' : text;
}
function showBanner(text) {
    gs.banner = { text, until: gs.clock + BANNER_MS };
}

// ─── Particles ──────────────────────────────────────────────────────────────

function spawnParticle(x, y, burst = false, color = null) {
    const angle = Math.random() * Math.PI * 2;
    const spd   = burst ? 1.5 + Math.random()*3.5 : 0.2 + Math.random()*0.5;
    gs.particles.push({
        x, y,
        vx: Math.cos(angle)*spd,
        vy: Math.sin(angle)*spd - (burst ? 0 : 0.6),
        size:  burst ? 2+Math.random()*3 : 1+Math.random()*2,
        color: color || SPARK_COLS[rndInt(SPARK_COLS.length)],
        life:  1,
        decay: burst ? 0.022+Math.random()*0.018 : 0.007+Math.random()*0.006,
    });
}
function spawnBurst(cx, cy, n, colors = null) {
    if (REDUCED_MOTION) return;
    for (let i=0;i<n;i++) {
        if (gs.particles.length >= MAX_PART * 3) break;
        spawnParticle(cx, cy, true, colors ? colors[rndInt(colors.length)] : null);
    }
}

function updateParticles() {
    // Ambient sparkles only during a run: on the idle, paused and game-over
    // screens nothing is spawned, so the frame loop can come to rest.
    if (gs.phase === 'playing' && !REDUCED_MOTION && gs.frame % 5 === 0 && gs.particles.length < MAX_PART) {
        spawnParticle(Math.random()*SIZE, SIZE+5, false);
    }
    for (let i = gs.particles.length-1; i >= 0; i--) {
        const p = gs.particles[i];
        p.x += p.vx; p.y += p.vy;
        p.vy += 0.05;
        p.life -= p.decay;
        if (p.life <= 0 || p.y < -10) gs.particles.splice(i,1);
    }
}

/** Draw particles WITHOUT shadowBlur – just alpha circles for performance */
function drawParticles() {
    for (const p of gs.particles) {
        ctx.beginPath();
        ctx.arc(p.x, p.y, p.size, 0, Math.PI*2);
        ctx.fillStyle = rgba(p.color, p.life * 0.85);
        ctx.fill();
    }
}

// ─── Floating "+10" text ─────────────────────────────────────────────────────

function spawnFloat(cx, cy, text = '+1', color = '#f9a8d4') {
    // Keep the text inside the canvas.
    gs.floatTexts.push({x: Math.min(SIZE - 40, Math.max(40, cx)), y: Math.max(24, cy), life:1, text, color});
}

function updateFloats() {
    for (let i = gs.floatTexts.length-1; i >= 0; i--) {
        const t = gs.floatTexts[i];
        t.y -= REDUCED_MOTION ? 0.6 : 1.4; t.life -= 0.028;
        if (t.life <= 0) gs.floatTexts.splice(i,1);
    }
}
function drawFloats() {
    ctx.font = 'bold 17px system-ui';
    ctx.textAlign = 'center';
    for (const t of gs.floatTexts) {
        ctx.globalAlpha = t.life;
        ctx.fillStyle = t.color || '#f9a8d4';
        ctx.fillText(t.text || '+1', t.x, t.y);
    }
    ctx.globalAlpha = 1;
}

// ─── Board ──────────────────────────────────────────────────────────────────

function currentBiome() {
    return gs.level && gs.level.biome >= 0 ? BIOMES[gs.level.biome] : null;
}

function drawBoard(fx) {
    ctx.clearRect(0, 0, SIZE, SIZE);
    const biome = currentBiome();

    // Frosted dark overlay over the CSS animated background, tinted per biome
    ctx.fillStyle = biome ? biome.tint : 'rgba(8, 3, 22, 0.52)';
    ctx.beginPath();
    ctx.roundRect(0, 0, SIZE, SIZE, 18);
    ctx.fill();

    // Moonlit Pond: the rows lily pads drift along are water (drawn, never deadly)
    if (gs.level && gs.level.waterRows.length) {
        for (const wy of gs.level.waterRows) {
            const y = wy * CELL;
            ctx.fillStyle = 'rgba(56,189,248,0.13)';
            ctx.fillRect(0, y + 1, SIZE, CELL - 2);
            ctx.strokeStyle = 'rgba(125,211,252,0.32)';
            ctx.lineWidth = 1.2;
            for (const edge of [y + 1.5, y + CELL - 1.5]) {
                ctx.beginPath();
                for (let x = 0; x <= SIZE; x += 10) {
                    const yy = edge + Math.sin((x + fx * 0.6) * 0.09) * 1.2;
                    if (x === 0) ctx.moveTo(x, yy); else ctx.lineTo(x, yy);
                }
                ctx.stroke();
            }
        }
    }

    // Faint grid dots
    ctx.fillStyle = biome ? biome.dot : 'rgba(255,255,255,0.045)';
    for (let gx=0; gx<GRID; gx++) {
        for (let gy=0; gy<GRID; gy++) {
            ctx.beginPath();
            ctx.arc(gx*CELL+CELL/2, gy*CELL+CELL/2, 1.1, 0, Math.PI*2);
            ctx.fill();
        }
    }

    // Starlight Clouds: a few fixed stars
    if (biome && biome.id === 'clouds') {
        for (let i = 0; i < 28; i++) {
            const sx = (i * 137) % SIZE, sy = (i * 211 + 37) % SIZE;
            const tw = REDUCED_MOTION ? 0.5 : 0.35 + 0.3 * Math.sin(fx * 0.05 + i);
            ctx.fillStyle = `rgba(255,255,255,${tw.toFixed(2)})`;
            ctx.fillRect(sx, sy, 1.6, 1.6);
        }
    }
}

// ─── Obstacles, snail, lilies, crystals, portals ────────────────────────────

function drawBlock(x, y, code) {
    const cx = x * CELL + CELL / 2, cy = y * CELL + CELL / 2;
    const r = CELL * 0.44;
    ctx.save();
    if (code === BLOCK.STONE) {
        const g = ctx.createRadialGradient(cx - 3, cy - 4, 2, cx, cy, r);
        g.addColorStop(0, '#c4c7d4'); g.addColorStop(1, '#5d6176');
        ctx.fillStyle = g;
        ctx.beginPath(); ctx.ellipse(cx, cy + 1, r, r * 0.82, 0, 0, Math.PI * 2); ctx.fill();
        ctx.fillStyle = 'rgba(255,255,255,0.18)';
        ctx.beginPath(); ctx.ellipse(cx - 4, cy - 4, r * 0.35, r * 0.2, -0.4, 0, Math.PI * 2); ctx.fill();
    } else if (code === BLOCK.HEDGE) {
        ctx.fillStyle = '#166534';
        for (const [dx, dy, rr] of [[-5, 3, 7], [5, 3, 7], [0, -3, 8]]) {
            ctx.beginPath(); ctx.arc(cx + dx, cy + dy, rr, 0, Math.PI * 2); ctx.fill();
        }
        ctx.fillStyle = '#22c55e';
        for (const [dx, dy, rr] of [[-5, 1, 4.5], [5, 1, 4.5], [0, -5, 5]]) {
            ctx.beginPath(); ctx.arc(cx + dx, cy + dy, rr, 0, Math.PI * 2); ctx.fill();
        }
        ctx.fillStyle = '#f9a8d4';
        ctx.beginPath(); ctx.arc(cx + 3, cy - 6, 1.6, 0, Math.PI * 2); ctx.fill();
    } else if (code === BLOCK.ROCK) {
        ctx.fillStyle = '#475569';
        ctx.beginPath(); ctx.ellipse(cx, cy + 2, r, r * 0.75, 0, 0, Math.PI * 2); ctx.fill();
        ctx.fillStyle = '#65a30d';
        ctx.beginPath(); ctx.ellipse(cx - 1, cy - 3, r * 0.75, r * 0.32, 0, Math.PI, Math.PI * 2); ctx.fill();
    } else if (code === BLOCK.CAVE) {
        ctx.fillStyle = '#3b2a5a';
        ctx.beginPath();
        ctx.moveTo(cx - r, cy + r * 0.8); ctx.lineTo(cx - r * 0.6, cy - r * 0.7); ctx.lineTo(cx + r * 0.1, cy - r);
        ctx.lineTo(cx + r * 0.9, cy - r * 0.3); ctx.lineTo(cx + r, cy + r * 0.8); ctx.closePath(); ctx.fill();
        ctx.fillStyle = '#7c5cc4';
        ctx.beginPath();
        ctx.moveTo(cx - r * 0.6, cy - r * 0.7); ctx.lineTo(cx + r * 0.1, cy - r); ctx.lineTo(cx, cy + r * 0.2); ctx.closePath(); ctx.fill();
    } else if (code === BLOCK.CLOUD) {
        ctx.fillStyle = 'rgba(224,231,255,0.88)';
        for (const [dx, dy, rr] of [[-6, 3, 6.5], [6, 3, 6.5], [0, -2, 8], [0, 5, 6]]) {
            ctx.beginPath(); ctx.arc(cx + dx, cy + dy, rr, 0, Math.PI * 2); ctx.fill();
        }
        ctx.fillStyle = 'rgba(199,210,254,0.9)';
        ctx.beginPath(); ctx.ellipse(cx, cy + 7, 10, 3, 0, 0, Math.PI * 2); ctx.fill();
    }
    ctx.restore();
}

function drawSnail(fx) {
    const s = gs.snail;
    if (!s) return;
    const cx = s.x * CELL + CELL / 2, cy = s.y * CELL + CELL / 2 + 2;
    const face = s.dir >= 0 ? 1 : -1;
    const bob = REDUCED_MOTION ? 0 : Math.sin(fx * 0.08) * 0.8;
    ctx.save();
    // body
    ctx.fillStyle = '#fde68a';
    ctx.beginPath(); ctx.ellipse(cx + face * 2, cy + 6, 11, 3.6, 0, 0, Math.PI * 2); ctx.fill();
    // eye stalks
    ctx.strokeStyle = '#fde68a'; ctx.lineWidth = 1.4; ctx.lineCap = 'round';
    for (const off of [0, 3]) {
        ctx.beginPath(); ctx.moveTo(cx + face * 8, cy + 4); ctx.lineTo(cx + face * (10 + off), cy - 4 + bob); ctx.stroke();
        ctx.fillStyle = '#1e0933';
        ctx.beginPath(); ctx.arc(cx + face * (10 + off), cy - 4.5 + bob, 1.3, 0, Math.PI * 2); ctx.fill();
    }
    // shell
    const g = ctx.createRadialGradient(cx - 2, cy - 3, 1, cx - face * 2, cy, 9);
    g.addColorStop(0, '#fbcfe8'); g.addColorStop(1, '#db2777');
    ctx.fillStyle = g;
    ctx.beginPath(); ctx.arc(cx - face * 2, cy, 8.5, 0, Math.PI * 2); ctx.fill();
    ctx.strokeStyle = 'rgba(131,24,67,0.7)'; ctx.lineWidth = 1.2;
    ctx.beginPath();
    for (let a = 0; a < Math.PI * 4; a += 0.3) {
        const rr = 1 + a * 0.55;
        const px = cx - face * 2 + Math.cos(a) * rr * face, py = cy + Math.sin(a) * rr;
        if (a === 0) ctx.moveTo(px, py); else ctx.lineTo(px, py);
    }
    ctx.stroke();
    ctx.restore();
}

function drawLily(l) {
    const cx = l.x * CELL + CELL / 2, cy = l.y * CELL + CELL / 2;
    const r = CELL * 0.46;
    ctx.save();
    const g = ctx.createRadialGradient(cx - 3, cy - 3, 1, cx, cy, r);
    g.addColorStop(0, '#4ade80'); g.addColorStop(1, '#15803d');
    ctx.fillStyle = g;
    ctx.beginPath();
    ctx.moveTo(cx, cy);
    ctx.arc(cx, cy, r, 0.35, Math.PI * 2 - 0.05);
    ctx.closePath();
    ctx.fill();
    ctx.strokeStyle = 'rgba(20,83,45,0.6)'; ctx.lineWidth = 0.8;
    for (let a = 0.9; a < 6; a += 1.1) {
        ctx.beginPath(); ctx.moveTo(cx, cy); ctx.lineTo(cx + Math.cos(a) * r * 0.8, cy + Math.sin(a) * r * 0.8); ctx.stroke();
    }
    ctx.fillStyle = '#fbcfe8';
    ctx.beginPath(); ctx.arc(cx - 3, cy - 2, 2.6, 0, Math.PI * 2); ctx.fill();
    ctx.fillStyle = '#fde68a';
    ctx.beginPath(); ctx.arc(cx - 3, cy - 2, 1, 0, Math.PI * 2); ctx.fill();
    ctx.restore();
}

function drawCrystal(c) {
    const cx = c.x * CELL + CELL / 2, cy = c.y * CELL + CELL / 2;
    const age = gs.clock - c.born, left = c.dies - gs.clock;
    let a = Math.min(1, age / 400);
    if (left < 1200) a *= REDUCED_MOTION ? 0.6 : 0.35 + 0.35 * (Math.floor(left / 150) % 2);
    const grow = REDUCED_MOTION ? 1 : Math.min(1, 0.4 + age / 500);
    ctx.save();
    ctx.globalAlpha = a;
    ctx.fillStyle = 'rgba(103,232,249,0.16)';
    ctx.beginPath(); ctx.arc(cx, cy, CELL * 0.55, 0, Math.PI * 2); ctx.fill();
    const g = ctx.createLinearGradient(cx, cy - 12, cx, cy + 12);
    g.addColorStop(0, '#a5f3fc'); g.addColorStop(1, '#a855f7');
    ctx.fillStyle = g;
    for (const [dx, h, w] of [[-5, 9, 4], [5, 8, 4], [0, 12, 5]]) {
        ctx.beginPath();
        ctx.moveTo(cx + dx, cy - h * grow);
        ctx.lineTo(cx + dx + w, cy + 8);
        ctx.lineTo(cx + dx - w, cy + 8);
        ctx.closePath();
        ctx.fill();
    }
    ctx.fillStyle = 'rgba(255,255,255,0.6)';
    ctx.fillRect(cx - 1, cy - 8 * grow, 1.4, 9);
    ctx.restore();
}

const PORTAL_COLS = [['#f9a8d4', '#f472b6'], ['#7dd3fc', '#38bdf8']];
function drawPortal(p, hue, fx) {
    const cx = p.x * CELL + CELL / 2, cy = p.y * CELL + CELL / 2;
    const [c1, c2] = PORTAL_COLS[hue % 2];
    ctx.save();
    ctx.fillStyle = rgba(c2, 0.22);
    ctx.beginPath(); ctx.arc(cx, cy, CELL * 0.5, 0, Math.PI * 2); ctx.fill();
    ctx.lineWidth = 2.2;
    for (let i = 0; i < 3; i++) {
        const rr = 4 + i * 3.6;
        const start = (REDUCED_MOTION ? 0 : fx * 0.06 * (i % 2 ? -1 : 1)) + i;
        ctx.strokeStyle = rgba(i % 2 ? c2 : c1, 0.9 - i * 0.2);
        ctx.beginPath(); ctx.arc(cx, cy, rr, start, start + Math.PI * 1.4); ctx.stroke();
    }
    ctx.fillStyle = '#ffffff';
    ctx.beginPath(); ctx.arc(cx, cy, 2, 0, Math.PI * 2); ctx.fill();
    ctx.restore();
}

function drawWorld(fx) {
    const lv = gs.level;
    if (!lv) return;
    for (const b of lv.blocks) drawBlock(b.x, b.y, b.code);
    for (const p of lv.portals) { drawPortal(p.a, p.hue, fx); drawPortal(p.b, p.hue, fx); }
    for (const l of gs.lilies) drawLily(l);
    for (const c of gs.crystals) drawCrystal(c);
    drawSnail(fx);
}

// ─── The garden: flowers left behind ────────────────────────────────────────

function plantFlower(x, y) {
    const k = key(x, y);
    if (gs.flowers.has(k)) return;
    if (gs.flowers.size >= MAX_FLOWERS) gs.flowers.delete(gs.flowers.keys().next().value);
    gs.flowers.set(k, {
        x, y, born: gs.clock,
        col: FLOWER_COLS[(x * 7 + y * 13) % FLOWER_COLS.length],
        until: gs.mode === 'journey' ? null : gs.clock + FLOWER_LIFE_MS,
    });
    gs.flowersGrown++;
}

function updateFlowers() {
    for (const [k, f] of gs.flowers) {
        if (f.until !== null && gs.clock >= f.until) gs.flowers.delete(k);
    }
}

function drawFlowers() {
    for (const f of gs.flowers.values()) {
        const cx = f.x * CELL + CELL / 2, cy = f.y * CELL + CELL / 2;
        const t = REDUCED_MOTION ? 1 : Math.min(1, (gs.clock - f.born) / FLOWER_BLOOM_MS);
        const s = 1 - Math.pow(1 - t, 3);               // ease-out bloom
        let a = 0.85;
        if (f.until !== null) a *= Math.min(1, (f.until - gs.clock) / 2000);
        if (a <= 0.02 || s <= 0.02) continue;
        const pr = 4.2 * s, off = 4.2 * s;
        ctx.globalAlpha = a;
        ctx.fillStyle = f.col;
        for (let i = 0; i < 5; i++) {
            const ang = i * 1.2566 + (f.x + f.y) * 0.3;
            ctx.beginPath();
            ctx.ellipse(cx + Math.cos(ang) * off, cy + Math.sin(ang) * off, pr, pr * 0.7, ang, 0, Math.PI * 2);
            ctx.fill();
        }
        ctx.fillStyle = '#fde68a';
        ctx.beginPath(); ctx.arc(cx, cy, 2.4 * s, 0, Math.PI * 2); ctx.fill();
    }
    ctx.globalAlpha = 1;
}

// ─── Mushroom Food ───────────────────────────────────────────────────────────

/**
 * Draw a cute 2D mushroom at canvas coords (cx, cy).
 * `m` is an index into MUSHROOMS or a colour object (golden, moon).
 * Uses a single shadowBlur call only for the cap glow.
 */
function drawMushroom(cx, cy, m, frame, scale = 1) {
    if (typeof m === 'number') m = MUSHROOMS[m];
    const sc = CELL * 0.42 * scale;              // scale unit
    const pulse = 1 + 0.1 * Math.sin(frame * 0.1);

    ctx.save();
    ctx.translate(cx, cy + sc * 0.25);
    ctx.scale(pulse, pulse);

    // ── Stem ──
    ctx.fillStyle = m.stem;
    ctx.beginPath();
    ctx.roundRect(-sc*0.28, -sc*0.05, sc*0.56, sc*0.75, sc*0.18);
    ctx.fill();
    // stem highlight stripe
    ctx.fillStyle = 'rgba(255,255,255,0.28)';
    ctx.beginPath();
    ctx.roundRect(-sc*0.1, sc*0.02, sc*0.1, sc*0.5, sc*0.05);
    ctx.fill();

    // ── Cap underside ──
    ctx.fillStyle = m.under;
    ctx.beginPath();
    ctx.ellipse(0, -sc*0.05, sc*0.98, sc*0.22, 0, 0, Math.PI);
    ctx.fill();

    // ── Cap dome (one shadowBlur per mushroom, cheap) ──
    ctx.shadowColor = m.glow;
    ctx.shadowBlur  = 14;
    ctx.fillStyle   = m.cap;
    ctx.beginPath();
    ctx.moveTo(-sc, -sc*0.05);
    ctx.bezierCurveTo(-sc, -sc*1.55, sc, -sc*1.55, sc, -sc*0.05);
    ctx.closePath();
    ctx.fill();
    ctx.shadowBlur = 0;

    // Cap highlight (soft ellipse near top)
    ctx.fillStyle = 'rgba(255,255,255,0.22)';
    ctx.beginPath();
    ctx.ellipse(-sc*0.18, -sc*0.82, sc*0.38, sc*0.22, -0.5, 0, Math.PI*2);
    ctx.fill();

    if (m === MOON_MUSH) {
        // A crescent moon on the cap instead of spots
        ctx.fillStyle = '#fef9c3';
        ctx.beginPath(); ctx.arc(0, -sc * 0.55, sc * 0.34, 0, Math.PI * 2); ctx.fill();
        ctx.fillStyle = m.cap;
        ctx.beginPath(); ctx.arc(sc * 0.14, -sc * 0.63, sc * 0.3, 0, Math.PI * 2); ctx.fill();
    } else {
        // ── White spots ──
        ctx.fillStyle = m.spot;
        const spots = [[0,-0.72],[-0.48,-0.42],[0.48,-0.42],[-0.12,-0.3],[0.28,-0.18]];
        for (const [sx,sy] of spots) {
            ctx.beginPath();
            ctx.ellipse(sx*sc, sy*sc, sc*0.115, sc*0.09, sx*0.3, 0, Math.PI*2);
            ctx.fill();
        }
    }

    ctx.restore();
}

function drawFood(fx) {
    const f = gs.food;
    const cx = f.x*CELL+CELL/2, cy = f.y*CELL+CELL/2;
    if (f.kind === 'golden') {
        const left = GOLDEN_LIFE_MS - (gs.clock - f.spawnedAt);
        if (!REDUCED_MOTION && left < 1500 && Math.floor(gs.frame / 6) % 2 === 0) return;
        drawMushroom(cx, cy, GOLDEN_MUSH, fx, 1.08);
        // two little glints
        ctx.fillStyle = 'rgba(255,251,235,0.9)';
        const tw = REDUCED_MOTION ? 0 : fx * 0.05;
        for (let i = 0; i < 2; i++) {
            const a = tw + i * Math.PI;
            ctx.beginPath(); ctx.arc(cx + Math.cos(a) * 12, cy - 4 + Math.sin(a) * 8, 1.6, 0, Math.PI * 2); ctx.fill();
        }
    } else {
        drawMushroom(cx, cy, f.mush, fx);
    }
}

function drawBerry(x, y) {
    const cx = x * CELL + CELL / 2, cy = y * CELL + CELL / 2;
    for (const [dx, dy] of [[-3, 2], [3, 2], [0, -3]]) {
        const g = ctx.createRadialGradient(cx + dx - 1.5, cy + dy - 1.5, 0.5, cx + dx, cy + dy, 5);
        g.addColorStop(0, '#e9d5ff'); g.addColorStop(1, '#7c3aed');
        ctx.fillStyle = g;
        ctx.beginPath(); ctx.arc(cx + dx, cy + dy, 4.6, 0, Math.PI * 2); ctx.fill();
    }
    ctx.fillStyle = '#22c55e';
    ctx.beginPath(); ctx.ellipse(cx + 3, cy - 8, 4, 1.8, -0.5, 0, Math.PI * 2); ctx.fill();
}

function drawExtras(fx) {
    if (gs.moon) {
        const left = MOON_LIFE_MS - (gs.clock - gs.moon.born);
        if (REDUCED_MOTION || left > 2000 || Math.floor(gs.frame / 6) % 2) {
            drawMushroom(gs.moon.x*CELL+CELL/2, gs.moon.y*CELL+CELL/2, MOON_MUSH, fx);
        }
    }
    if (gs.berries) {
        const b = gs.berries;
        // A faint path joins the trail so it reads as one group.
        const left = b.cells.filter(c => !c.got);
        if (left.length > 1) {
            ctx.strokeStyle = 'rgba(196,181,253,0.35)';
            ctx.lineWidth = 3; ctx.lineCap = 'round';
            ctx.beginPath();
            left.forEach((c, i) => {
                const px = c.x * CELL + CELL / 2, py = c.y * CELL + CELL / 2;
                if (i === 0) ctx.moveTo(px, py); else ctx.lineTo(px, py);
            });
            ctx.stroke();
        }
        for (const c of left) drawBerry(c.x, c.y);
    }
}

// ─── Power-Up Mushroom (trippy glow) ─────────────────────────────────────────

function drawPowerupMushroom(cx, cy, typeIdx, frame) {
    const def   = POWERUP_TYPES[typeIdx];
    const sc    = CELL * 0.46;
    const pulse = 1 + 0.14 * Math.sin(frame * 0.12);
    const age   = gs.powerup ? gs.clock - gs.powerup.spawnedAt : 0;

    // Blink when about to despawn (last 3 seconds)
    const timeLeft = POWERUP_DESPAWN_MS - age;
    if (!REDUCED_MOTION && timeLeft < 3000 && Math.floor(gs.frame / 6) % 2 === 0) return;

    ctx.save();
    ctx.translate(cx, cy + sc * 0.25);
    ctx.scale(pulse, pulse);

    // Outer glow rings
    const ringPhase = frame * 0.08;
    for (let r = 3; r >= 1; r--) {
        const ringR = sc * (1.2 + r * 0.5) + Math.sin(ringPhase + r) * 4;
        const alpha = 0.08 + 0.04 * Math.sin(ringPhase + r * 2);
        ctx.beginPath();
        ctx.arc(0, -sc * 0.3, ringR, 0, Math.PI * 2);
        ctx.fillStyle = rgba(def.glow, alpha);
        ctx.fill();
    }

    // Stem
    ctx.fillStyle = '#f5ead7';
    ctx.beginPath();
    ctx.roundRect(-sc * 0.28, -sc * 0.05, sc * 0.56, sc * 0.75, sc * 0.18);
    ctx.fill();
    ctx.fillStyle = 'rgba(255,255,255,0.28)';
    ctx.beginPath();
    ctx.roundRect(-sc * 0.1, sc * 0.02, sc * 0.1, sc * 0.5, sc * 0.05);
    ctx.fill();

    // Cap underside
    ctx.fillStyle = rgba(def.color, 0.7);
    ctx.beginPath();
    ctx.ellipse(0, -sc * 0.05, sc * 0.98, sc * 0.22, 0, 0, Math.PI);
    ctx.fill();

    // Cap dome with rainbow-shifting gradient
    const rainbowIdx = Math.floor(frame * 0.06) % POWERUP_RAINBOW.length;
    const blend = 0.5 + 0.5 * Math.sin(frame * 0.06);

    ctx.shadowColor = def.glow;
    ctx.shadowBlur  = 18 + 6 * Math.sin(frame * 0.1);

    const capGrad = ctx.createLinearGradient(-sc, -sc * 1.2, sc, -sc * 0.2);
    capGrad.addColorStop(0, def.color);
    capGrad.addColorStop(blend, POWERUP_RAINBOW[rainbowIdx]);
    capGrad.addColorStop(1, def.glow);
    ctx.fillStyle = capGrad;
    ctx.beginPath();
    ctx.moveTo(-sc, -sc * 0.05);
    ctx.bezierCurveTo(-sc, -sc * 1.55, sc, -sc * 1.55, sc, -sc * 0.05);
    ctx.closePath();
    ctx.fill();
    ctx.shadowBlur = 0;

    // Cap highlight
    ctx.fillStyle = 'rgba(255,255,255,0.3)';
    ctx.beginPath();
    ctx.ellipse(-sc * 0.18, -sc * 0.82, sc * 0.38, sc * 0.22, -0.5, 0, Math.PI * 2);
    ctx.fill();

    // Pulsing sparkle spots
    ctx.fillStyle = 'rgba(255,255,255,0.7)';
    const spots = [[0, -0.72], [-0.48, -0.42], [0.48, -0.42]];
    for (const [sx, sy] of spots) {
        const spotAlpha = 0.7 + 0.3 * Math.sin(frame * 0.15 + sx * 5);
        ctx.globalAlpha = spotAlpha;
        ctx.beginPath();
        ctx.arc(sx * sc, sy * sc, sc * 0.1, 0, Math.PI * 2);
        ctx.fill();
    }
    ctx.globalAlpha = 1;

    ctx.restore();

    // Orbiting particles (world space)
    for (let i = 0; i < 4; i++) {
        const angle = frame * 0.04 + i * (Math.PI / 2);
        const orbitR = sc * 1.8;
        const px = cx + Math.cos(angle) * orbitR;
        const py = (cy + sc * 0.25 - sc * 0.3) + Math.sin(angle) * orbitR * 0.6;
        const sparkAlpha = 0.5 + 0.3 * Math.sin(frame * 0.1 + i);
        ctx.beginPath();
        ctx.arc(px, py, 2, 0, Math.PI * 2);
        ctx.fillStyle = rgba(POWERUP_RAINBOW[(i + rainbowIdx) % POWERUP_RAINBOW.length], sparkAlpha);
        ctx.fill();
    }

    // Power-up type icon floating above
    ctx.font = '12px system-ui';
    ctx.textAlign = 'center';
    ctx.globalAlpha = 0.6 + 0.3 * Math.sin(frame * 0.08);
    ctx.fillText(def.icon, cx, Math.max(12, cy - sc * 1.6));
    ctx.globalAlpha = 1;
}

// ─── Caterpillar ─────────────────────────────────────────────────────────────

/**
 * Draw small "hairs" radiating from segment edge.
 * Uses deterministic angles (seeded by segIdx) so they don't flicker.
 * NO shadowBlur here – pure stroke lines for performance.
 */
function drawHairs(cx, cy, r, color, segIdx) {
    const COUNT   = 9;
    const HAIR    = 4.5;
    const GOLDEN  = 2.399; // golden angle radians

    ctx.strokeStyle = rgba(color, 0.52);
    ctx.lineWidth   = 0.9;
    ctx.lineCap     = 'round';

    for (let i = 0; i < COUNT; i++) {
        const angle = i * GOLDEN + segIdx * 1.1;
        const cos   = Math.cos(angle);
        const sin   = Math.sin(angle);
        ctx.beginPath();
        ctx.moveTo(cx + cos * (r - 0.5), cy + sin * (r - 0.5));
        ctx.lineTo(cx + cos * (r + HAIR),  cy + sin * (r + HAIR));
        ctx.stroke();
    }
}

/**
 * Draw one fuzzy segment at pixel coords (cx,cy).
 * Halos are transparent circles (no shadowBlur). Only the HEAD gets
 * a single shadowBlur call.
 */
function drawSegment(cx, cy, color, isHead, dirIdx, scale = 1) {
    const r = (isHead ? CELL*0.48 : CELL*0.42) * scale;

    // ── Fuzzy halo layers (NO shadowBlur, just alpha circles) ──
    const halos = [[3.0, 0.07],[2.2, 0.10],[1.4, 0.14]];
    for (const [mult, alpha] of halos) {
        ctx.beginPath();
        ctx.arc(cx, cy, r + mult*2.5*scale, 0, Math.PI*2);
        ctx.fillStyle = rgba(color, alpha);
        ctx.fill();
    }

    // ── Main body circle (one shadowBlur only on head) ──
    if (isHead) {
        if (gs.activePowers.length > 0) {
            ctx.shadowColor = POWERUP_TYPES[gs.activePowers[0].type].glow;
            ctx.shadowBlur = 24;
        } else {
            ctx.shadowColor = color;
            ctx.shadowBlur = 16;
        }
    }

    const grad = ctx.createRadialGradient(cx-r*0.32, cy-r*0.32, r*0.08, cx, cy, r);
    grad.addColorStop(0, lighten(color, 0.55));
    grad.addColorStop(0.65, color);
    grad.addColorStop(1, rgba(color, 0.88));

    ctx.beginPath();
    ctx.arc(cx, cy, r, 0, Math.PI*2);
    ctx.fillStyle = grad;
    ctx.fill();

    if (isHead) { ctx.shadowBlur = 0; }

    // Specular shine
    ctx.beginPath();
    ctx.arc(cx - r*0.3, cy - r*0.3, r*0.2, 0, Math.PI*2);
    ctx.fillStyle = 'rgba(255,255,255,0.38)';
    ctx.fill();

    // Hairs
    drawHairs(cx, cy, r, color, isHead ? 0 : cx * 7 + cy * 13);

    if (isHead) drawFace(cx, cy, r, dirIdx);
}

/** Direction index: 0=right 1=left 2=up 3=down */
const EYE_OFF = {
    0: [[ 0.28,-0.38],[ 0.28, 0.38]],
    1: [[-0.28,-0.38],[-0.28, 0.38]],
    2: [[-0.38,-0.28],[ 0.38,-0.28]],
    3: [[-0.38, 0.28],[ 0.38, 0.28]],
};
const ANT_OFF = {
    0: [[ 0.55,-0.7],[ 0.55, 0.7]],
    1: [[-0.55,-0.7],[-0.55, 0.7]],
    2: [[-0.7,-0.55],[ 0.7,-0.55]],
    3: [[-0.7, 0.55],[ 0.7, 0.55]],
};

function drawFace(cx, cy, r, dirIdx) {
    const eyes = EYE_OFF[dirIdx] || EYE_OFF[0];
    const ants = ANT_OFF[dirIdx] || ANT_OFF[0];

    // Antennae (thin curves, no blur)
    ctx.lineWidth   = 1.4;
    ctx.lineCap     = 'round';
    ctx.strokeStyle = 'rgba(255,255,255,0.62)';

    for (const [ax, ay] of ants) {
        const ex  = cx + ax*r;
        const ey  = cy + ay*r;
        const mid = { x: cx + ax*r*0.55, y: cy + ay*r*0.55 };
        ctx.beginPath();
        ctx.moveTo(mid.x, mid.y);
        ctx.quadraticCurveTo(ex, ey, ex + ax*r*0.28, ey + ay*r*0.22);
        ctx.stroke();
        // Antenna tip dot (tiny, no blur)
        ctx.beginPath();
        ctx.arc(ex + ax*r*0.28, ey + ay*r*0.22, 2.4, 0, Math.PI*2);
        ctx.fillStyle = '#f9a8d4';
        ctx.fill();
    }

    // Eyes
    for (const [ex, ey] of eyes) {
        const ecx = cx + ex*r;
        const ecy = cy + ey*r;
        // white
        ctx.beginPath();
        ctx.arc(ecx, ecy, 3.8, 0, Math.PI*2);
        ctx.fillStyle = '#fff';
        ctx.fill();
        // pupil
        ctx.beginPath();
        ctx.arc(ecx+0.8, ecy+0.8, 2.0, 0, Math.PI*2);
        ctx.fillStyle = '#1e0933';
        ctx.fill();
        // shine
        ctx.beginPath();
        ctx.arc(ecx-0.5, ecy-0.5, 0.85, 0, Math.PI*2);
        ctx.fillStyle = '#fff';
        ctx.fill();
    }
}

/**
 * Draw smooth connection between adjacent segments.
 * Uses the INTERPOLATED positions (rx/ry) passed in.
 * No shadowBlur — uses lineWidth + alpha for a soft join.
 */
function drawConnections(positions, cols, width = CELL - 10) {
    if (positions.length < 2) return;
    ctx.lineCap = 'round';

    for (let i = 0; i < positions.length-1; i++) {
        const [ax, ay] = positions[i];
        const [bx, by] = positions[i+1];
        // A segment that just came through a portal or a wrap is far from the
        // one ahead of it: no join is drawn across the board.
        if (Math.abs(ax - bx) + Math.abs(ay - by) > CELL * 1.5) continue;
        const colA = cols[i   % cols.length];
        const colB = cols[(i+1)% cols.length];

        const grad = ctx.createLinearGradient(ax, ay, bx, by);
        grad.addColorStop(0, rgba(colA, 0.82));
        grad.addColorStop(1, rgba(colB, 0.82));

        ctx.beginPath();
        ctx.moveTo(ax, ay);
        ctx.lineTo(bx, by);
        ctx.strokeStyle = grad;
        ctx.lineWidth   = width;
        ctx.stroke();
    }
}

/** Butterfly wings around the head, flapping (held still with reduced motion). */
function drawWings(cx, cy, dirIdx, cols) {
    const angle = [0, Math.PI, -Math.PI / 2, Math.PI / 2][dirIdx];
    const flap = REDUCED_MOTION ? 0.85 : 0.55 + 0.45 * Math.abs(Math.sin(gs.frame * 0.22));
    ctx.save();
    ctx.translate(cx, cy);
    ctx.rotate(angle);
    for (const side of [-1, 1]) {
        ctx.save();
        ctx.scale(1, side * flap);
        // hind wing (behind the fore wing)
        let g = ctx.createRadialGradient(-15, 10, 1, -15, 12, 13);
        g.addColorStop(0, lighten(cols[2], 0.45)); g.addColorStop(1, rgba(cols[3], 0.92));
        ctx.fillStyle = g;
        ctx.beginPath(); ctx.ellipse(-16, 12, 9, 11, -0.45, 0, Math.PI * 2); ctx.fill();
        // fore wing
        g = ctx.createRadialGradient(-2, 10, 2, -2, 15, 20);
        g.addColorStop(0, lighten(cols[0], 0.55)); g.addColorStop(1, rgba(cols[1], 0.92));
        ctx.fillStyle = g;
        ctx.beginPath(); ctx.ellipse(-3, 16, 11, 16, 0.35, 0, Math.PI * 2); ctx.fill();
        // wing edge and spots
        ctx.strokeStyle = 'rgba(255,255,255,0.55)';
        ctx.lineWidth = 1;
        ctx.stroke();
        ctx.fillStyle = 'rgba(255,255,255,0.8)';
        ctx.beginPath(); ctx.arc(-1, 21, 2.6, 0, Math.PI * 2); ctx.fill();
        ctx.beginPath(); ctx.arc(-5, 12, 1.6, 0, Math.PI * 2); ctx.fill();
        ctx.beginPath(); ctx.arc(-17, 15, 1.8, 0, Math.PI * 2); ctx.fill();
        ctx.restore();
    }
    ctx.restore();
}

/**
 * Render the full snake using interpolated (smooth) positions.
 * @param {number} progress  0→1 fraction between last tick and now
 */
function drawSnake(progress) {
    const { snake, dir } = gs;
    if (!snake.length) return;
    const cols = segCols();

    const dirIdx =
        dir.x === 1 ? 0 : dir.x === -1 ? 1 :
        dir.y === -1 ? 2 : 3;

    // Build interpolated pixel positions for all segments
    const pos = snake.map(s => [
        lerp(s.px, s.x, progress) * CELL + CELL/2,
        lerp(s.py, s.y, progress) * CELL + CELL/2,
    ]);

    // Power-up visual modifiers
    const isGhost = hasPower('ghost');
    const isSpeed = hasPower('speed');
    const isWrap  = hasPower('wrap');
    const flying  = gs.morph && gs.morph.stage === 'fly';
    const cocoon  = gs.morph && gs.morph.stage === 'cocoon';

    // Ghost: semi-transparent snake
    if (isGhost) ctx.globalAlpha = 0.55;

    // Speed: golden afterimage halo
    if (isSpeed) {
        const prevAlpha = ctx.globalAlpha;
        ctx.globalAlpha = 0.15;
        for (let i = snake.length - 1; i >= 0; i--) {
            const r = i === 0 ? CELL * 0.48 : CELL * 0.42;
            ctx.beginPath();
            ctx.arc(pos[i][0], pos[i][1], r + 4, 0, Math.PI * 2);
            ctx.fillStyle = rgba('#facc15', 0.2);
            ctx.fill();
        }
        ctx.globalAlpha = prevAlpha;
    }

    // Butterfly: a soft shadow on the ground shows it is flying over things
    if (flying) {
        ctx.fillStyle = 'rgba(0,0,0,0.22)';
        for (let i = 0; i < pos.length; i += 2) {
            ctx.beginPath(); ctx.ellipse(pos[i][0] + 4, pos[i][1] + 7, 7, 3, 0, 0, Math.PI * 2); ctx.fill();
        }
    }

    const scale = flying ? 0.72 : 1;

    // 1. Connections (behind everything)
    drawConnections(pos, cols, flying ? CELL - 15 : CELL - 10);

    // 2. Segments tail→head so head renders on top (the butterfly's wings go
    //    between the body and the head)
    for (let i = snake.length-1; i >= 1; i--) {
        drawSegment(pos[i][0], pos[i][1], cols[i % cols.length], false, dirIdx, scale);
    }
    if (flying) drawWings(pos[0][0], pos[0][1], dirIdx, cols);
    drawSegment(pos[0][0], pos[0][1], cols[0], true, dirIdx, 1);

    // Cocoon: wrapped in silk, glowing
    if (cocoon) {
        const glow = REDUCED_MOTION ? 0.55 : 0.4 + 0.3 * Math.abs(Math.sin(gs.frame * 0.3));
        for (let i = 0; i < pos.length; i++) {
            ctx.beginPath();
            ctx.arc(pos[i][0], pos[i][1], CELL * 0.5, 0, Math.PI * 2);
            ctx.fillStyle = `rgba(255,250,240,${glow.toFixed(2)})`;
            ctx.fill();
        }
    }

    // Wrap: green pulsing ring on each segment
    if (isWrap) {
        const ringAlpha = 0.25 + 0.15 * Math.sin(gs.frame * 0.1);
        for (let i = 0; i < pos.length; i++) {
            const r = i === 0 ? CELL * 0.48 : CELL * 0.42;
            ctx.beginPath();
            ctx.arc(pos[i][0], pos[i][1], r + 3, 0, Math.PI * 2);
            ctx.strokeStyle = rgba('#34d399', ringAlpha);
            ctx.lineWidth = 1.5;
            ctx.stroke();
        }
    }

    ctx.globalAlpha = 1;
}

// ─── The world: what blocks and what is free ────────────────────────────────

function lilyAt(x, y)    { return gs.lilies.some(l => l.x === x && l.y === y); }
function crystalAt(x, y) { return gs.crystals.some(c => c.x === x && c.y === y); }
function snailAt(x, y)   { return !!gs.snail && gs.snail.x === x && gs.snail.y === y; }
function snakeAt(x, y, from = 0) {
    for (let i = from; i < gs.snake.length; i++) if (gs.snake[i].x === x && gs.snake[i].y === y) return true;
    return false;
}
function portalAt(x, y) {
    if (!gs.level) return null;
    for (const p of gs.level.portals) {
        if (p.a.x === x && p.a.y === y) return p.b;
        if (p.b.x === x && p.b.y === y) return p.a;
    }
    return null;
}
/** A cell the caterpillar cannot enter: stones, hedges, rocks, clouds, lily pads, crystals. */
function isSolid(x, y) {
    if (!gs.level) return false;
    return gs.level.grid[y * GRID + x] !== 0 || lilyAt(x, y) || crystalAt(x, y);
}
function itemAt(x, y) {
    if (gs.food.x === x && gs.food.y === y) return true;
    if (gs.moon && gs.moon.x === x && gs.moon.y === y) return true;
    if (gs.powerup && gs.powerup.x === x && gs.powerup.y === y) return true;
    if (gs.berries && gs.berries.cells.some(c => !c.got && c.x === x && c.y === y)) return true;
    return false;
}
/** Free for something new to appear: nothing solid, no snake, item, snail or portal. */
function isFree(x, y) {
    return inside(x, y) && !isSolid(x, y) && !snakeAt(x, y) && !itemAt(x, y) && !snailAt(x, y) && !portalAt(x, y);
}
/** A random free cell; `awayFromHead` keeps it 3+ cells from the head and off its path. */
function freeCell(awayFromHead = false) {
    const h = gs.snake[0];
    const ok = (x, y) => {
        if (!isFree(x, y)) return false;
        if (awayFromHead && h) {
            if (Math.max(Math.abs(x - h.x), Math.abs(y - h.y)) <= 2) return false;
            for (let s = 1; s <= 4; s++) if (h.x + gs.dir.x * s === x && h.y + gs.dir.y * s === y) return false;
        }
        return true;
    };
    for (let t = 0; t < 200; t++) {
        const x = rndInt(GRID), y = rndInt(GRID);
        if (ok(x, y)) return { x, y };
    }
    const all = [];
    for (let y = 0; y < GRID; y++) for (let x = 0; x < GRID; x++) if (ok(x, y)) all.push({ x, y });
    return all.length ? all[rndInt(all.length)] : null;
}

// ─── Game Logic ──────────────────────────────────────────────────────────────

/** Place the mushroom. Outside Classic about 8% of them are golden. */
function placeFood(allowGolden = true) {
    gs.food = { x: -1, y: -1, mush: 0, kind: 'normal', spawnedAt: gs.clock };
    const c = freeCell();
    if (!c) return;
    const golden = allowGolden && gs.mode !== 'classic' && Math.random() < GOLDEN_CHANCE;
    gs.food = { x: c.x, y: c.y, mush: rndInt(MUSHROOMS.length), kind: golden ? 'golden' : 'normal', spawnedAt: gs.clock };
}

/** Moon mushrooms (length over 12) and berry trails, now and then. */
function trySpawnExtras() {
    if (gs.mode === 'classic') return;
    if (gs.clock - gs.lastExtraAt < EXTRA_EVERY_MS) return;
    gs.lastExtraAt = gs.clock;
    if (!gs.moon && gs.snake.length >= MOON_MIN_LENGTH && Math.random() < 0.45) {
        const c = freeCell(true);
        if (c) { gs.moon = { x: c.x, y: c.y, born: gs.clock }; return; }
    }
    if (!gs.berries && Math.random() < 0.4) {
        for (let t = 0; t < 30; t++) {
            const c = freeCell(true);
            if (!c) break;
            const [dx, dy] = Math.random() < 0.5 ? [1, 0] : [0, 1];
            const cells = [0, 1, 2].map(i => ({ x: c.x + dx * i, y: c.y + dy * i, got: false }));
            if (cells.every(b => isFree(b.x, b.y))) {
                gs.berries = { cells, born: gs.clock, first: null };
                return;
            }
        }
    }
}

function updateExtras() {
    if (gs.food.kind === 'golden' && gs.clock - gs.food.spawnedAt > GOLDEN_LIFE_MS) {
        placeFood(false);
    }
    if (gs.moon && gs.clock - gs.moon.born > MOON_LIFE_MS) gs.moon = null;
    const b = gs.berries;
    if (b) {
        const late = b.first !== null && gs.clock - b.first > BERRY_WINDOW_MS;
        const stale = b.first === null && gs.clock - b.born > BERRY_LIFE_MS;
        if (late || stale) {
            if (late) spawnFloat(b.cells[0].x * CELL, b.cells[0].y * CELL, 'Berries wilted', '#c4b5fd');
            gs.berries = null;
        }
    }
}

// ─── Power-Up Logic ─────────────────────────────────────────────────────────

function hasPower(id) {
    return gs.activePowers.some(p => POWERUP_TYPES[p.type].id === id);
}

function recalcSpeedMultiplier() {
    gs.speedMultiplier = (hasPower('speed') ? SPEED_MULTIPLIER : 1) * (hasPower('slowmo') ? SLOWMO_MULTIPLIER : 1);
}

function trySpawnPowerup() {
    if (gs.powerup) return;
    if (gs.clock - gs.lastPowerSpawn < POWERUP_SPAWN_INTERVAL) return;
    gs.lastPowerSpawn = gs.clock;
    if (Math.random() > POWERUP_SPAWN_CHANCE) return;
    if (gs.eaten < 3) return;

    const c = freeCell(true);
    if (!c) return;
    const kinds = gs.mode === 'classic' ? CLASSIC_POWERS : POWERUP_TYPES.length;
    gs.powerup = { x: c.x, y: c.y, type: rndInt(kinds), spawnedAt: gs.clock };
}

function updatePowerup() {
    if (gs.powerup && gs.clock - gs.powerup.spawnedAt > POWERUP_DESPAWN_MS) {
        const cx = gs.powerup.x * CELL + CELL / 2;
        const cy = gs.powerup.y * CELL + CELL / 2;
        spawnBurst(cx, cy, 8);
        gs.powerup = null;
    }
}

function updateActivePowers() {
    let changed = false;
    for (let i = gs.activePowers.length - 1; i >= 0; i--) {
        if (gs.clock >= gs.activePowers[i].expiresAt) {
            gs.activePowers.splice(i, 1);
            changed = true;
        }
    }
    if (changed) recalcSpeedMultiplier();
}

function collectPowerup() {
    const pu = gs.powerup;
    const def = POWERUP_TYPES[pu.type];
    const cx = pu.x * CELL + CELL / 2;
    const cy = pu.y * CELL + CELL / 2;

    spawnBurst(cx, cy, 24, POWERUP_RAINBOW);
    spawnFloat(cx, cy - CELL, def.icon + ' ' + def.label, def.color);

    // Refresh timer if same type already active, else add
    const existing = gs.activePowers.find(p => p.type === pu.type);
    if (existing) {
        existing.expiresAt = gs.clock + def.duration;
    } else {
        gs.activePowers.push({ type: pu.type, expiresAt: gs.clock + def.duration });
    }

    if (!meta.powers.includes(def.id)) {
        meta.powers.push(def.id);
        saveMeta();
        if (meta.powers.length >= POWERUP_TYPES.length) achieve('powers');
    }

    recalcSpeedMultiplier();
    gs.powerup = null;
}

/** Magnet: food within 4 cells slides one cell toward the head each step. */
function applyMagnet() {
    const h = gs.snake[0];
    const pull = (item) => {
        const dx = h.x - item.x, dy = h.y - item.y;
        const dist = Math.abs(dx) + Math.abs(dy);
        if (dist <= 1 || dist > MAGNET_RANGE) return;
        const steps = Math.abs(dx) >= Math.abs(dy)
            ? [[Math.sign(dx), 0], [0, Math.sign(dy)]]
            : [[0, Math.sign(dy)], [Math.sign(dx), 0]];
        for (const [sx, sy] of steps) {
            if (!sx && !sy) continue;
            const nx = item.x + sx, ny = item.y + sy;
            if (isFree(nx, ny)) { item.x = nx; item.y = ny; return; }
        }
    };
    pull(gs.food);
    if (gs.moon) pull(gs.moon);
    if (gs.berries) for (const c of gs.berries.cells) if (!c.got) pull(c);
}

// ─── Combos, scoring, achievements, petals ──────────────────────────────────

/** Combo 0-1 x1, 2-3 x2, 4-5 x3, 6-7 x4, 8+ x5 */
function comboMultiplier(combo = gs.combo) {
    return combo >= 8 ? 5 : combo >= 6 ? 4 : combo >= 4 ? 3 : combo >= 2 ? 2 : 1;
}

function achieve(id) {
    if (meta.achievements[id]) return false;
    const a = achievementById(id);
    if (!a) return false;
    meta.achievements[id] = todayKey();
    saveMeta();
    gs.runUnlocks.push(a.name);
    announce(`Dream Journal: ${a.name} unlocked. ${a.desc}`);
    showBanner(`${a.icon} ${a.name}`);
    return true;
}

/** Petals: floor(score / 10) + flowers grown, banked as they are earned. */
function awardPetals() {
    const fromScore = Math.floor(gs.score / 10) - Math.floor(gs.bankedScore / 10);
    const fromFlowers = gs.flowersGrown - gs.bankedFlowers;
    const earned = Math.max(0, fromScore) + Math.max(0, fromFlowers);
    gs.bankedScore = gs.score;
    gs.bankedFlowers = gs.flowersGrown;
    if (earned > 0) {
        meta.petals += earned;
        meta.petalsTotal += earned;
        meta.stats.flowers += Math.max(0, fromFlowers);
        gs.runPetals += earned;
    }
    if (meta.petalsTotal >= 1000) achieve('petals1000');
    saveMeta();
    updateStrip();
    return earned;
}

function addScore(pts, cx, cy, label = null, color = '#f9a8d4') {
    gs.score += pts;
    elScore.textContent = gs.score;
    recordBest();
    spawnFloat(cx, cy - CELL, label || `+${pts}`, color);
    if (gs.mode === 'daily' && !gs.goalReached && gs.score >= gs.goalScore) {
        gs.goalReached = true;
        showBanner('🌙 Dream goal reached');
        announce(`Daily Dream goal of ${gs.goalScore} reached.`);
    }
}

/** A mushroom (normal, golden or moon) was eaten at (x, y). */
function eatMushroom(kind, x, y) {
    const { snake } = gs;
    const cx = x * CELL + CELL / 2, cy = y * CELL + CELL / 2;
    gs.eaten++;
    meta.stats.mushrooms++;
    achieve('first');

    if (gs.mode === 'classic') {
        // v1 rules: one point per mushroom, no combos.
        addScore(1, cx, cy, '+1');
        spawnBurst(cx, cy, 16);
        const tail = snake[snake.length-1];
        snake.push({ x:tail.x, y:tail.y, px:tail.px, py:tail.py });
        plantFlower(x, y);
        updateStrip();
        return;
    }

    gs.combo = gs.clock - gs.lastEatAt <= COMBO_WINDOW_MS ? gs.combo + 1 : 1;
    gs.lastEatAt = gs.clock;
    const mult = comboMultiplier();
    if (mult >= 5) achieve('combo5');
    const flyBonus = gs.morph && gs.morph.stage === 'fly' ? 2 : 1;
    const base = kind === 'golden' ? 50 : kind === 'moon' ? 5 : 10;
    const pts = base * mult * flyBonus;
    const color = kind === 'golden' ? '#fde047' : kind === 'moon' ? '#c7d2fe' : '#f9a8d4';
    addScore(pts, cx, cy, mult > 1 ? `+${pts} x${mult}` : `+${pts}`, color);
    spawnBurst(cx, cy, kind === 'golden' ? 26 : 16, kind === 'golden' ? ['#fde047', '#facc15', '#fffbeb'] : null);

    if (kind === 'moon') {
        // Shrink by three, never below three segments.
        snake.length = Math.max(3, snake.length - 3);
        achieve('moon');
    } else {
        const tail = snake[snake.length-1];
        snake.push({ x:tail.x, y:tail.y, px:tail.px, py:tail.py });
    }
    if (kind === 'golden') achieve('golden');
    plantFlower(x, y);
    updateStrip();
}

function eatBerry(cell) {
    const b = gs.berries;
    cell.got = true;
    if (b.first === null) b.first = gs.clock;
    const cx = cell.x * CELL + CELL / 2, cy = cell.y * CELL + CELL / 2;
    spawnBurst(cx, cy, 8, ['#c4b5fd', '#a855f7', '#e9d5ff']);
    const fly = gs.morph && gs.morph.stage === 'fly' ? 2 : 1;
    if (b.cells.every(c => c.got)) {
        const bonus = (5 + BERRY_BONUS) * fly;
        addScore(bonus, cx, cy, `Berry trail +${bonus}`, '#d8b4fe');
        achieve('berries');
        gs.berries = null;
    } else {
        addScore(5 * fly, cx, cy, `+${5 * fly}`, '#d8b4fe');
    }
}

/** Butterfly at length 20, 40, 60 … (every mode but Classic). */
function checkMorph() {
    if (gs.mode === 'classic' || gs.morph) return;
    if (gs.snake.length >= gs.nextMeta) {
        gs.nextMeta += META_EVERY;
        gs.morph = { stage: 'cocoon', until: gs.clock + COCOON_MS };
        const h = gs.snake[0];
        spawnBurst(h.x * CELL + CELL / 2, h.y * CELL + CELL / 2, 20, ['#ffffff', '#fef3c7', '#fbcfe8']);
    }
}

function updateMorph() {
    const m = gs.morph;
    if (!m || gs.clock < m.until) return;
    if (m.stage === 'cocoon') {
        m.stage = 'fly';
        m.until = gs.clock + BUTTERFLY_MS;
        gs.butterflies++;
        meta.stats.butterflies++;
        if (!achieve('butterfly')) {
            showBanner('🦋 Butterfly!');
            announce('You became a butterfly: fly over everything, points doubled for 8 seconds.');
        }
        const h = gs.snake[0];
        spawnFloat(h.x * CELL + CELL / 2, h.y * CELL, '🦋 x2', '#fbcfe8');
    } else {
        // Land only on a clear cell, so the caterpillar is never inside a stone.
        const h = gs.snake[0];
        if (isSolid(h.x, h.y) || snakeAt(h.x, h.y, 1)) { m.until = gs.clock + gs.moveMs; return; }
        gs.morph = null;
    }
}

// ─── Biome mechanics ────────────────────────────────────────────────────────

function updateSnail() {
    const s = gs.snail;
    if (!s || gs.clock < s.nextAt) return;
    s.nextAt = gs.clock + SNAIL_STEP_MS;
    // Mostly keeps crawling the way it faces; sometimes turns.
    const others = [[-s.dir, 0], [0, 1], [0, -1]].sort(() => Math.random() - 0.5);
    const dirs = Math.random() < 0.7 ? [[s.dir, 0], ...others] : [...others, [s.dir, 0]];
    for (const [dx, dy] of dirs) {
        const nx = s.x + dx, ny = s.y + dy;
        if (isFree(nx, ny)) {
            s.x = nx; s.y = ny;
            if (dx) s.dir = dx;
            return;
        }
    }
}

function updateLilies() {
    if (!gs.lilies.length || gs.clock < gs.nextLilyAt) return;
    gs.nextLilyAt = gs.clock + LILY_STEP_MS;
    for (const l of gs.lilies) {
        for (let attempt = 0; attempt < 2; attempt++) {
            const nx = l.x + l.dir;
            const blocked = !inside(nx, l.y) || gs.level.grid[l.y * GRID + nx] !== 0 || lilyAt(nx, l.y)
                || snakeAt(nx, l.y) || itemAt(nx, l.y) || snailAt(nx, l.y);
            if (!blocked) { l.x = nx; break; }
            l.dir = -l.dir;
        }
    }
}

function updateCrystals() {
    if (!gs.level || BIOMES[gs.level.biome]?.id !== 'cave') return;
    gs.crystals = gs.crystals.filter(c => gs.clock < c.dies);
    if (gs.clock < gs.nextCrystalAt) return;
    gs.nextCrystalAt = gs.clock + (gs.mode === 'journey' ? crystalEveryMs(gs.stage) : 3500);
    if (gs.crystals.length >= MAX_CRYSTALS) return;
    const c = freeCell(true);
    if (c) gs.crystals.push({ x: c.x, y: c.y, born: gs.clock, dies: gs.clock + CRYSTAL_LIFE_MS });
}

function bumpSnail() {
    const h = gs.snake[0];
    const lost = Math.min(2, gs.snake.length - 2);
    if (lost > 0) gs.snake.length -= lost;
    spawnFloat(h.x * CELL + CELL / 2, h.y * CELL, lost > 0 ? `🐌 -${lost}` : '🐌 boop', '#fde68a');
    // The snail is startled and crawls off somewhere else.
    const c = freeCell(true);
    if (c) { gs.snail.x = c.x; gs.snail.y = c.y; gs.snail.nextAt = gs.clock + SNAIL_STEP_MS * 2; }
    else gs.snail = null;
    updateStrip();
}

// ─── Movement ───────────────────────────────────────────────────────────────

function buildSnake() {
    const sx = Math.floor(GRID/2);
    const sy = Math.floor(GRID/2);
    return [
        {x:sx,   y:sy, px:sx,   py:sy},
        {x:sx-1, y:sy, px:sx-1, py:sy},
        {x:sx-2, y:sy, px:sx-2, py:sy},
    ];
}

/**
 * Discrete movement step (called every step time).
 *
 * Smooth trick: instead of unshift+pop, we CASCADE positions backward.
 * Each segment takes the previous position of the segment ahead of it.
 * This gives every segment a correct (px→x) pair to interpolate over.
 */
function tick() {
    if (gs.phase !== 'playing') return;

    const { snake } = gs;
    if (gs.dirQueue.length) gs.nextDir = gs.dirQueue.shift();
    gs.dir      = { ...gs.nextDir };
    gs.dirLocked = false;
    const flying = !!gs.morph;   // cocoon and butterfly pass over everything

    // 1. Save all current positions as "previous" BEFORE moving
    for (const s of snake) { s.px = s.x; s.py = s.y; }

    // 2. Compute new head position
    let nhx = snake[0].x + gs.dir.x;
    let nhy = snake[0].y + gs.dir.y;

    // 3. Collision: walls (Zen, the Wrap power-up and the butterfly wrap)
    if (!inside(nhx, nhy)) {
        if (gs.mode === 'zen' || hasPower('wrap') || flying) {
            nhx = ((nhx % GRID) + GRID) % GRID;
            nhy = ((nhy % GRID) + GRID) % GRID;
        } else {
            die(); return;
        }
    }

    // 4. Portals: come out of the twin, same direction
    const twin = portalAt(nhx, nhy);
    if (twin) {
        spawnBurst(nhx * CELL + CELL / 2, nhy * CELL + CELL / 2, 6, ['#f9a8d4', '#7dd3fc']);
        nhx = twin.x; nhy = twin.y;
    }

    // 5. Obstacles and the snail
    if (!flying && isSolid(nhx, nhy)) { die(); return; }
    if (!flying && snailAt(nhx, nhy)) bumpSnail();

    // 6. Collision: self (skip if ghost or flying, skip last tail — it cascades).
    //    Zen trims the tail behind the bite instead of ending the run.
    if (!flying && !hasPower('ghost')) {
        for (let i = 1; i < snake.length - 1; i++) {
            if (snake[i].x === nhx && snake[i].y === nhy) {
                if (gs.mode === 'zen') {
                    const lost = snake.length - i;
                    snake.length = i;
                    spawnFloat(nhx * CELL + CELL / 2, nhy * CELL, `✂ -${lost}`, '#c4b5fd');
                    updateStrip();
                    break;
                }
                die(); return;
            }
        }
    }

    // 7. CASCADE: each segment takes position of the one before it
    for (let i = snake.length-1; i > 0; i--) {
        snake[i].x = snake[i-1].x;
        snake[i].y = snake[i-1].y;
    }
    snake[0].x = nhx;
    snake[0].y = nhy;

    // Fix interpolation for wraps and portals (prevent lerp streak across board):
    // any segment that jumped more than one cell appears in place.
    for (const s of snake) {
        if (Math.abs(s.x - s.px) + Math.abs(s.y - s.py) > 1) { s.px = s.x; s.py = s.y; }
    }

    // Bloom: every cell passed plants a flower
    if (hasPower('bloom') && snake.length > 1) plantFlower(snake[1].x, snake[1].y);

    // 8. Eat
    const f = gs.food;
    if (nhx === f.x && nhy === f.y) {
        eatMushroom(f.kind, f.x, f.y);
        placeFood();
    }
    if (gs.moon && nhx === gs.moon.x && nhy === gs.moon.y) {
        const m = gs.moon;
        gs.moon = null;
        eatMushroom('moon', m.x, m.y);
    }
    if (gs.berries) {
        const cell = gs.berries.cells.find(c => !c.got && c.x === nhx && c.y === nhy);
        if (cell) eatBerry(cell);
    }

    // 9. Check power-up collection
    if (gs.powerup && nhx === gs.powerup.x && nhy === gs.powerup.y) collectPowerup();

    if (hasPower('magnet')) applyMagnet();

    checkMorph();
    if (gs.mode === 'zen' && snake.length >= 50) achieve('zen50');

    // 10. Journey: enough mushrooms clears the stage
    if (gs.mode === 'journey' && gs.eaten >= gs.goal) stageClear();
}

/** Update everything that moves on its own (only while playing). */
function updateWorld() {
    trySpawnPowerup();
    updatePowerup();
    updateActivePowers();
    trySpawnExtras();
    updateExtras();
    updateMorph();
    updateSnail();
    updateLilies();
    updateCrystals();
    updateFlowers();
    if (gs.combo > 0 && gs.clock - gs.lastEatAt > COMBO_WINDOW_MS) gs.combo = 0;
    if (gs.banner && gs.clock >= gs.banner.until) gs.banner = null;
}

// ─── Run endings ────────────────────────────────────────────────────────────

function shakeCanvas() {
    if (REDUCED_MOTION) return;
    canvasWrap.classList.remove('shaking');
    void canvasWrap.offsetWidth;
    canvasWrap.classList.add('shaking');
    setTimeout(() => canvasWrap.classList.remove('shaking'), 480);
}

function endOfRunBookkeeping() {
    gs.activePowers    = [];
    gs.speedMultiplier = 1;
    gs.powerup         = null;
    gs.morph           = null;
    awardPetals();
    meta.stats.runs++;
    saveMeta();
}

function die() {
    gs.phase = 'dead';
    endOfRunBookkeeping();
    const head = gs.snake[0];
    spawnBurst(head.x*CELL+CELL/2, head.y*CELL+CELL/2, 35);
    shakeCanvas();

    // Kept so a new run started within these 620 ms (Space/Enter) cancels it;
    // otherwise the stale "Oh No" overlay covered the new, running game.
    gs.deathOverlayTimer = setTimeout(() => showScreen('dead'), 620);
}

function stageClear() {
    gs.phase = 'clear';
    const i = gs.stage;
    endOfRunBookkeeping();
    if (i + 1 < STAGES.length && meta.unlocked < i + 1) meta.unlocked = i + 1;
    if (i + 1 < STAGES.length) { meta.startStage = i + 1; selectedStage = i + 1; }
    saveMeta();
    const biome = BIOMES[STAGES[i].biome];
    if (i === 2) achieve('meadow');
    if (i === 5) achieve('pond');
    if (i === 8) achieve('cave');
    if (i === STAGES.length - 1) achieve('journey');
    announce(`Stage ${stageLabel(i)}, ${biome.name}, cleared. Score ${gs.score}.`);
    // Celebration: the garden you grew sparkles.
    let n = 0;
    for (const f of gs.flowers.values()) {
        if (n++ > 12) break;
        spawnBurst(f.x * CELL + CELL / 2, f.y * CELL + CELL / 2, 4, FLOWER_COLS);
    }
    gs.deathOverlayTimer = setTimeout(() => showScreen(i === STAGES.length - 1 ? 'complete' : 'clear'), REDUCED_MOTION ? 300 : 1100);
}

/** Leave a run from the pause screen: petals are kept. */
function endRun() {
    const wasZen = gs.mode === 'zen';
    endOfRunBookkeeping();
    gs.phase = 'idle';
    showScreen('start', wasZen ? `Zen run: length ${gs.snake.length}, score ${gs.score}, +${gs.runPetals} petals.` : null);
}

// ─── Starting a run ─────────────────────────────────────────────────────────

function emptyLevel() { return parseLayout([], -1); }

/**
 * Start a run of `mode`. Journey takes a stage; `carry` keeps the score (the next
 * stage after a clear).
 */
function startRun(mode = selectedMode, stage = selectedStage, carry = false) {
    clearTimeout(gs.deathOverlayTimer);
    closePanel(false);
    const carried = carry ? gs.score : 0;
    gs.mode = mode;
    gs.stage = mode === 'journey' ? Math.max(0, Math.min(stage, meta.unlocked, STAGES.length - 1)) : 0;
    if (mode === 'journey') gs.level = buildStage(gs.stage);
    else if (mode === 'daily') gs.level = buildDaily(todayKey());
    else gs.level = emptyLevel();
    gs.moveMs = mode === 'journey' ? stageMoveMs(gs.stage) : MODE_MOVE_MS[mode];
    gs.goal = mode === 'journey' ? STAGE_GOALS[gs.stage] : 0;
    gs.goalScore = mode === 'daily' ? gs.level.goalScore : 0;
    gs.goalReached = false;

    meta.lastMode = mode;
    selectedMode = mode;
    saveMeta();

    hideOverlay();
    gs.phase      = 'playing';
    gs.screen     = null;
    gs.snake      = buildSnake();
    gs.dir        = {x:1,y:0};
    gs.nextDir    = {x:1,y:0};
    gs.dirQueue   = [];
    gs.score      = carried;
    gs.bankedScore = carried;
    gs.particles  = [];
    gs.floatTexts = [];
    gs.dirLocked  = false;
    gs.clock      = 0;
    gs.lastTs     = 0;
    gs.lastTick   = 0;
    gs.powerup        = null;
    gs.activePowers   = [];
    gs.lastPowerSpawn = 0;
    gs.speedMultiplier = 1;
    gs.eaten       = 0;
    gs.combo       = 0;
    gs.lastEatAt   = -1e9;
    gs.moon        = null;
    gs.berries     = null;
    gs.lastExtraAt = 0;
    gs.flowers     = new Map();
    gs.flowersGrown = 0;
    gs.bankedFlowers = 0;
    gs.runPetals   = 0;
    gs.runUnlocks  = [];
    gs.morph       = null;
    gs.nextMeta    = META_EVERY;
    gs.butterflies = 0;
    gs.banner      = null;
    const lv = gs.level;
    gs.snail   = lv.snail ? { x: lv.snail.x, y: lv.snail.y, dir: 1, nextAt: SNAIL_STEP_MS } : null;
    gs.lilies  = lv.lilies.map(l => ({ ...l }));
    gs.nextLilyAt = LILY_STEP_MS;
    gs.crystals = [];
    gs.nextCrystalAt = 2500;
    elScore.textContent = String(gs.score);
    elBest.textContent = bestFor(mode);
    elBestLabel.textContent = 'Best';
    placeFood(false);
    updateStrip();
    if (mode === 'journey') showBanner(`${BIOMES[lv.biome].icon} ${stageLabel(gs.stage)} · eat ${gs.goal}`);
    else if (mode === 'daily') showBanner(`${BIOMES[lv.biome].icon} Goal ${gs.goalScore}`);
    if (mode === 'daily') {
        const today = todayKey();
        if (!meta.dailyDays.includes(today)) { meta.dailyDays = [...meta.dailyDays, today].slice(-60); saveMeta(); }
        if (meta.dailyDays.length >= 3) achieve('daily3');
    }
    requestFrame();
}

/** v1 entry point, kept: starts what the start screen has selected. */
function startGame() { startRun(selectedMode, selectedStage); }

function resumeRun() {
    hideOverlay();
    gs.phase = 'playing';
    gs.screen = null;
    gs.lastTs = 0;
    requestFrame();
}

function pauseRun() {
    gs.phase = 'paused';
    showScreen('pause');
}

// ─── Run status strip ───────────────────────────────────────────────────────

function updateStrip() {
    const mode = gs.phase === 'idle' ? selectedMode : gs.mode;
    const info = MODE_INFO[mode];
    let label = `${info.icon} ${info.name}`;
    let goal = '';
    if (mode === 'journey') {
        const st = gs.phase === 'idle' ? selectedStage : gs.stage;
        label += ` ${stageLabel(st)} · ${BIOMES[STAGES[st].biome].name}`;
        goal = gs.phase === 'idle' ? `🍄 ${STAGE_GOALS[st]} to eat` : `🍄 ${Math.min(gs.eaten, gs.goal)} / ${gs.goal}`;
    } else if (mode === 'daily') {
        const lv = gs.phase === 'idle' ? buildDaily(todayKey()) : gs.level;
        label += ` · ${BIOMES[lv.biome].name}`;
        goal = `Goal ${lv.goalScore}${gs.phase !== 'idle' && gs.goalReached ? ' ✓' : ''}`;
    } else {
        goal = gs.phase === 'idle' ? `Best ${bestFor(mode)}` : `🐛 Length ${gs.snake.length}`;
    }
    elRunMode.textContent = label;
    elRunGoal.textContent = goal;
    elRunPetals.textContent = `🌸 ${meta.petals} petals`;
}

// ─── Overlay screens ────────────────────────────────────────────────────────

function hideOverlay() {
    elOverlay.classList.add('hidden');
    canvas.focus();
}

function journeyStartText() {
    return `Start at ${stageLabel(selectedStage)} · ${BIOMES[STAGES[selectedStage].biome].name}`;
}

/**
 * One overlay, several screens. Each screen sets the title, message, which rows
 * show and what the two buttons do. Focus goes to the main button.
 */
function showScreen(screen, note = null) {
    gs.screen = screen;
    const show = (el, on) => { el.hidden = !on; };
    let title, msg, action, secondary = null, modes = false, metaRow = false;
    const petalNote = gs.runPetals > 0 ? ` +${gs.runPetals} petals.` : '';
    const unlockNote = gs.runUnlocks.length ? ` New in your journal: ${gs.runUnlocks.join(', ')}.` : '';

    if (screen === 'start') {
        title = '🍄 Dreamy Garden 🍄';
        msg = note || 'Pick a dream and guide your fuzzy caterpillar.';
        action = 'Start Dreaming ✨';
        modes = true; metaRow = true;
    } else if (screen === 'pause') {
        title = '⏸ Paused 🌸';
        msg = 'Your garden is waiting…';
        action = 'Continue ✨';
        secondary = 'End run';
    } else if (screen === 'dead') {
        title = '💔 Oh No! 💔';
        const where = gs.mode === 'journey' ? `Stage ${stageLabel(gs.stage)}: ${Math.min(gs.eaten, gs.goal)} of ${gs.goal} mushrooms. ` : '';
        msg = `${where}Score: ${gs.score}${gs.score > 0 ? ' — great run! 🌸' : ' — try again! ✨'}${petalNote}${unlockNote}`;
        action = 'Try Again 🍄';
        secondary = 'Change mode';
        metaRow = true;
    } else if (screen === 'clear') {
        const b = BIOMES[STAGES[gs.stage].biome];
        title = '🌸 Stage Clear! 🌸';
        msg = `${stageLabel(gs.stage)} ${b.name}: you grew ${gs.flowers.size} flowers. Score ${gs.score}.${petalNote}${unlockNote}`;
        action = `Next: Stage ${stageLabel(gs.stage + 1)} ✨`;
        secondary = 'Change mode';
        metaRow = true;
    } else { // complete
        title = '🦋 Journey Complete! 🦋';
        msg = `Every biome is in bloom. Final score ${gs.score}.${petalNote}${unlockNote}`;
        action = 'Back to Modes';
        metaRow = true;
    }

    elTitle.textContent = title;
    elMsg.textContent = msg;
    elBtn.textContent = action;
    show(elModeGrid, modes);
    show(elJourneyRow, modes && selectedMode === 'journey');
    show(elSecondary, !!secondary);
    if (secondary) elSecondary.textContent = secondary;
    show(elMetaRow, metaRow);
    show(elControls, modes);
    for (const b of modeButtons) b.setAttribute('aria-pressed', String(b.dataset.mode === selectedMode));
    elJourneyStart.textContent = journeyStartText();
    elOverlay.classList.remove('hidden');
    updateStrip();
    elBtn.focus();
    requestFrame();
}

/** The main button, or Enter/Space away from any button. Follows the phase, so
 *  Enter during the stage-clear celebration (before its screen shows) also works. */
function primaryAction() {
    if (gs.phase === 'paused') resumeRun();
    else if (gs.phase === 'dead') startRun(gs.mode, gs.stage);
    else if (gs.phase === 'clear') {
        if (gs.stage + 1 < STAGES.length) startRun('journey', gs.stage + 1, true);
        else { clearTimeout(gs.deathOverlayTimer); gs.phase = 'idle'; showScreen('start'); }
    }
    else startRun(selectedMode, selectedStage);
}

function secondaryAction() {
    if (gs.screen === 'pause') endRun();
    else { gs.phase = 'idle'; elBest.textContent = bestFor(selectedMode); showScreen('start'); }
}

function selectMode(mode) {
    selectedMode = mode;
    meta.lastMode = mode;
    saveMeta();
    for (const b of modeButtons) b.setAttribute('aria-pressed', String(b.dataset.mode === mode));
    elJourneyRow.hidden = mode !== 'journey';
    elBest.textContent = bestFor(mode);
    updateStrip();
}

// ─── Panels: Garden Shop, Dream Journal, stage select ──────────────────────

let openPanelState = null;   // {el, opener}

function focusables(el) {
    return [...el.querySelectorAll('button, [tabindex="0"]')].filter(n => !n.disabled && !n.hidden);
}

function openPanel(name, opener) {
    const el = panels[name];
    if (name === 'shop') renderShop();
    if (name === 'journal') renderJournal();
    if (name === 'stage') renderStages();
    el.hidden = false;
    openPanelState = { el, opener };
    const first = el.querySelector('[data-autofocus="true"]') || focusables(el)[0];
    if (first) first.focus();
}

function closePanel(restoreFocus = true) {
    if (!openPanelState) return;
    const { el, opener } = openPanelState;
    el.hidden = true;
    openPanelState = null;
    if (restoreFocus && opener) opener.focus();
}

function makeEl(tag, cls, text) {
    const n = document.createElement(tag);
    if (cls) n.className = cls;
    if (text !== undefined) n.textContent = text;
    return n;
}

function renderShop() {
    const list = document.getElementById('shop-list');
    document.getElementById('shop-petals').textContent = `You have ${meta.petals} petals to spend.`;
    list.replaceChildren();
    for (const skin of SKINS) {
        const li = makeEl('li', 'shop-item');
        const sw = makeEl('span', 'swatch');
        sw.setAttribute('aria-hidden', 'true');
        for (const c of skin.cols.slice(0, 6)) {
            const dot = makeEl('span', 'swatch-dot');
            dot.style.background = c;
            sw.appendChild(dot);
        }
        const text = makeEl('span', 'shop-text');
        text.appendChild(makeEl('span', 'shop-name', skin.name));
        const owned = meta.owned.includes(skin.id);
        const using = meta.skin === skin.id;
        text.appendChild(makeEl('span', 'shop-price', owned ? (using ? 'In use' : 'Owned') : `${skin.price} petals`));
        const btn = makeEl('button', 'small-btn shop-btn');
        btn.type = 'button';
        btn.dataset.skin = skin.id;
        if (using) {
            btn.textContent = 'In use';
            btn.setAttribute('aria-pressed', 'true');
            btn.setAttribute('aria-label', `${skin.name}: in use`);
            btn.dataset.autofocus = 'true';
        } else if (owned) {
            btn.textContent = 'Use';
            btn.setAttribute('aria-pressed', 'false');
            btn.setAttribute('aria-label', `Use ${skin.name}`);
        } else {
            btn.textContent = 'Buy';
            const afford = meta.petals >= skin.price;
            btn.setAttribute('aria-label', afford
                ? `Buy ${skin.name} for ${skin.price} petals`
                : `${skin.name} costs ${skin.price} petals; you have ${meta.petals}`);
            if (!afford) btn.setAttribute('aria-disabled', 'true');
        }
        btn.addEventListener('click', () => shopClick(skin));
        li.append(sw, text, btn);
        list.appendChild(li);
    }
}

function shopClick(skin) {
    const owned = meta.owned.includes(skin.id);
    if (!owned) {
        if (meta.petals < skin.price) {
            announce(`You need ${skin.price - meta.petals} more petals for ${skin.name}.`);
            return;
        }
        meta.petals -= skin.price;
        meta.owned.push(skin.id);
        achieve('skin');
        announce(`${skin.name} bought and in use.`);
    } else {
        announce(`${skin.name} in use.`);
    }
    meta.skin = skin.id;
    saveMeta();
    renderShop();
    updateStrip();
    const again = document.querySelector(`#shop-list [data-skin="${skin.id}"]`);
    if (again) again.focus();
    requestFrame();
}

function renderJournal() {
    const list = document.getElementById('journal-list');
    const got = ACHIEVEMENTS.filter(a => meta.achievements[a.id]).length;
    document.getElementById('journal-count').textContent = `${got} of ${ACHIEVEMENTS.length} dreams found · ${meta.petalsTotal} petals earned in all`;
    list.replaceChildren();
    for (const a of ACHIEVEMENTS) {
        const when = meta.achievements[a.id];
        const li = makeEl('li', when ? 'journal-item unlocked' : 'journal-item');
        const icon = makeEl('span', 'journal-icon', when ? a.icon : '🔒');
        icon.setAttribute('aria-hidden', 'true');
        const text = makeEl('span', 'journal-text');
        text.appendChild(makeEl('span', 'journal-name', a.name));
        text.appendChild(makeEl('span', 'journal-desc', a.desc));
        const status = makeEl('span', 'journal-status', when ? `Found ${when}` : 'Not yet');
        li.append(icon, text, status);
        list.appendChild(li);
    }
}

function renderStages() {
    const grid = document.getElementById('stage-grid');
    grid.replaceChildren();
    BIOMES.forEach((b, bi) => {
        const row = makeEl('div', 'stage-row');
        row.setAttribute('role', 'group');
        row.setAttribute('aria-label', b.name);
        row.appendChild(makeEl('span', 'stage-biome', `${b.icon} ${b.name}`));
        for (let k = 0; k < 3; k++) {
            const i = bi * 3 + k;
            const open = i <= meta.unlocked;
            const btn = makeEl('button', 'small-btn stage-pick', open ? stageLabel(i) : `🔒 ${stageLabel(i)}`);
            btn.type = 'button';
            btn.dataset.stage = String(i);
            btn.disabled = !open;
            btn.setAttribute('aria-label', open
                ? `Stage ${stageLabel(i)}, ${b.name}, eat ${STAGE_GOALS[i]} mushrooms`
                : `Stage ${stageLabel(i)}, locked`);
            btn.setAttribute('aria-pressed', String(i === selectedStage));
            if (i === selectedStage) btn.dataset.autofocus = 'true';
            btn.addEventListener('click', () => {
                selectedStage = i;
                meta.startStage = i;
                saveMeta();
                elJourneyStart.textContent = journeyStartText();
                updateStrip();
                closePanel(true);
            });
            row.appendChild(btn);
        }
        grid.appendChild(row);
    });
}

for (const p of Object.values(panels)) {
    p.querySelector('.panel-close').addEventListener('click', () => closePanel(true));
}
document.getElementById('shop-btn').addEventListener('click', e => openPanel('shop', e.currentTarget));
document.getElementById('journal-btn').addEventListener('click', e => openPanel('journal', e.currentTarget));
document.getElementById('stage-btn').addEventListener('click', e => openPanel('stage', e.currentTarget));
for (const b of modeButtons) b.addEventListener('click', () => selectMode(b.dataset.mode));

// ─── Input ──────────────────────────────────────────────────────────────────

function keyToDir(k) {
    if (k==='ArrowRight'||k==='d'||k==='D') return {x: 1,y: 0};
    if (k==='ArrowLeft' ||k==='a'||k==='A') return {x:-1,y: 0};
    if (k==='ArrowUp'   ||k==='w'||k==='W') return {x: 0,y:-1};
    if (k==='ArrowDown' ||k==='s'||k==='S') return {x: 0,y: 1};
    return null;
}

/** Queue a turn (up to two ahead, so quick double turns are not lost). */
function queueTurn(nd) {
    const last = gs.dirQueue.length ? gs.dirQueue[gs.dirQueue.length - 1] : gs.dir;
    if (nd.x === last.x && nd.y === last.y) return false;
    if (nd.x !== 0 && nd.x === -last.x) return false;
    if (nd.y !== 0 && nd.y === -last.y) return false;
    if (gs.dirQueue.length >= 2) return false;
    gs.dirQueue.push(nd);
    gs.nextDir = gs.dirQueue[0];
    gs.dirLocked = true;
    return true;
}

function panelKey(e) {
    const { el } = openPanelState;
    if (e.key === 'Escape') {
        e.preventDefault();
        closePanel(true);
        return;
    }
    if (e.key === 'Tab') {
        // Keep focus inside the open panel.
        const items = focusables(el);
        if (!items.length) { e.preventDefault(); return; }
        const first = items[0], last = items[items.length - 1];
        if (e.shiftKey && document.activeElement === first) { e.preventDefault(); last.focus(); }
        else if (!e.shiftKey && document.activeElement === last) { e.preventDefault(); first.focus(); }
        else if (!el.contains(document.activeElement)) { e.preventDefault(); first.focus(); }
    }
}

document.addEventListener('keydown', e => {
    if (openPanelState) { panelKey(e); return; }
    const { phase } = gs;
    // A focused button handles Enter and Space itself (its click).
    const onButton = e.target && e.target.tagName === 'BUTTON';

    if ((e.key==='Enter'||e.key===' ') && phase!=='playing' && phase!=='paused') {
        if (onButton) return;
        e.preventDefault(); primaryAction(); return;
    }
    if ((e.key==='p'||e.key==='P'||e.key==='Escape') && phase==='playing') {
        e.preventDefault();
        pauseRun();
        return;
    }
    if ((e.key==='p'||e.key==='P'||e.key==='Escape'||(e.key===' ' && !onButton)) && phase==='paused') {
        e.preventDefault();
        resumeRun();
        return;
    }
    if (e.key===' ' && phase==='playing') {
        e.preventDefault();
        pauseRun();
        return;
    }

    if (phase!=='playing') return;
    const nd = keyToDir(e.key);
    if (!nd) return;
    e.preventDefault();
    queueTurn(nd);
});
// Any key may have changed the phase: draw at least one frame.
document.addEventListener('keydown', () => requestFrame());

elBtn.addEventListener('click', () => { primaryAction(); requestFrame(); });
elSecondary.addEventListener('click', () => { secondaryAction(); requestFrame(); });

// Swipe on the canvas (touch and pen; a mouse drag works too).
let swipeStart = null;
canvas.addEventListener('pointerdown', e => { swipeStart = { x: e.clientX, y: e.clientY }; });
canvas.addEventListener('pointerup', e => {
    if (!swipeStart) return;
    const dx = e.clientX - swipeStart.x, dy = e.clientY - swipeStart.y;
    swipeStart = null;
    if (gs.phase !== 'playing' || Math.max(Math.abs(dx), Math.abs(dy)) < 24) return;
    queueTurn(Math.abs(dx) > Math.abs(dy) ? { x: Math.sign(dx), y: 0 } : { x: 0, y: Math.sign(dy) });
});
canvas.addEventListener('pointercancel', () => { swipeStart = null; });

// A hidden tab pauses the run and stops the frame loop.
document.addEventListener('visibilitychange', () => {
    if (document.hidden) {
        if (gs.phase === 'playing') pauseRun();
        cancelAnimationFrame(rafId);
        rafId = 0;
        gs.lastTs = 0;
        saveMeta();
    } else {
        requestFrame();
    }
});
// Closing the tab mid-run keeps the petals earned so far.
window.addEventListener('pagehide', () => {
    if (gs.phase === 'playing' || gs.phase === 'paused') awardPetals();
    saveMeta();
});

// ─── HUD ────────────────────────────────────────────────────────────────────

/**
 * HUD pills sit on the board. Their background is near-opaque so no art shows
 * through their text, and they fade back while the head is close, so the cells
 * under them stay visible when it matters.
 */
function hudAlpha(x, y, w, h) {
    const head = gs.snake[0];
    if (!head || gs.phase !== 'playing') return 1;
    const hx = head.x * CELL + CELL / 2, hy = head.y * CELL + CELL / 2, pad = CELL * 2.5;
    return hx > x - pad && hx < x + w + pad && hy > y - pad && hy < y + h + pad ? 0.25 : 1;
}
const HUD_BG = 'rgba(16, 6, 32, 0.86)';

function drawPowerupHUD() {
    if (gs.activePowers.length === 0) return;
    ctx.globalAlpha = hudAlpha(8, 8, 94, gs.activePowers.length * 26);

    const barW = 60;
    const barH = 6;
    const rowH = 22;
    const startX = 8;
    const startY = 8;

    for (let i = 0; i < gs.activePowers.length; i++) {
        const pw = gs.activePowers[i];
        const def = POWERUP_TYPES[pw.type];
        const remaining = Math.max(0, pw.expiresAt - gs.clock);
        const fraction = remaining / def.duration;
        const y = startY + i * (rowH + 4);

        // Background pill
        ctx.fillStyle = HUD_BG;
        ctx.beginPath();
        ctx.roundRect(startX, y, barW + 34, rowH, 6);
        ctx.fill();

        // Icon
        ctx.font = '12px system-ui';
        ctx.textAlign = 'left';
        ctx.fillStyle = def.color;
        ctx.fillText(def.icon, startX + 4, y + 15);

        // Label
        ctx.font = 'bold 9px system-ui';
        ctx.fillStyle = 'rgba(255,255,255,0.9)';
        ctx.fillText(def.label, startX + 20, y + 11);

        // Timer bar background
        const bx = startX + 20;
        const by = y + rowH - barH - 2;
        ctx.fillStyle = 'rgba(255,255,255,0.12)';
        ctx.beginPath();
        ctx.roundRect(bx, by, barW, barH, 3);
        ctx.fill();

        // Timer bar fill (flashes when low)
        let barAlpha = 1;
        if (fraction < 0.25 && !REDUCED_MOTION) barAlpha = 0.5 + 0.5 * Math.sin(gs.frame * 0.3);
        ctx.fillStyle = rgba(def.color, 0.8 * barAlpha);
        ctx.beginPath();
        ctx.roundRect(bx, by, barW * fraction, barH, 3);
        ctx.fill();
    }
    ctx.globalAlpha = 1;
}

function hudPill(x, y, w, h, label, color, fraction) {
    ctx.globalAlpha = hudAlpha(x, y, w, h);
    ctx.fillStyle = HUD_BG;
    ctx.beginPath(); ctx.roundRect(x, y, w, h, 7); ctx.fill();
    ctx.font = 'bold 11px system-ui';
    ctx.textAlign = 'left';
    ctx.fillStyle = '#ffffff';
    ctx.fillText(label, x + 8, y + 13);
    ctx.fillStyle = 'rgba(255,255,255,0.14)';
    ctx.beginPath(); ctx.roundRect(x + 8, y + h - 8, w - 16, 4, 2); ctx.fill();
    ctx.fillStyle = color;
    ctx.beginPath(); ctx.roundRect(x + 8, y + h - 8, Math.max(0, (w - 16) * fraction), 4, 2); ctx.fill();
    ctx.globalAlpha = 1;
}

/** Combo meter (bottom left), butterfly timer (bottom right), banner (top centre). */
function drawRunHUD() {
    if (gs.combo > 0 && gs.mode !== 'classic') {
        const left = Math.max(0, COMBO_WINDOW_MS - (gs.clock - gs.lastEatAt)) / COMBO_WINDOW_MS;
        hudPill(8, SIZE - 34, 112, 26, `Combo ${gs.combo} · x${comboMultiplier()}`, '#f9a8d4', left);
    }
    if (gs.morph) {
        const flying = gs.morph.stage === 'fly';
        const left = flying ? Math.max(0, gs.morph.until - gs.clock) / BUTTERFLY_MS : 1;
        hudPill(SIZE - 120, SIZE - 34, 112, 26, flying ? '🦋 Butterfly x2' : '🐛 Cocoon…', '#fbcfe8', left);
    }
    if (gs.banner) {
        ctx.font = 'bold 15px system-ui';
        const w = Math.min(300, ctx.measureText(gs.banner.text).width + 32);
        const x = (SIZE - w) / 2, y = 10;
        const t = (gs.banner.until - gs.clock) / BANNER_MS;
        ctx.globalAlpha = Math.min(1, t * 4);
        ctx.fillStyle = 'rgba(26, 10, 46, 0.82)';
        ctx.beginPath(); ctx.roundRect(x, y, w, 30, 15); ctx.fill();
        ctx.strokeStyle = 'rgba(249,168,212,0.6)';
        ctx.lineWidth = 1;
        ctx.stroke();
        ctx.fillStyle = '#fbcfe8';
        ctx.textAlign = 'center';
        ctx.fillText(gs.banner.text, SIZE / 2, y + 20, w - 20);
        ctx.globalAlpha = 1;
    }
}

// ─── Game Loop ───────────────────────────────────────────────────────────────

// The loop runs only while something moves: during a run, or while death
// sparkles and "+1" texts fade out. On the start, pause and game-over screens
// it draws one frame and stops (it used to redraw the whole board at the
// display's refresh rate on every idle new tab). Hidden tabs never draw.
let rafId = 0;
function requestFrame() {
    if (!rafId && !document.hidden) rafId = requestAnimationFrame(gameLoop);
}
function wantsAnotherFrame() {
    return !document.hidden
        && (gs.phase === 'playing' || gs.particles.length > 0 || gs.floatTexts.length > 0);
}

function gameLoop(ts) {
    rafId = 0;
    gs.frame++;
    const fx = REDUCED_MOTION ? 0 : gs.frame; // frame counter for decorative pulses

    // Play clock: rAF time, capped per frame, only while playing.
    const dt = gs.lastTs ? Math.min(100, ts - gs.lastTs) : 0;
    gs.lastTs = ts;
    if (gs.phase === 'playing') {
        gs.clock += dt;
        updateWorld();
    }

    // Discrete movement tick (speed-multiplier aware)
    const effMS = gs.moveMs * gs.speedMultiplier;
    if (gs.phase === 'playing' && gs.clock - gs.lastTick >= effMS) {
        gs.lastTick = gs.clock;
        tick();
    }

    // Smooth interpolation factor (0→1 between ticks)
    const progress = gs.phase === 'playing'
        ? Math.min(1, (gs.clock - gs.lastTick) / effMS)
        : 1;

    updateParticles();
    updateFloats();

    // ── Draw ──
    drawBoard(fx);
    drawFlowers();
    drawWorld(fx);
    drawParticles();

    if (gs.food.x >= 0) drawFood(fx);
    drawExtras(fx);

    // Power-up mushroom
    if (gs.powerup) {
        const pu = gs.powerup;
        drawPowerupMushroom(pu.x*CELL+CELL/2, pu.y*CELL+CELL/2, pu.type, fx);
    }

    if (gs.snake.length) drawSnake(progress);
    drawFloats();
    drawPowerupHUD();
    drawRunHUD();

    if (wantsAnotherFrame()) requestFrame();
    else gs.lastTs = 0;
}

// ─── Init ────────────────────────────────────────────────────────────────────

function init() {
    gs.best = loadBest();
    gs.level = emptyLevel();
    gs.mode = selectedMode;
    elBest.textContent = bestFor(selectedMode);
    canvas.setAttribute('tabindex','0');
    showScreen('start');
    requestFrame();
}

init();
