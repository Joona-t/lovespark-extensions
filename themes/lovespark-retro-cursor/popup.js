// ── Storage shim ──────────────────────────────────────────────────────────
// chrome.* is absent when popup.html is opened over file:// (design review /
// screenshots). Everything below degrades to an in-memory store so the static
// UI still renders instead of throwing before the DOM is drawn.
const hasChrome = typeof chrome !== "undefined" && !!(chrome && chrome.storage && chrome.storage.local);
const memStore = {};

function storageGet(keys) {
  if (!hasChrome) {
    const out = {};
    keys.forEach((k) => { if (k in memStore) out[k] = memStore[k]; });
    return Promise.resolve(out);
  }
  return new Promise((resolve) => {
    chrome.storage.local.get(keys, (result) => resolve(result || {}));
  });
}

function storageSet(obj) {
  if (!hasChrome) {
    Object.assign(memStore, obj);
    return Promise.resolve();
  }
  return new Promise((resolve) => {
    chrome.storage.local.set(obj, () => resolve());
  });
}

// ── Theme dropdown ────────────────────────────────────────────────────────
// The menu is the shared lib's (lib/lovespark-theme.js): a WAI-ARIA menu button,
// top right, opens downward, keyboard operable (Enter/Space/ArrowDown open it,
// arrows move, Enter picks, Escape closes). This popup brings its own theme list:
// every theme is a token block in popup.css. Retro Pink, Dark, Beige and Slate were
// removed (Joona, 2026-11-01); a saved one falls back to Seoul.
const THEMES = ['seoul', 'gingham', 'holo', 'neon', 'bubblegum'];
// Seoul Y2K is the default (Joona, 2026-10-25); a saved choice always wins.
const DEFAULT_THEME = 'seoul';
const THEME_NAMES = {
  bubblegum: 'Bubblegum',
  seoul: 'Seoul Y2K',
  gingham: 'Gingham Sticker',
  holo: 'Holo Mochi',
  neon: 'Neon Usagi',
};
(function initThemeMenu() {
  const lib = globalThis.LoveSparkTheme;
  if (!lib) return;
  // The lib's apply() reads these two objects, so replacing their contents gives it
  // this popup's themes: it removes every theme-* class here and names the theme.
  lib.THEMES.splice(0, lib.THEMES.length, ...THEMES);
  Object.keys(lib.THEME_NAMES).forEach((k) => { delete lib.THEME_NAMES[k]; });
  Object.assign(lib.THEME_NAMES, THEME_NAMES);
  if (!hasChrome) { // popup opened over file:// for design review: no storage
    lib.apply(DEFAULT_THEME);
    return;
  }
  // init() applies the stored theme, or 'retro' when there is none, so store a valid
  // one first: no stored theme, or a removed one, becomes Seoul.
  storageGet(['theme']).then(async ({ theme }) => {
    if (!THEMES.includes(theme)) await storageSet({ theme: DEFAULT_THEME });
    lib.init();
  });
})();

// ── Pack picker ───────────────────────────────────────────────────────────
// Pack lists, migration and storage keys: packs.js (shared with the service worker).
const PACKS = globalThis.LOVESPARK_PACKS;
const STORAGE_KEY_ENABLED = PACKS.KEYS.enabled;
const STORAGE_KEY_PACK = PACKS.KEYS.pack;
const STORAGE_KEY_ANIM = PACKS.KEYS.animations;
const DEFAULT_PACK = PACKS.DEFAULT;
const FRAME_COUNTS = globalThis.LOVESPARK_CURSOR_FRAMES || {};
const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)");

const toggle = document.getElementById("cursorToggle");
const animToggle = document.getElementById("animToggle");
const statusText = document.getElementById("statusText");
const themeItems = Array.from(document.querySelectorAll(".theme-item"));
const previewPage = document.getElementById("previewPage");
const previewPackLabel = document.getElementById("previewPack");
const pvLink = document.getElementById("pvLink");
const pvButton = document.getElementById("pvButton");
const pvText = document.getElementById("pvText");

// Source of truth for the selected pack. Tracked in a variable (set by render)
// rather than read back from the DOM, so a fast ON/OFF toggle before loadState()
// finishes can't clobber the saved pack with DEFAULT_PACK.
let currentPack = DEFAULT_PACK;
let animationsOn = !reducedMotion.matches;

// Retired packs map to their replacement, unknown ones to the default; the Classic
// packs are valid again (restored in v1.1.45).
const sanitizePack = PACKS.sanitize;

// Same hotspots as css/<pack>.css (gen_css.mjs). With Animations on, the preview
// uses the source SVGs, which animate the way the page's PNG frames do; with
// Animations off it shows frame 0, as pages do.
function previewCursors(pack) {
  if (PACKS.isClassic(pack)) {
    return {
      def: `url("cursors/${pack}/cursor_default_32.png") 3 1, auto`,
      ptr: `url("cursors/${pack}/cursor_link_32.png") 3 1, pointer`
    };
  }
  const isEmoji = pack.endsWith("-emoji");
  const file = (kind) => (animationsOn ? `cursors/${pack}/${kind}.svg` : `cursors/${pack}/frames/${kind}-0.png`);
  return {
    def: `url("${file("default")}") ${isEmoji ? "16 16" : "5 4"}, auto`,
    ptr: `url("${file("pointer")}") ${isEmoji ? "15 12" : "11 3"}, pointer`
  };
}

// The pack chips animate (SMIL SVGs) only while Animations is on; off shows frame 0,
// so nothing in the popup moves either.
function applyChipMotion() {
  themeItems.forEach((item) => {
    const pack = item.dataset.pack;
    if (!FRAME_COUNTS[pack]) return; // Classic packs: still PNGs already
    const imgs = item.querySelectorAll(".cursor-chip img");
    ["default", "pointer"].forEach((kind, i) => {
      if (!imgs[i]) return;
      const src = animationsOn ? `cursors/${pack}/${kind}.svg` : `cursors/${pack}/frames/${kind}-0.png`;
      if (imgs[i].getAttribute("src") !== src) imgs[i].setAttribute("src", src);
    });
  });
}

function packDisplayName(pack) {
  const item = themeItems.find((el) => el.dataset.pack === pack);
  const name = item ? item.querySelector(".theme-name") : null;
  if (!name) return pack;
  // First text node = "🐰 Honey Bunny "; strip the emoji so the label stays tidy.
  const raw = (name.childNodes[0] && name.childNodes[0].textContent || "").trim();
  return raw.replace(/^[^\p{L}\p{N}]+/u, "").trim() || pack;
}

function applyPreview(enabled, pack) {
  if (!previewPage) return;
  const c = previewCursors(pack);
  const def = enabled ? c.def : "auto";
  const ptr = enabled ? c.ptr : "pointer";
  previewPage.style.cursor = def;
  if (pvText) pvText.style.cursor = def;
  if (pvLink) pvLink.style.cursor = ptr;
  if (pvButton) pvButton.style.cursor = ptr;
  if (previewPackLabel) {
    previewPackLabel.textContent = enabled ? packDisplayName(pack) : "Cursors are OFF";
  }
}

// Visible = actually rendered. Chrome ≥97 keeps offsetParent non-null inside a
// closed <details> (content-visibility hiding), so offsetParent alone lies there.
function isVisible(el) {
  if (typeof el.checkVisibility === "function") return el.checkVisibility();
  return el.offsetParent !== null;
}

function revealItem(item) {
  // A pack inside a collapsed <details> must be visible to be the focus target.
  const details = item.closest("details");
  if (details && !details.open) details.open = true;
}

function render(enabled, pack) {
  toggle.checked = enabled;
  animToggle.checked = animationsOn;
  applyChipMotion();
  statusText.textContent = `Cursors: ${enabled ? "ON" : "OFF"}`;
  const safe = sanitizePack(pack);
  currentPack = safe;
  themeItems.forEach((item) => {
    const on = item.dataset.pack === safe;
    item.setAttribute("aria-checked", on ? "true" : "false");
    if (on) revealItem(item);
  });
  syncTabStops();
  applyPreview(enabled, safe);
}

// Roving tabindex: exactly one tab stop among the VISIBLE radios. The checked
// pack owns it; if its <details> is collapsed, the first visible radio does, so
// Tab never skips the picker entirely.
function syncTabStops() {
  const checked = themeItems.find((el) => el.getAttribute("aria-checked") === "true");
  let stop = checked && isVisible(checked) ? checked : null;
  if (!stop) stop = themeItems.find(isVisible) || checked || null;
  themeItems.forEach((el) => { el.tabIndex = el === stop ? 0 : -1; });
}

document.querySelectorAll(".theme-subgroup").forEach((d) => {
  d.addEventListener("toggle", syncTabStops);
});

async function saveAndBroadcast(enabled, pack) {
  const safe = sanitizePack(pack);
  render(enabled, safe);
  // Write straight to storage.local. Every tab's content script reacts via
  // chrome.storage.onChanged and applies the cursor live — no background hop needed.
  await storageSet({
    [STORAGE_KEY_ENABLED]: enabled,
    [STORAGE_KEY_PACK]: safe
  });
}

async function loadState() {
  const result = await storageGet([STORAGE_KEY_ENABLED, STORAGE_KEY_PACK, STORAGE_KEY_ANIM]);
  const enabled = typeof result[STORAGE_KEY_ENABLED] === "boolean" ? result[STORAGE_KEY_ENABLED] : true;
  // No stored choice: follow the system's reduced-motion setting, as pages do.
  animationsOn = typeof result[STORAGE_KEY_ANIM] === "boolean" ? result[STORAGE_KEY_ANIM] : !reducedMotion.matches;
  const stored = result[STORAGE_KEY_PACK];
  const pack = sanitizePack(stored);
  if (typeof stored === "string" && stored !== pack) {
    // A retired or unknown id: persist the replacement (the service worker does the same).
    await storageSet({ [STORAGE_KEY_PACK]: pack });
  }
  render(enabled, pack);
}

animToggle.addEventListener("change", () => {
  // An explicit choice, stored, always wins over the system setting.
  animationsOn = animToggle.checked;
  render(toggle.checked, getCurrentPack());
  void storageSet({ [STORAGE_KEY_ANIM]: animationsOn });
});

toggle.addEventListener("change", () => {
  void saveAndBroadcast(toggle.checked, getCurrentPack());
});

themeItems.forEach((item) => {
  item.addEventListener("click", () => {
    void saveAndBroadcast(toggle.checked, item.dataset.pack);
  });
});

// Arrow keys move selection through the visible radios (WAI-ARIA radiogroup
// pattern); Home/End jump to the ends. Enter/Space already fire click on <button>.
(function initRadioKeys() {
  const group = document.getElementById("packGroup");
  if (!group) return;
  group.addEventListener("keydown", (e) => {
    const item = e.target.closest && e.target.closest(".theme-item");
    if (!item) return;
    const visible = themeItems.filter(isVisible);
    const idx = visible.indexOf(item);
    if (idx === -1) return;
    let next = -1;
    if (e.key === "ArrowDown" || e.key === "ArrowRight") next = (idx + 1) % visible.length;
    else if (e.key === "ArrowUp" || e.key === "ArrowLeft") next = (idx - 1 + visible.length) % visible.length;
    else if (e.key === "Home") next = 0;
    else if (e.key === "End") next = visible.length - 1;
    if (next === -1) return;
    e.preventDefault();
    const target = visible[next];
    void saveAndBroadcast(toggle.checked, target.dataset.pack);
    target.focus();
  });
})();

// The preview link is a feel-only surface — never navigate the popup.
if (pvLink) pvLink.addEventListener("click", (e) => e.preventDefault());

function getCurrentPack() {
  return currentPack;
}

render(true, DEFAULT_PACK); // paint a sane default immediately; storage overrides below
void loadState();

// If the user (or the browser) limited site access — Chrome "On click"/"On specific
// sites", Firefox MV3 opt-in host permissions — cursors show on only some sites.
// That reads exactly like "it doesn't show", so say what to change.
(function checkSiteAccess() {
  const note = document.getElementById("coverageNote");
  if (!note || !hasChrome || !chrome.permissions || !chrome.permissions.contains) return;
  chrome.permissions.contains({ origins: ["<all_urls>"] }, (granted) => {
    if (chrome.runtime.lastError || granted) return;
    note.textContent = "Site access is limited, so cursors only show on some sites. " +
      "Set this extension to \"On all sites\" in your browser's extension settings.";
  });
})();

/* ── Author / Ko-fi Footer ── */
if (typeof LoveSparkFooter !== "undefined") {
  document.body.insertAdjacentHTML('beforeend', LoveSparkFooter.render());
}
