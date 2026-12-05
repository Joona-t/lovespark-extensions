'use strict';

// ── DOM refs ──────────────────────────────────────────────────────────────────
const toggleEnabled   = document.getElementById('toggle-enabled');
const toggleAutoDecl  = document.getElementById('toggle-auto-decline');
const toggleDark      = document.getElementById('toggle-dark');
const statToday       = document.getElementById('stat-today');
const statTotal       = document.getElementById('stat-total');
const exportCsvBtn    = document.getElementById('export-csv');
const resetStatsBtn   = document.getElementById('reset-stats');
const wlInput         = document.getElementById('wl-input');
const wlAddBtn        = document.getElementById('wl-add');
const wlList          = document.getElementById('wl-list');
const wlImportBtn     = document.getElementById('wl-import');
const wlExportBtn     = document.getElementById('wl-export');
const wlFile          = document.getElementById('wl-file');

let whitelistedDomains = [];
let cachedStats = {};

// ── Init ──────────────────────────────────────────────────────────────────────
async function init() {
  document.getElementById('ext-version').textContent = 'v' + chrome.runtime.getManifest().version;
  const [data, { theme }] = await Promise.all([
    chrome.runtime.sendMessage({ type: 'GET_STATS' }),
    chrome.storage.local.get('theme'),
  ]);
  cachedStats = data;
  applyState(data);
  toggleDark.checked = theme === 'dark';
}

function applyState(data) {
  toggleEnabled.checked  = data.isEnabled !== false;
  toggleAutoDecl.checked = !!data.autoDecline;

  statToday.textContent = (data.bannersHiddenToday || 0).toLocaleString();
  statTotal.textContent = (data.bannersHiddenTotal || 0).toLocaleString();

  whitelistedDomains = data.whitelistedDomains || [];
  renderWhitelist();
}

// ── Toggles ───────────────────────────────────────────────────────────────────
// A toggle shows what is saved. If the worker cannot be reached, or answers with an
// error (background.js replies { error } when a handler throws), the toggle goes back.
async function saveToggle(input, msg) {
  const wanted = input.checked;
  try {
    const res = await chrome.runtime.sendMessage(msg);
    if (!res || res.error) throw new Error((res && res.error) || 'no reply');
  } catch (e) {
    input.checked = !wanted;
    console.warn('[IDWC] setting not saved:', e.message);
  }
}

toggleEnabled.addEventListener('change', () =>
  saveToggle(toggleEnabled, { type: 'SET_ENABLED', enabled: toggleEnabled.checked }));

toggleAutoDecl.addEventListener('change', () =>
  saveToggle(toggleAutoDecl, { type: 'SET_AUTO_DECLINE', autoDecline: toggleAutoDecl.checked }));

// ── Dark popup ────────────────────────────────────────────────────────────────
// Writes the same `theme` key the popup's Change Theme menu uses (the old darkMode key
// was ignored by the popup as soon as any theme had been chosen).
toggleDark.addEventListener('change', () =>
  chrome.storage.local.set({ theme: toggleDark.checked ? 'dark' : 'retro' })
);

// ── Stats: export + reset ─────────────────────────────────────────────────────
exportCsvBtn.addEventListener('click', () => {
  const rows = [['Metric', 'Value'],
    ['Banners Hidden Today', cachedStats.bannersHiddenToday || 0],
    ['Banners Hidden Total', cachedStats.bannersHiddenTotal || 0],
    ['Last Reset', cachedStats.lastResetDate || '—'],
  ];
  downloadText('idwc-stats.csv', rows.map((r) => r.join(',')).join('\n'), 'text/csv');
});

resetStatsBtn.addEventListener('click', async () => {
  if (!confirm('Reset all stats? This cannot be undone.')) return;
  await chrome.runtime.sendMessage({ type: 'RESET_STATS' });
  statToday.textContent = '0';
  statTotal.textContent = '0';
  cachedStats.bannersHiddenToday = 0;
  cachedStats.bannersHiddenTotal = 0;
});

// ── Whitelist ─────────────────────────────────────────────────────────────────
function renderWhitelist() {
  wlList.replaceChildren();
  if (!whitelistedDomains.length) {
    const li = document.createElement('li');
    li.className = 'wl-empty';
    li.textContent = 'No whitelisted sites yet 🩷';
    wlList.appendChild(li);
    return;
  }
  whitelistedDomains.forEach((domain) => {
    const li = document.createElement('li');
    li.className = 'wl-item';
    const span = document.createElement('span');
    span.className = 'wl-domain';
    span.textContent = domain;
    const btn = document.createElement('button');
    btn.className = 'wl-remove';
    btn.dataset.domain = domain;
    btn.setAttribute('aria-label', 'Remove ' + domain);
    btn.textContent = '✕';
    li.appendChild(span);
    li.appendChild(btn);
    wlList.appendChild(li);
  });
}

wlList.addEventListener('click', async (e) => {
  const btn = e.target.closest('.wl-remove');
  if (!btn) return;
  const domain = btn.dataset.domain;
  await chrome.runtime.sendMessage({ type: 'REMOVE_WHITELIST', domain });
  whitelistedDomains = whitelistedDomains.filter((d) => d !== domain);
  renderWhitelist();
});

wlAddBtn.addEventListener('click', addDomain);
wlInput.addEventListener('keydown', (e) => { if (e.key === 'Enter') addDomain(); });

async function addDomain() {
  const raw = wlInput.value.trim().toLowerCase();
  if (!raw) return;
  const domain = raw.replace(/^https?:\/\//, '').replace(/^www\./, '').split('/')[0];
  if (!domain) return;

  if (!whitelistedDomains.includes(domain)) {
    await chrome.runtime.sendMessage({ type: 'ADD_WHITELIST', domain });
    whitelistedDomains.push(domain);
    renderWhitelist();
  }
  wlInput.value = '';
}

wlImportBtn.addEventListener('click', () => wlFile.click());

wlFile.addEventListener('change', async () => {
  const file = wlFile.files[0];
  if (!file) return;
  const text = await file.text();
  let domains = [];
  try {
    const parsed = JSON.parse(text);
    if (Array.isArray(parsed)) domains = parsed.filter((d) => typeof d === 'string');
  } catch (_) {
    domains = text.split(/\r?\n/).map((l) => l.trim()).filter(Boolean);
  }
  const merged = [...new Set([...whitelistedDomains, ...domains])];
  await chrome.runtime.sendMessage({ type: 'SET_WHITELIST', domains: merged });
  whitelistedDomains = merged;
  renderWhitelist();
  wlFile.value = '';
});

wlExportBtn.addEventListener('click', () =>
  downloadText('idwc-whitelist.json', JSON.stringify(whitelistedDomains, null, 2), 'application/json')
);

// ── Helpers ───────────────────────────────────────────────────────────────────
function downloadText(filename, content, mime) {
  const a = Object.assign(document.createElement('a'), {
    href: URL.createObjectURL(new Blob([content], { type: mime })),
    download: filename,
  });
  a.click();
  URL.revokeObjectURL(a.href);
}

// Refresh stats every 5s
setInterval(async () => {
  const data = await chrome.runtime.sendMessage({ type: 'GET_STATS' });
  statToday.textContent = (data.bannersHiddenToday || 0).toLocaleString();
  statTotal.textContent = (data.bannersHiddenTotal || 0).toLocaleString();
  cachedStats = data;
}, 5000);

init();
