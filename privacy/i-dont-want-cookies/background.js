'use strict';

const DEFAULTS = {
  bannersHiddenToday: 0,
  bannersHiddenTotal: 0,
  lastResetDate: todayStr(),
  whitelistedDomains: [],
  isEnabled: true,
  autoDecline: false,
};

// Keys written by earlier versions and no longer used. `domainStats` was a per-site
// tally of where banners were hidden (a browsing-history proxy kept without asking);
// `darkMode` was replaced by the shared `theme` key.
const RETIRED_KEYS = ['domainStats', 'darkMode'];

function todayStr() {
  return new Date().toISOString().slice(0, 10);
}

// ── Init ──────────────────────────────────────────────────────────────────────

chrome.runtime.onInstalled.addListener(async ({ reason }) => {
  if (reason === 'install') {
    await chrome.storage.local.set(DEFAULTS);
  } else {
    const existing = await chrome.storage.local.get(null);
    const fill = {};
    for (const [k, v] of Object.entries(DEFAULTS)) {
      if (!(k in existing)) fill[k] = v;
    }
    // The old settings switch "Dark mode" stored darkMode; the popup now reads only theme.
    if (existing.darkMode && !existing.theme) fill.theme = 'dark';
    if (Object.keys(fill).length) await chrome.storage.local.set(fill);
    await chrome.storage.local.remove(RETIRED_KEYS);
  }

  chrome.action.setBadgeBackgroundColor({ color: '#FF69B4' });
  scheduleAlarms();
});

chrome.runtime.onStartup.addListener(() => {
  scheduleAlarms();
  chrome.action.setBadgeBackgroundColor({ color: '#FF69B4' });
});

// Every read-modify-write of storage goes through this chain, so two tabs reporting
// at the same moment cannot both read the old total and lose one report.
let writeChain = Promise.resolve();
function serialised(fn) {
  const run = writeChain.then(fn, fn);
  writeChain = run.catch((err) => console.warn('[cookie-banner-blocker] storage update failed:', err));
  return run;
}

// ── Alarms ────────────────────────────────────────────────────────────────────

function scheduleAlarms() {
  chrome.alarms.create('dailyReset', { periodInMinutes: 60 });
}

chrome.alarms.onAlarm.addListener(async (alarm) => {
  if (alarm.name === 'dailyReset') await serialised(checkDailyReset);
});

async function checkDailyReset() {
  const { lastResetDate } = await chrome.storage.local.get('lastResetDate');
  if (lastResetDate !== todayStr()) {
    await chrome.storage.local.set({ bannersHiddenToday: 0, lastResetDate: todayStr() });
    chrome.action.setBadgeText({ text: '0' });
  }
}

// ── Badge ─────────────────────────────────────────────────────────────────────

async function updateBadge(count) {
  await chrome.action.setBadgeText({ text: count >= 1000 ? `${Math.floor(count / 1000)}k` : String(count) });
}

// ── Message handling ──────────────────────────────────────────────────────────

chrome.runtime.onMessage.addListener((msg, _sender, sendResponse) => {
  handle(msg, _sender).then(sendResponse).catch((e) => sendResponse({ error: e.message }));
  return true;
});

async function handle(msg, sender) {
  switch (msg.type) {

    case 'HIDDEN': {
      const count = Number.isInteger(msg.count) && msg.count > 0 ? msg.count : 0;
      if (!count) return { ok: false };
      return serialised(async () => {
        const data = await chrome.storage.local.get(['bannersHiddenToday', 'bannersHiddenTotal']);
        const newToday = (data.bannersHiddenToday || 0) + count;
        const newTotal = (data.bannersHiddenTotal || 0) + count;
        await chrome.storage.local.set({ bannersHiddenToday: newToday, bannersHiddenTotal: newTotal });
        await updateBadge(newToday);
        return { ok: true };
      });
    }

    case 'GET_STATS': {
      return chrome.storage.local.get([
        'bannersHiddenToday', 'bannersHiddenTotal', 'lastResetDate',
        'whitelistedDomains', 'isEnabled', 'autoDecline',
      ]);
    }

    case 'SET_ENABLED': {
      await chrome.storage.local.set({ isEnabled: msg.enabled });
      return { ok: true };
    }

    case 'SET_AUTO_DECLINE': {
      await chrome.storage.local.set({ autoDecline: msg.autoDecline });
      return { ok: true };
    }

    case 'ADD_WHITELIST': {
      return serialised(async () => {
        const { whitelistedDomains } = await chrome.storage.local.get('whitelistedDomains');
        const list = whitelistedDomains || [];
        if (!list.includes(msg.domain)) list.push(msg.domain);
        await chrome.storage.local.set({ whitelistedDomains: list });
        return { ok: true };
      });
    }

    case 'REMOVE_WHITELIST': {
      return serialised(async () => {
        const { whitelistedDomains } = await chrome.storage.local.get('whitelistedDomains');
        const list = (whitelistedDomains || []).filter((d) => d !== msg.domain);
        await chrome.storage.local.set({ whitelistedDomains: list });
        return { ok: true };
      });
    }

    case 'SET_WHITELIST': {
      await chrome.storage.local.set({ whitelistedDomains: msg.domains });
      return { ok: true };
    }

    case 'RESET_STATS': {
      return serialised(async () => {
        await chrome.storage.local.set({
          bannersHiddenToday: 0,
          bannersHiddenTotal: 0,
          lastResetDate: todayStr(),
        });
        await chrome.action.setBadgeText({ text: '0' });
        return { ok: true };
      });
    }

    default:
      return { error: 'Unknown message' };
  }
}

// Settings propagation handled via chrome.storage.onChanged in content scripts
