/**
 * Dreamy Garden – levels.js
 * The 4 biomes, the 12 hand-made Journey stages and the Daily Dream generator.
 * Loaded before game.js (newtab-gate.js injects the scripts in order).
 *
 * Layout legend (20 x 20, the caterpillar starts on row 10 at x 8-10 heading right,
 * so row 10 and its neighbours stay clear around the start):
 *   .  empty          #  stone          h  hedge (Meadow)
 *   r  mossy rock     L  lily pad drifting right first   l  lily pad drifting left first
 *   c  cave rock      o  cloud bank
 *   S  snail's starting cell (Meadow)
 *   A/a and B/b  paired portals (Starlight Clouds)
 */
'use strict';

const BIOMES = [
    { id: 'meadow', name: 'Meadow',           icon: '🌿', tint: 'rgba(6, 26, 14, 0.56)',  dot: 'rgba(187,247,208,0.06)' },
    { id: 'pond',   name: 'Moonlit Pond',     icon: '🌙', tint: 'rgba(5, 14, 38, 0.60)',  dot: 'rgba(186,230,253,0.06)' },
    { id: 'cave',   name: 'Crystal Cave',     icon: '💎', tint: 'rgba(16, 5, 30, 0.64)',  dot: 'rgba(233,213,255,0.06)' },
    { id: 'clouds', name: 'Starlight Clouds', icon: '☁️', tint: 'rgba(12, 16, 50, 0.50)', dot: 'rgba(255,255,255,0.07)' },
];

/** Block codes stored in a level's grid. */
const BLOCK = { NONE: 0, STONE: 1, HEDGE: 2, ROCK: 3, CAVE: 4, CLOUD: 5 };
const BLOCK_CHARS = { '#': BLOCK.STONE, h: BLOCK.HEDGE, r: BLOCK.ROCK, c: BLOCK.CAVE, o: BLOCK.CLOUD };

/** Mushrooms to eat per Journey stage: 6 rising to 16. */
const STAGE_GOALS = [6, 7, 8, 8, 9, 10, 11, 12, 13, 14, 15, 16];

const STAGES = [
    // ── Meadow ──────────────────────────────────────────────
    { biome: 0, rows: [
        '....................',
        '....................',
        '...##..........##...',
        '...#............#...',
        '....................',
        '.......h....h.......',
        '....................',
        '....................',
        '....................',
        '....................',
        '....................',
        '....................',
        '....................',
        '.......h....h.......',
        '....................',
        '..S.................',
        '...#............#...',
        '...##..........##...',
        '....................',
        '....................',
    ]},
    { biome: 0, rows: [
        '....................',
        '....................',
        '..hhhh......hhhh....',
        '....................',
        '....................',
        '....................',
        '.....#........#.....',
        '....................',
        '....................',
        '....................',
        '....................',
        '....................',
        '....................',
        '.....#........#.....',
        '....................',
        '....................',
        '....................',
        '..hhhh......hhhh....',
        '...............S....',
        '....................',
    ]},
    { biome: 0, rows: [
        '....................',
        '.hhh............hhh.',
        '.h................h.',
        '.h.......##.......h.',
        '....................',
        '....hhhh....hhhh....',
        '....................',
        '....................',
        '..#..............#..',
        '....................',
        '....................',
        '..#..............#..',
        '....................',
        '....................',
        '....hhhh....hhhh....',
        '....................',
        '.h.......##.......h.',
        '.h................h.',
        '.hhh.....S......hhh.',
        '....................',
    ]},
    // ── Moonlit Pond ────────────────────────────────────────
    { biome: 1, rows: [
        '....................',
        '....................',
        '....................',
        '..L.................',
        '....................',
        '....r..........r....',
        '....................',
        '...........l........',
        '....................',
        '....................',
        '....................',
        '....................',
        '....................',
        '.....L..............',
        '....................',
        '....r..........r....',
        '....................',
        '..............l.....',
        '....................',
        '....................',
    ]},
    { biome: 1, rows: [
        '....................',
        '..L.........L.......',
        '....................',
        '....rr......rr......',
        '....................',
        '.........l..........',
        '....................',
        '..r..............r..',
        '....L...............',
        '....................',
        '....................',
        '....................',
        '...............l....',
        '..r..............r..',
        '....................',
        '..........L.........',
        '....................',
        '....rr......rr......',
        '.......l.......l....',
        '....................',
    ]},
    { biome: 1, rows: [
        '....................',
        '.rrr..L.......L.rrr.',
        '.r................r.',
        '....................',
        '......l.....l.......',
        '....................',
        '...r....rr....r.....',
        '....................',
        '..L.........L.......',
        '....................',
        '....................',
        '....................',
        '.......l.......l....',
        '....................',
        '...r....rr....r.....',
        '....................',
        '.....L......L.......',
        '.r................r.',
        '.rrr...l......l.rrr.',
        '....................',
    ]},
    // ── Crystal Cave ────────────────────────────────────────
    { biome: 2, rows: [
        '....................',
        '....................',
        '..cc............cc..',
        '..c..............c..',
        '....................',
        '....................',
        '.......c....c.......',
        '....................',
        '....................',
        '....................',
        '....................',
        '....................',
        '....................',
        '.......c....c.......',
        '....................',
        '....................',
        '..c..............c..',
        '..cc............cc..',
        '....................',
        '....................',
    ]},
    { biome: 2, rows: [
        '....................',
        '.cccc..........cccc.',
        '....................',
        '....................',
        '.....c........c.....',
        '.....c........c.....',
        '.....c........c.....',
        '....................',
        '....................',
        'cc................cc',
        '....................',
        'cc................cc',
        '....................',
        '....................',
        '.....c........c.....',
        '.....c........c.....',
        '.....c........c.....',
        '....................',
        '.cccc..........cccc.',
        '....................',
    ]},
    { biome: 2, rows: [
        '....................',
        '..c....cccccc....c..',
        '..c..............c..',
        '..c..............c..',
        '....................',
        '.......c....c.......',
        '..ccc..c....c..ccc..',
        '....................',
        '....................',
        '....................',
        '....................',
        '....................',
        '....................',
        '..ccc..c....c..ccc..',
        '.......c....c.......',
        '....................',
        '..c..............c..',
        '..c..............c..',
        '..c....cccccc....c..',
        '....................',
    ]},
    // ── Starlight Clouds ────────────────────────────────────
    { biome: 3, rows: [
        '....................',
        '....................',
        '..A..............B..',
        '....................',
        '....oo........oo....',
        '....................',
        '....................',
        '....................',
        '....................',
        '....................',
        '....................',
        '....................',
        '....................',
        '....................',
        '....................',
        '....oo........oo....',
        '....................',
        '..b..............a..',
        '....................',
        '....................',
    ]},
    { biome: 3, rows: [
        '....................',
        '.oooo..........oooo.',
        '.o......A.........o.',
        '....................',
        '.......oooooo.......',
        '....................',
        '..B.................',
        '....................',
        'oo................oo',
        '....................',
        '....................',
        '....................',
        'oo................oo',
        '....................',
        '.....a...........b..',
        '....................',
        '.......oooooo.......',
        '.o................o.',
        '.oooo..........oooo.',
        '....................',
    ]},
    { biome: 3, rows: [
        '....................',
        '..A..oo......oo..B..',
        '.....oo......oo.....',
        '....................',
        'ooo..............ooo',
        '........oooo........',
        '....................',
        '...o............o...',
        '...o............o...',
        '....................',
        '....................',
        '...o............o...',
        '...o............o...',
        '....................',
        '........oooo........',
        'ooo..............ooo',
        '....................',
        '.....oo......oo.....',
        '..b..oo......oo..a..',
        '....................',
    ]},
];

/** "1-1" … "4-3" */
function stageLabel(i) { return `${Math.floor(i / 3) + 1}-${(i % 3) + 1}`; }

/** Step time for a Journey stage: 150 ms on 1-1 down to about 122 ms on 4-3. */
function stageMoveMs(i) { return Math.round(150 - i * 2.5); }

/** Crystal sprouting interval in the cave (ms). */
function crystalEveryMs(i) { return i >= 8 ? 3000 : i >= 7 ? 3500 : 4000; }

/**
 * Parse a 20-row layout into a level object the engine uses:
 *   grid: Uint8Array(400) block codes; blocks: [{x,y,code}]; lilies; portals; snail.
 */
function parseLayout(rows, biome) {
    const grid = new Uint8Array(400);
    const blocks = [];
    const lilies = [];
    const portalCells = {};
    let snail = null;
    for (let y = 0; y < 20; y++) {
        const row = rows[y] || '';
        for (let x = 0; x < 20; x++) {
            const ch = row[x] || '.';
            if (BLOCK_CHARS[ch]) {
                grid[y * 20 + x] = BLOCK_CHARS[ch];
                blocks.push({ x, y, code: BLOCK_CHARS[ch] });
            } else if (ch === 'L' || ch === 'l') {
                lilies.push({ x, y, dir: ch === 'L' ? 1 : -1 });
            } else if (ch === 'S') {
                snail = { x, y };
            } else if (/[AaBb]/.test(ch)) {
                portalCells[ch] = { x, y };
            }
        }
    }
    const portals = [];
    for (const [k, twin] of [['A', 'a'], ['B', 'b']]) {
        if (portalCells[k] && portalCells[twin]) portals.push({ a: portalCells[k], b: portalCells[twin], hue: portals.length });
    }
    const waterRows = [...new Set(lilies.map(l => l.y))];
    return { biome, grid, blocks, lilies, portals, snail, waterRows };
}

function buildStage(i) {
    const s = STAGES[i];
    return parseLayout(s.rows, s.biome);
}

// ─── Daily Dream ─────────────────────────────────────────────────────────────

/** Local calendar day as YYYY-MM-DD (the player's own day, made on the device). */
function todayKey(d = new Date()) {
    const p = n => String(n).padStart(2, '0');
    return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())}`;
}

/** Small deterministic PRNG (mulberry32) seeded from a string hash. */
function seededRandom(seedText) {
    let h = 1779033703 ^ seedText.length;
    for (let i = 0; i < seedText.length; i++) {
        h = Math.imul(h ^ seedText.charCodeAt(i), 3432918353);
        h = (h << 13) | (h >>> 19);
    }
    let a = h >>> 0;
    return function rnd() {
        a = (a + 0x6D2B79F5) >>> 0;
        let t = a;
        t = Math.imul(t ^ (t >>> 15), t | 1);
        t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
        return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
    };
}

/**
 * The day's dream: same date, same layout, biome and goal on every device.
 * Obstacles are mirrored left-right so the board feels designed, and rows 8-12
 * stay clear around the start.
 */
function buildDaily(dateKey) {
    const rnd = seededRandom('dreamy-garden:' + dateKey);
    const biome = Math.floor(rnd() * 4);
    const rows = Array.from({ length: 20 }, () => Array(20).fill('.'));
    const blockCh = ['#', 'r', 'c', 'o'][biome];
    const meadowCh = () => (rnd() < 0.5 ? '#' : 'h');
    const lilyRows = biome === 1 ? [2, 5, 14, 17].filter(() => rnd() < 0.8) : [];
    if (biome === 1 && lilyRows.length < 2) lilyRows.push(5, 14);

    const pairs = 6 + Math.floor(rnd() * 5);   // 6-10 mirrored pairs = 12-20 blocks
    let placed = 0, tries = 0;
    while (placed < pairs && tries < 400) {
        tries++;
        const x = Math.floor(rnd() * 9) + 1;   // 1..9, mirrored to 18..10
        const y = Math.floor(rnd() * 20);
        if (y >= 8 && y <= 12) continue;
        if (lilyRows.includes(y)) continue;
        if (rows[y][x] !== '.') continue;
        const ch = biome === 0 ? meadowCh() : blockCh;
        rows[y][x] = ch;
        rows[y][19 - x] = ch;
        placed++;
    }
    const freeOnRow = (y) => {
        for (let t = 0; t < 40; t++) {
            const x = Math.floor(rnd() * 20);
            if (rows[y][x] === '.') return x;
        }
        return -1;
    };
    if (biome === 0) {
        const y = rnd() < 0.5 ? 3 : 16, x = freeOnRow(y);
        if (x >= 0) rows[y][x] = 'S';
    } else if (biome === 1) {
        for (const y of [...new Set(lilyRows)]) {
            const x = freeOnRow(y);
            if (x >= 0) rows[y][x] = rnd() < 0.5 ? 'L' : 'l';
        }
    } else if (biome === 3) {
        const spots = [[2, 2], [17, 17], [17, 2], [2, 17]];
        if (rnd() < 0.5) spots.reverse();
        const letters = ['A', 'a', 'B', 'b'];
        spots.forEach(([x, y], i) => {
            // A portal's four neighbours stay open so leaving it never hits a block.
            for (const [dx, dy] of [[0, 0], [1, 0], [-1, 0], [0, 1], [0, -1]]) rows[y + dy][x + dx] = '.';
            rows[y][x] = letters[i];
        });
    }
    const level = parseLayout(rows.map(r => r.join('')), biome);
    level.goalScore = 100 + Math.floor(rnd() * 11) * 20;   // 100-300
    level.dateKey = dateKey;
    return level;
}
