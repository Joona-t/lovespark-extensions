/**
 * Dreamy Garden – meta.js
 * What carries over between runs: petals, Garden Shop skins, Dream Journal
 * achievements, Journey progress and per-mode bests. Stored on this device only,
 * in localStorage under `dg_meta` (versioned JSON). Classic's best stays in `dg_best`
 * exactly as in v1. Missing or corrupt data falls back to defaults field by field.
 */
'use strict';

const META_KEY = 'dg_meta';
const META_VERSION = 1;

/** Caterpillar palettes, head to tail. Prices in petals. */
const SKINS = [
    { id: 'dreamy',     name: 'Dreamy',          price: 0,
      cols: ['#c084fc', '#f9a8d4', '#86efac', '#7dd3fc', '#fda4af', '#c4b5fd', '#6ee7b7', '#fbcfe8'] },
    { id: 'strawberry', name: 'Strawberry Milk', price: 150,
      cols: ['#fb7185', '#fecdd3', '#fda4af', '#fff1f2', '#f9a8d4', '#fbcfe8', '#fecaca', '#ffe4e6'] },
    { id: 'matcha',     name: 'Matcha',          price: 250,
      cols: ['#84cc16', '#bef264', '#a3e635', '#d9f99d', '#65a30d', '#ecfccb', '#86efac', '#bbf7d0'] },
    { id: 'moth',       name: 'Midnight Moth',   price: 400,
      cols: ['#a5b4fc', '#818cf8', '#c4b5fd', '#6366f1', '#e0e7ff', '#8b5cf6', '#93c5fd', '#a78bfa'] },
    { id: 'cotton',     name: 'Cotton Candy',    price: 600,
      cols: ['#f0abfc', '#a5f3fc', '#f5d0fe', '#bae6fd', '#f9a8d4', '#c7d2fe', '#fbcfe8', '#99f6e4'] },
    { id: 'sunset',     name: 'Sunset',          price: 800,
      cols: ['#fb923c', '#fbbf24', '#f87171', '#fdba74', '#f472b6', '#fcd34d', '#fca5a5', '#fb7185'] },
];

/** The Dream Journal: 15 achievements. */
const ACHIEVEMENTS = [
    { id: 'first',      icon: '🍄', name: 'First Bite',        desc: 'Eat your first mushroom.' },
    { id: 'combo5',     icon: '✨', name: 'Combo Dreamer',     desc: 'Reach a x5 combo.' },
    { id: 'golden',     icon: '🌟', name: 'Golden Hour',       desc: 'Eat a golden mushroom.' },
    { id: 'moon',       icon: '🌙', name: 'Moonlight Trim',    desc: 'Eat a moon mushroom.' },
    { id: 'berries',    icon: '🫐', name: 'Berry Picker',      desc: 'Eat a whole berry trail in time.' },
    { id: 'butterfly',  icon: '🦋', name: 'Metamorphosis',     desc: 'Become a butterfly.' },
    { id: 'powers',     icon: '🌀', name: 'Power Bloom',       desc: 'Try all six power-ups.' },
    { id: 'meadow',     icon: '🌿', name: 'Meadow Walker',     desc: 'Clear the Meadow.' },
    { id: 'pond',       icon: '🪷', name: 'Moon Swimmer',      desc: 'Clear the Moonlit Pond.' },
    { id: 'cave',       icon: '💎', name: 'Crystal Heart',     desc: 'Clear the Crystal Cave.' },
    { id: 'journey',    icon: '🌠', name: 'Starlight Journey', desc: 'Clear every Journey stage.' },
    { id: 'daily3',     icon: '📅', name: 'Daily Dreamer',     desc: 'Play Daily Dreams on 3 different days.' },
    { id: 'zen50',      icon: '🧘', name: 'Zen Garden',        desc: 'Reach length 50 in a Zen run.' },
    { id: 'petals1000', icon: '🌸', name: 'Petal Hoarder',     desc: 'Earn 1000 petals in total.' },
    { id: 'skin',       icon: '🛍️', name: 'New Look',          desc: 'Buy a skin in the Garden Shop.' },
];

const MODES = ['journey', 'zen', 'classic', 'daily'];

function defaultMeta() {
    return {
        v: META_VERSION,
        petals: 0,          // spendable
        petalsTotal: 0,     // ever earned
        skin: 'dreamy',
        owned: ['dreamy'],
        unlocked: 0,        // highest unlocked Journey stage index (0-11)
        lastMode: 'journey',
        startStage: 0,
        best: { journey: 0, zen: 0 },
        daily: {},          // { 'YYYY-MM-DD': best score }
        dailyDays: [],      // days a Daily Dream was played
        powers: [],         // power-up ids ever collected
        achievements: {},   // { id: 'YYYY-MM-DD' }
        stats: { mushrooms: 0, butterflies: 0, flowers: 0, runs: 0 },
    };
}

const isNum = n => typeof n === 'number' && Number.isFinite(n) && n >= 0;
const clampInt = (n, lo, hi, dflt) => (isNum(n) ? Math.min(hi, Math.max(lo, Math.floor(n))) : dflt);

/** Keep every field that is valid, replace the rest with defaults. */
function sanitizeMeta(raw) {
    const d = defaultMeta();
    if (!raw || typeof raw !== 'object' || Array.isArray(raw)) return d;
    const m = d;
    m.petals = clampInt(raw.petals, 0, 1e9, 0);
    m.petalsTotal = Math.max(m.petals, clampInt(raw.petalsTotal, 0, 1e9, 0));
    const skinIds = SKINS.map(s => s.id);
    if (Array.isArray(raw.owned)) m.owned = [...new Set(['dreamy', ...raw.owned.filter(id => skinIds.includes(id))])];
    m.skin = m.owned.includes(raw.skin) ? raw.skin : 'dreamy';
    m.unlocked = clampInt(raw.unlocked, 0, STAGES.length - 1, 0);
    m.lastMode = MODES.includes(raw.lastMode) ? raw.lastMode : 'journey';
    m.startStage = Math.min(m.unlocked, clampInt(raw.startStage, 0, STAGES.length - 1, 0));
    if (raw.best && typeof raw.best === 'object') {
        m.best.journey = clampInt(raw.best.journey, 0, 1e9, 0);
        m.best.zen = clampInt(raw.best.zen, 0, 1e9, 0);
    }
    if (raw.daily && typeof raw.daily === 'object') {
        const days = Object.keys(raw.daily).filter(k => /^\d{4}-\d{2}-\d{2}$/.test(k) && isNum(raw.daily[k])).sort().slice(-60);
        for (const k of days) m.daily[k] = Math.floor(raw.daily[k]);
    }
    if (Array.isArray(raw.dailyDays)) m.dailyDays = [...new Set(raw.dailyDays.filter(k => typeof k === 'string' && /^\d{4}-\d{2}-\d{2}$/.test(k)))].sort().slice(-60);
    const powerIds = ['speed', 'ghost', 'wrap', 'magnet', 'slowmo', 'bloom'];
    if (Array.isArray(raw.powers)) m.powers = [...new Set(raw.powers.filter(id => powerIds.includes(id)))];
    if (raw.achievements && typeof raw.achievements === 'object') {
        for (const a of ACHIEVEMENTS) {
            if (typeof raw.achievements[a.id] === 'string') m.achievements[a.id] = raw.achievements[a.id].slice(0, 10);
        }
    }
    if (raw.stats && typeof raw.stats === 'object') {
        for (const k of Object.keys(m.stats)) m.stats[k] = clampInt(raw.stats[k], 0, 1e9, 0);
    }
    return m;
}

function loadMeta() {
    try {
        const txt = localStorage.getItem(META_KEY);
        return sanitizeMeta(txt ? JSON.parse(txt) : null);
    } catch {
        return defaultMeta();
    }
}

function saveMeta() {
    try { localStorage.setItem(META_KEY, JSON.stringify(meta)); } catch { /* storage full or blocked: play on */ }
}

let meta = loadMeta();

function skinById(id) { return SKINS.find(s => s.id === id) || SKINS[0]; }
function currentSkin() { return skinById(meta.skin); }
function achievementById(id) { return ACHIEVEMENTS.find(a => a.id === id); }
