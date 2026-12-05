'use strict';

// Theme menu: the shared LoveSparkTheme (lib/lovespark-theme.js) makes the dropdown a
// keyboard-operable menu button. An old dark-mode choice with no theme picked yet is kept.
chrome.storage.local.get(['theme', 'darkMode'], ({ theme, darkMode }) => {
  if (!theme && darkMode) chrome.storage.local.set({ theme: 'dark' }, () => LoveSparkTheme.init());
  else LoveSparkTheme.init();
});

// ── DOM refs ─────────────────────────────────────────────
const statusIcon = document.getElementById('status-icon');
const statusText = document.getElementById('status-text');
const cuteMsg = document.getElementById('cute-msg');
const toggleEl = document.getElementById('main-toggle');
const todayEl = document.getElementById('stat-today');
const totalEl = document.getElementById('stat-total');

// ── State ────────────────────────────────────────────────
let isEnabled = true;
let prevToday = 0;
let prevTotal = 0;
let msgIndex = 0;
let rotateTimer = null;
const reduceMotion = window.matchMedia('(prefers-reduced-motion: reduce)');

// ── Cute messages ────────────────────────────────────────
const CUTE_MSGS = [
  'Clean links, clear mind 💕',
  'No trackers here, bestie! ✨',
  'Your links are sparkling! 🌸',
  'Privacy is beautiful! 💖',
  'Stripped with love! 🧹',
  'Trackers? Never heard of them 🛡️',
  'Browse freely, bestie! ✨',
  'Keeping your URLs tidy! 💕',
];

// ── Helpers ──────────────────────────────────────────────
// Every call to the worker goes through here. background.js answers { error } when a
// handler throws; that becomes a rejection too, so each caller handles both failures.
async function sendMsg(msg) {
  const res = await chrome.runtime.sendMessage(msg);
  if (!res || res.error) throw new Error(typeof res?.error === 'string' ? res.error : 'worker error');
  return res;
}

function easeOut(t) {
  return 1 - Math.pow(1 - t, 3);
}

function animateCount(el, from, to, duration) {
  if (from === to || reduceMotion.matches) { el.textContent = to.toLocaleString(); return; }
  const start = performance.now();
  const step = (now) => {
    const t = Math.min((now - start) / duration, 1);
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

function updateStatusUI(enabled) {
  if (enabled) {
    statusIcon.textContent = '✨';
    statusIcon.classList.remove('paused');
    statusText.textContent = 'Links are clean!';
  } else {
    statusIcon.textContent = '⏸️';
    statusIcon.classList.add('paused');
    statusText.textContent = 'Paused';
  }
}

function rotateCuteMsg() {
  msgIndex = (msgIndex + 1) % CUTE_MSGS.length;
  cuteMsg.style.opacity = '0';
  setTimeout(() => {
    cuteMsg.textContent = CUTE_MSGS[msgIndex];
    cuteMsg.style.opacity = '1';
  }, 200);
}

// The message changes every 3.5 s only while the popup is visible, and stays put when
// the person asks for reduced motion (a timer chain, not setInterval, so it really stops).
function scheduleRotation() {
  clearTimeout(rotateTimer);
  rotateTimer = null;
  if (document.hidden || reduceMotion.matches) return;
  rotateTimer = setTimeout(() => {
    rotateCuteMsg();
    scheduleRotation();
  }, 3500);
}
document.addEventListener('visibilitychange', scheduleRotation);
reduceMotion.addEventListener('change', scheduleRotation);

// ── Toggle handler ───────────────────────────────────────
// The switch shows what is saved: if the worker could not save it, it goes back.
toggleEl.addEventListener('change', async () => {
  const wanted = toggleEl.checked;
  isEnabled = wanted;
  updateStatusUI(wanted);
  try {
    await sendMsg({ type: 'SET_ENABLED', enabled: wanted });
  } catch (e) {
    isEnabled = !wanted;
    toggleEl.checked = !wanted;
    updateStatusUI(!wanted);
    console.warn('[link-cleaner] pause switch not saved:', e.message);
  }
});

// ── Real-time updates via storage.onChanged ──────────────
chrome.storage.onChanged.addListener((changes, area) => {
  if (area !== 'local') return;

  if (changes.isEnabled !== undefined) {
    isEnabled = changes.isEnabled.newValue !== false;
    toggleEl.checked = isEnabled;
    updateStatusUI(isEnabled);
  }

  if (changes.trackersStrippedToday) {
    const newVal = changes.trackersStrippedToday.newValue || 0;
    if (newVal !== prevToday) {
      animateCount(todayEl, prevToday, newVal, 300);
      popEl(todayEl);
      prevToday = newVal;
    }
  }

  if (changes.trackersStrippedTotal) {
    const newVal = changes.trackersStrippedTotal.newValue || 0;
    if (newVal !== prevTotal) {
      animateCount(totalEl, prevTotal, newVal, 300);
      prevTotal = newVal;
    }
  }
});

// ── Init ─────────────────────────────────────────────────
async function init() {
  // If the worker cannot answer, read the same keys from storage directly, so the switch
  // and counters still show the saved state (today's counter may predate the daily reset).
  let data;
  try {
    data = await sendMsg({ type: 'GET_STATS' });
  } catch (e) {
    console.warn('[link-cleaner] worker unreachable, reading storage:', e.message);
    data = await chrome.storage.local.get(['trackersStrippedToday', 'trackersStrippedTotal', 'isEnabled']);
  }

  isEnabled = data.isEnabled !== false;
  toggleEl.checked = isEnabled;
  updateStatusUI(isEnabled);

  const today = data.trackersStrippedToday || 0;
  const total = data.trackersStrippedTotal || 0;

  animateCount(todayEl, 0, today, 600);
  animateCount(totalEl, 0, total, 800);
  prevToday = today;
  prevTotal = total;

  scheduleRotation();
}

init();

/* ── Author / Ko-fi Footer ── */
document.body.insertAdjacentHTML('beforeend', LoveSparkFooter.render());
