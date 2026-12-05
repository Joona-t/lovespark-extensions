'use strict';

// Theme dropdown: the shared menu button (lib/lovespark-theme.js) gives the keyboard
// support (Enter/Space/arrows/Escape) and the ARIA state.
LoveSparkTheme.init();

const CUTE_MSGS = [
  'Cookie-free zone! 💕',
  'No tracking here, bestie! ✨',
  'Browse in peace! 🌸',
  'Consent fatigue? Not today! 💖',
  'Your banners are gone 🚫🍪',
  'Clean web, happy you! 💅',
];

let currentDomain = null;
let whitelistedDomains = [];
let msgIndex = 0;
let prevToday = 0;

// ── DOM refs ──────────────────────────────────────────────────────────────────
const cookieIconEl   = document.getElementById('cookie-icon');
const statusTextEl   = document.getElementById('status-text');
const cuteMsgEl      = document.getElementById('cute-msg');
const mainToggle     = document.getElementById('main-toggle');
const autoDeclineEl  = document.getElementById('auto-decline-toggle');
const todayEl        = document.getElementById('stat-today');
const totalEl        = document.getElementById('stat-total');
const domainEl       = document.getElementById('site-domain');
const wlBtn          = document.getElementById('whitelist-btn');
const settingsFooter = document.getElementById('settings-footer-btn');

// ── Init ──────────────────────────────────────────────────────────────────────
async function init() {
  try {
    const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
    if (tab?.url) {
      try { currentDomain = new URL(tab.url).hostname.replace(/^www\./, ''); } catch (err) { console.warn('[cookie-banner-blocker] tab URL not parsed:', err); }
    }
  } catch (err) { console.warn('[cookie-banner-blocker] active tab not read:', err); }

  const data = await chrome.runtime.sendMessage({ type: 'GET_STATS' });
  applyState(data);

  animateCount(todayEl, 0, data.bannersHiddenToday || 0, 600);
  animateCount(totalEl, 0, data.bannersHiddenTotal || 0, 800);
  prevToday = data.bannersHiddenToday || 0;

  if (currentDomain) {
    domainEl.textContent = currentDomain;
    updateWlBtn();
  }

  setInterval(rotateCuteMsg, 3500);
  setInterval(pollStats, 2000);
}

// ── State ─────────────────────────────────────────────────────────────────────
function applyState(data) {
  whitelistedDomains = data.whitelistedDomains || [];
  mainToggle.checked     = data.isEnabled !== false;
  autoDeclineEl.checked  = !!data.autoDecline;
  updateStatusUI(data.isEnabled !== false);
  updateWlBtn();
}

function updateStatusUI(enabled) {
  if (enabled) {
    cookieIconEl.textContent = '🚫';
    cookieIconEl.classList.remove('paused');
    statusTextEl.textContent = 'Cookie-Free! ✨';
    statusTextEl.classList.remove('paused');
  } else {
    cookieIconEl.textContent = '🍪';
    cookieIconEl.classList.add('paused');
    statusTextEl.textContent = 'Paused';
    statusTextEl.classList.add('paused');
  }
}

function updateWlBtn() {
  if (!currentDomain) return;
  const isWL = whitelistedDomains.includes(currentDomain);
  wlBtn.textContent = isWL ? '✓ Allowed' : '☆ Allow';
  wlBtn.classList.toggle('active', isWL);
  wlBtn.setAttribute('aria-pressed', String(isWL));
}

// ── Counter animation ─────────────────────────────────────────────────────────
function easeOut(t) { return 1 - (1 - t) ** 3; }

function animateCount(el, from, to, dur) {
  if (from === to) { el.textContent = to.toLocaleString(); return; }
  const start = performance.now();
  const step = (now) => {
    const t = Math.min((now - start) / dur, 1);
    el.textContent = Math.round(from + (to - from) * easeOut(t)).toLocaleString();
    if (t < 1) requestAnimationFrame(step);
  };
  requestAnimationFrame(step);
}

function popEl(el) {
  el.classList.remove('popping');
  void el.offsetWidth;
  el.classList.add('popping');
  el.addEventListener('animationend', () => el.classList.remove('popping'), { once: true });
}

// ── Rotate message ────────────────────────────────────────────────────────────
function rotateCuteMsg() {
  msgIndex = (msgIndex + 1) % CUTE_MSGS.length;
  cuteMsgEl.style.opacity = '0';
  setTimeout(() => {
    cuteMsgEl.textContent = CUTE_MSGS[msgIndex];
    cuteMsgEl.style.opacity = '1';
  }, 200);
}

// ── Poll stats while open ─────────────────────────────────────────────────────
async function pollStats() {
  let data;
  try {
    data = await chrome.runtime.sendMessage({ type: 'GET_STATS' });
  } catch (_) {
    return; // worker not reachable this time: the counts shown stay, the next poll (2 s) retries
  }
  if (!data || data.error) return;
  const newToday = data.bannersHiddenToday || 0;
  if (newToday !== prevToday) {
    animateCount(todayEl, prevToday, newToday, 300);
    popEl(todayEl);
    prevToday = newToday;
  }
  totalEl.textContent = (data.bannersHiddenTotal || 0).toLocaleString();
}

// ── Events ────────────────────────────────────────────────────────────────────
// A toggle shows what is saved. If the worker cannot be reached, or answers with an
// error (background.js replies { error } when a handler throws), the toggle goes back.
async function saveToggle(input, msg, onRevert) {
  const wanted = input.checked;
  try {
    const res = await chrome.runtime.sendMessage(msg);
    if (!res || res.error) throw new Error((res && res.error) || 'no reply');
  } catch (e) {
    input.checked = !wanted;
    if (onRevert) onRevert(!wanted);
    console.warn('[IDWC] setting not saved:', e.message);
  }
}

mainToggle.addEventListener('change', () => {
  updateStatusUI(mainToggle.checked);
  saveToggle(mainToggle, { type: 'SET_ENABLED', enabled: mainToggle.checked }, updateStatusUI);
});

autoDeclineEl.addEventListener('change', () =>
  saveToggle(autoDeclineEl, { type: 'SET_AUTO_DECLINE', autoDecline: autoDeclineEl.checked }));

wlBtn.addEventListener('click', async () => {
  if (!currentDomain) return;
  const isWL = whitelistedDomains.includes(currentDomain);
  if (isWL) {
    await chrome.runtime.sendMessage({ type: 'REMOVE_WHITELIST', domain: currentDomain });
    whitelistedDomains = whitelistedDomains.filter((d) => d !== currentDomain);
  } else {
    await chrome.runtime.sendMessage({ type: 'ADD_WHITELIST', domain: currentDomain });
    whitelistedDomains.push(currentDomain);
  }
  updateWlBtn();
});

settingsFooter.addEventListener('click', () => chrome.runtime.openOptionsPage());

init();

/* ── Author / Ko-fi Footer ── */
document.body.insertAdjacentHTML('beforeend', LoveSparkFooter.render());
