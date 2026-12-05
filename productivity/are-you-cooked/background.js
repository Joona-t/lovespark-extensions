// Are You Cooked? — background.js
// Two-tier escalation: mild once at 5, strict on every tab at 10+.
// One permission: storage (theme choice and two local counters). Tab URLs and
// titles are never read: chrome.tabs.query is only used to count tabs.
'use strict';

importScripts('lib/lovespark-stats.js');

const MILD_THRESHOLD      = 5;
const STRICT_THRESHOLD    = 10;
const WARNING_COOLDOWN_MS = 3000;

// Warning state lives in storage.session, read inside each event handler. A
// service worker that slept loses its globals, and an onCreated event that wakes
// it can run before an asynchronous restore at top level finishes, so the old
// globals (mildWarningDelivered, lastWarningTime) re-fired the mild warning and
// reset the cooldown on every cold wake.
async function getWarnState() {
  try {
    const s = await chrome.storage.session.get(['mildWarningDelivered', 'lastWarningTime']);
    return { mild: !!s.mildWarningDelivered, last: s.lastWarningTime || 0 };
  } catch (err) {
    console.warn('[AYC] session get', err);
    return { mild: false, last: 0 };
  }
}

function setWarnState(patch) {
  return chrome.storage.session.set(patch)
    .catch(err => console.warn('[AYC] session set', err));
}

// "Today" is the person's local calendar day (LoveSparkDay), not the UTC date.
async function resetIfNewDay(counterKey, dateKey) {
  const data = await chrome.storage.local.get(dateKey);
  if (LoveSparkDay.isNewLocalDay(data[dateKey])) {
    await chrome.storage.local.set({ [counterKey]: 0, [dateKey]: LoveSparkDay.todayKey() });
  }
}

function fireWarning(count, tabId, level) {
  const params = new URLSearchParams({ count, level });
  if (tabId != null) params.set('tabId', tabId);

  chrome.windows.create({
    url:     `warning.html?${params}`,
    type:    'popup',
    width:   level === 'strict' ? 400 : 380,
    height:  level === 'strict' ? 460 : 340,
    focused: true,
  }).catch(err => console.warn('[AYC] window create', err));
}

function updateBadge(count) {
  const text  = count > 0 ? String(count) : '';
  const color = count >= STRICT_THRESHOLD ? '#D63466'
              : count >= MILD_THRESHOLD   ? '#E8457C'
              : '#9E4D6E';
  chrome.action.setBadgeText({ text })
    .catch(err => console.warn('[AYC] badge text', err));
  chrome.action.setBadgeBackgroundColor({ color })
    .catch(err => console.warn('[AYC] badge color', err));
}

async function countTabs() {
  const tabs = await chrome.tabs.query({ windowType: 'normal' });
  return tabs.length;
}

// The badge text does not survive a browser restart, and onCreated/onRemoved do
// not fire for tabs restored at startup, so the badge was blank until the first
// tab opened or closed. Refresh it whenever the worker starts.
async function refreshBadge() {
  try { updateBadge(await countTabs()); }
  catch (err) { console.warn('[AYC] badge refresh', err); }
}

async function bumpWorstToday(count) {
  try {
    await resetIfNewDay('worstToday', 'ayc_worstResetDate');
    const { worstToday } = await chrome.storage.local.get('worstToday');
    if (count > (worstToday || 0)) {
      await chrome.storage.local.set({ worstToday: count });
    }
  } catch (err) {
    console.warn('[AYC] worstToday update', err);
  }
}

async function bumpMindfulHelp() {
  try {
    await resetIfNewDay('mindfulHelpToday', 'ayc_mindfulResetDate');
    const { mindfulHelpToday, mindfulHelpTotal } = await chrome.storage.local.get([
      'mindfulHelpToday', 'mindfulHelpTotal',
    ]);
    await chrome.storage.local.set({
      mindfulHelpToday: (mindfulHelpToday || 0) + 1,
      mindfulHelpTotal: (mindfulHelpTotal || 0) + 1,
    });
  } catch (err) {
    console.warn('[AYC] mindful counter', err);
  }
}

chrome.tabs.onCreated.addListener(async (tab) => {
  let count;
  try { count = await countTabs(); } catch { return; }

  updateBadge(count);
  bumpWorstToday(count);

  const state = await getWarnState();

  // Cooldown: skip if a warning was just shown
  const now = Date.now();
  if (now - state.last < WARNING_COOLDOWN_MS) return;

  // 10+ tabs: strict popup on EVERY new tab
  if (count >= STRICT_THRESHOLD) {
    await setWarnState({ mildWarningDelivered: true, lastWarningTime: now });
    fireWarning(count, tab.id, 'strict');
    return;
  }

  // 5 tabs: mild popup once
  if (count >= MILD_THRESHOLD && !state.mild) {
    await setWarnState({ mildWarningDelivered: true, lastWarningTime: now });
    fireWarning(count, null, 'mild');
  }
});

chrome.tabs.onRemoved.addListener(async () => {
  let count;
  try { count = await countTabs(); } catch { return; }

  updateBadge(count);

  if (count < MILD_THRESHOLD) setWarnState({ mildWarningDelivered: false });
});

chrome.runtime.onMessage.addListener((msg, sender) => {
  if (sender.id !== chrome.runtime.id) return;
  if (msg.action === 'closeTab' && typeof msg.tabId === 'number' && msg.tabId > 0) {
    chrome.tabs.remove(msg.tabId)
      .catch(err => console.warn('[AYC] tabs.remove', err));
    bumpMindfulHelp();
  }
});

chrome.runtime.onStartup.addListener(refreshBadge);
chrome.runtime.onInstalled.addListener(refreshBadge);

// Every worker start: badge from the real count, day counters on the local day.
refreshBadge();
resetIfNewDay('worstToday', 'ayc_worstResetDate')
  .catch(err => console.warn('[AYC] worstToday reset', err));
resetIfNewDay('mindfulHelpToday', 'ayc_mindfulResetDate')
  .catch(err => console.warn('[AYC] mindful reset', err));
