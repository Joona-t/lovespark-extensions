// LoveSpark Focus — background.js (Service Worker)
// Single source of truth for timer state. Uses chrome.alarms for reliable timing.
'use strict';

// LoveSparkDay.todayKey(): the local calendar date (shared lib, lib/lovespark-stats.js)
// importScripts exists only in a service worker; a background-scripts build (Firefox)
// must list lib/lovespark-stats.js before background.js instead.
if (typeof importScripts === 'function') importScripts('lib/lovespark-stats.js');

// ── Default storage values ──────────────────────────────────────────────────

const DEFAULTS = {
  // Timer state
  timerState: 'idle',
  sessionType: 'focus',
  endTime: null,
  remainingSeconds: null,
  currentCyclePosition: 0,

  // Stats
  sessionsCompletedToday: 0,
  totalSessionsCompleted: 0,
  focusMinutesToday: 0,
  focusMinutesTotal: 0,
  currentStreak: 0,
  longestStreak: 0,
  lastSessionDate: null,
  lastResetDate: todayStr(),

  // Settings
  focusDuration: 25,
  shortBreakDuration: 5,
  longBreakDuration: 15,
  longBreakInterval: 4,
  autoStartBreaks: true,
  autoStartFocus: false,

  // Site blocking
  blockedSites: [
    'reddit.com', 'twitter.com', 'x.com', 'youtube.com',
    'instagram.com', 'tiktok.com', 'facebook.com',
    'twitch.tv', 'discord.com', '9gag.com'
  ],
  siteBlockingEnabled: true,

  // Tasks
  currentTask: '',
  completedTasks: [],
  tasks: [],
  activeTaskId: null,

  // Overlay
  overlayVisible: true,
  overlayMinimized: false,
  overlayPosition: { x: null, y: null },

  // Sound
  soundEnabled: false,
  soundVolume: 0.5,
  lastChimeTime: null,
};

// "Today" is the local calendar day, so the daily counters and the streak roll over at
// local midnight (toISOString() gave the UTC date, which rolls at 02:00 in Helsinki).
function todayStr() {
  return LoveSparkDay.todayKey();
}

function yesterdayStr() {
  const d = new Date();
  d.setDate(d.getDate() - 1);
  return LoveSparkDay.todayKey(d);
}

// ── Storage helpers ─────────────────────────────────────────────────────────

async function getAll() {
  return chrome.storage.local.get(null);
}

async function get(...keys) {
  return chrome.storage.local.get(keys.length === 1 ? keys[0] : keys);
}

async function set(obj) {
  return chrome.storage.local.set(obj);
}

// ── Storage initialization ──────────────────────────────────────────────────

let _initialized = false;

async function initStorage() {
  if (_initialized) return;
  _initialized = true;

  const existing = await getAll();
  const today = todayStr();
  const updates = {};

  // Set any missing keys to defaults
  for (const [key, val] of Object.entries(DEFAULTS)) {
    if (!(key in existing)) updates[key] = val;
  }

  // Daily reset
  const resetDate = existing.lastResetDate || today;
  if (resetDate !== today) {
    updates.sessionsCompletedToday = 0;
    updates.focusMinutesToday = 0;
    updates.lastResetDate = today;
  }

  if (Object.keys(updates).length > 0) await set(updates);

  // 1.1.46 and older kept a 5-second 'stateSave' alarm running during a session. The
  // running timer needs only its stored endTime, so drop it if an update left it behind.
  await chrome.alarms.clear('stateSave');

  // Recover timer if it was running when service worker was killed
  await recoverTimer(existing);

  await updateBadge();
}

// If the service worker was killed mid-session, recover gracefully
async function recoverTimer(data) {
  if (!data.timerState) return;

  if (data.timerState === 'running' && data.endTime) {
    const now = Date.now();
    if (data.endTime <= now) {
      // Session ended while we were asleep — handle it now
      await completeSessionOnce();
    } else {
      // Still running — recreate alarms in case they were lost (system sleep)
      const remainingMs = data.endTime - now;
      await chrome.alarms.clear('sessionEnd');
      await chrome.alarms.create('sessionEnd', { delayInMinutes: remainingMs / 60000 });
      await scheduleBadgeAlarm();
    }
  }
}

// ── Badge update ────────────────────────────────────────────────────────────

async function updateBadge() {
  const data = await get('timerState', 'sessionType', 'endTime', 'remainingSeconds');

  if (data.timerState === 'running' && data.endTime) {
    const remaining = Math.max(0, Math.ceil((data.endTime - Date.now()) / 1000));
    const mm = Math.floor(remaining / 60);
    chrome.action.setBadgeText({ text: `${mm}m` });
    const isBreak = data.sessionType === 'shortBreak' || data.sessionType === 'longBreak';
    chrome.action.setBadgeBackgroundColor({ color: isBreak ? '#C084FC' : '#FF69B4' });
    chrome.action.setBadgeTextColor({ color: '#FFFFFF' });
  } else if (data.timerState === 'paused') {
    chrome.action.setBadgeText({ text: '⏸' });
    chrome.action.setBadgeBackgroundColor({ color: '#c04880' });
    chrome.action.setBadgeTextColor({ color: '#FFFFFF' });
  } else {
    chrome.action.setBadgeText({ text: '' });
  }
}

// Update badge every 60s while running (alarm-based)
async function scheduleBadgeAlarm() {
  await chrome.alarms.create('badgeTick', { periodInMinutes: 1 });
}

// ── Timer state machine ─────────────────────────────────────────────────────

async function startTimer(overrideRemaining) {
  const data = await getAll();
  const seconds = overrideRemaining != null
    ? overrideRemaining
    : getDurationSeconds(data.sessionType, data);

  if (seconds <= 0) return;

  const endTime = Date.now() + seconds * 1000;

  // Cancel any existing alarm (and a pending auto-start: this start replaces it)
  await chrome.alarms.clear('sessionEnd');
  await chrome.alarms.clear('autoStart');

  // Set alarm for session end (fractional minutes supported)
  const delayMinutes = seconds / 60;
  await chrome.alarms.create('sessionEnd', { delayInMinutes: delayMinutes });

  await set({
    timerState: 'running',
    endTime,
    remainingSeconds: null,
  });

  // No periodic save: while running, the state is the stored endTime, and every page
  // (and the worker after it wakes) computes the remaining time from it.

  // Enable site blocking if this is a focus session
  if (data.sessionType === 'focus') {
    await enableSiteBlocking(data.blockedSites, data.siteBlockingEnabled);
  }

  await updateBadge();
  await scheduleBadgeAlarm();
}

async function pauseTimer() {
  const data = await get('timerState', 'endTime');
  if (data.timerState !== 'running' || !data.endTime) return;

  const remaining = Math.max(0, Math.ceil((data.endTime - Date.now()) / 1000));

  await chrome.alarms.clear('sessionEnd');
  await chrome.alarms.clear('badgeTick');

  await set({
    timerState: 'paused',
    endTime: null,
    remainingSeconds: remaining,
  });

  await updateBadge();
}

async function resumeTimer() {
  const data = await get('timerState', 'remainingSeconds');
  if (data.timerState !== 'paused') return;
  await startTimer(data.remainingSeconds);
}

async function resetTimer() {
  await chrome.alarms.clear('sessionEnd');
  await chrome.alarms.clear('badgeTick');
  await chrome.alarms.clear('autoStart');

  // Keep sessionType but go idle
  await set({
    timerState: 'idle',
    endTime: null,
    remainingSeconds: null,
  });

  // Disable site blocking on reset
  await disableSiteBlocking();
  await updateBadge();
}

// ── Session completion ──────────────────────────────────────────────────────

// The session-end alarm and the startup recovery can both find an expired session in the
// same worker; only one of them may count it.
let completionInFlight = null;

function completeSessionOnce() {
  if (!completionInFlight) {
    completionInFlight = handleSessionComplete().finally(() => { completionInFlight = null; });
  }
  return completionInFlight;
}

async function handleSessionComplete() {
  const data = await getAll();
  if (data.timerState !== 'running') return; // already counted (or reset meanwhile)
  // The session is over: its alarms go with it (1.1.46 left badgeTick and stateSave running).
  await chrome.alarms.clear('sessionEnd');
  await chrome.alarms.clear('badgeTick');
  const today = todayStr();

  const wasFocus = data.sessionType === 'focus';
  let cyclePos = data.currentCyclePosition || 0;
  let sessionsToday = data.sessionsCompletedToday || 0;
  let sessionsTotal = data.totalSessionsCompleted || 0;
  const updates = {};

  if (wasFocus) {
    cyclePos = (cyclePos + 1) % (data.longBreakInterval || 4);
    sessionsToday += 1;
    sessionsTotal += 1;
    updates.currentCyclePosition = cyclePos;
    updates.sessionsCompletedToday = sessionsToday;
    updates.totalSessionsCompleted = sessionsTotal;
    if (today !== data.lastResetDate) {
      updates.sessionsCompletedToday = 1;
      updates.focusMinutesToday = 0;
      updates.lastResetDate = today;
    }

    // Focus minutes tracking
    const focusMins = data.focusDuration || 25;
    updates.focusMinutesToday = (data.focusMinutesToday || 0) + focusMins;
    updates.focusMinutesTotal = (data.focusMinutesTotal || 0) + focusMins;

    // Streak tracking
    const lastSessionDate = data.lastSessionDate;
    const yesterday = yesterdayStr();
    if (lastSessionDate === yesterday) {
      updates.currentStreak = (data.currentStreak || 0) + 1;
    } else if (lastSessionDate === today) {
      // Same day — streak stays the same
    } else if (!lastSessionDate) {
      updates.currentStreak = 1;
    } else {
      updates.currentStreak = 1;
    }
    updates.lastSessionDate = today;
    const newStreak = updates.currentStreak ?? data.currentStreak ?? 0;
    if (newStreak > (data.longestStreak || 0)) {
      updates.longestStreak = newStreak;
    }

    // Save completed task
    const taskText = (data.currentTask || '').trim();
    if (taskText) {
      const completedTasks = data.completedTasks || [];
      completedTasks.push({
        text: taskText,
        completedAt: new Date().toISOString(),
        duration: focusMins,
      });
      updates.completedTasks = completedTasks;
    }
    updates.currentTask = '';

    // Increment active task's completedPomos
    const activeId = data.activeTaskId;
    if (activeId) {
      const tasks = [...(data.tasks || [])];
      const idx = tasks.findIndex(t => t.id === activeId);
      if (idx !== -1) {
        tasks[idx] = { ...tasks[idx], completedPomos: (tasks[idx].completedPomos || 0) + 1 };
        updates.tasks = tasks;
      }
    }
  }

  // Determine next session type
  let nextType;
  if (wasFocus) {
    nextType = cyclePos === 0 ? 'longBreak' : 'shortBreak';
  } else {
    nextType = 'focus';
  }

  // Play chime via storage (content scripts watch for this)
  updates.lastChimeTime = Date.now();
  updates.lastChimeType = wasFocus ? 'focus-end' : (nextType === 'focus' ? 'break-end' : 'longbreak-end');

  // Transition to idle with next session type ready
  updates.timerState = 'idle';
  updates.sessionType = nextType;
  updates.endTime = null;
  updates.remainingSeconds = null;

  await set(updates);

  // Disable site blocking (break time or reset)
  await disableSiteBlocking();

  // Fire notification
  fireNotification(wasFocus, nextType);

  // Auto-start logic
  const autoStartBreaks = data.autoStartBreaks !== false;
  const autoStartFocus = !!data.autoStartFocus;

  if ((nextType !== 'focus' && autoStartBreaks) ||
      (nextType === 'focus' && autoStartFocus)) {
    // Small delay so the notification clears first. Chrome holds packed extensions to a
    // 30 s alarm minimum, so in the store build this fires after about 30 s; the handler
    // checks the timer is still idle on the same session type before starting.
    await set({ autoStartFor: nextType });
    await chrome.alarms.create('autoStart', { delayInMinutes: 1.5 / 60 });
  }

  await updateBadge();
}

// ── Notifications ───────────────────────────────────────────────────────────

function fireNotification(wasFocus, nextType) {
  const msgs = {
    focus: {
      title: 'Focus session complete! 🌸',
      message: nextType === 'longBreak'
        ? 'Time for a long break — you earned it! 💕'
        : 'Time for a 5-minute break! 💕',
    },
    shortBreak: {
      title: 'Break\'s over! 💪',
      message: 'Ready for another focus session? You got this! 🌸',
    },
    longBreak: {
      title: 'Long break complete! ✨',
      message: 'Feeling refreshed? Let\'s focus! 💕',
    },
  };

  const key = wasFocus ? 'focus' : (nextType === 'focus' ? 'shortBreak' : 'longBreak');
  const { title, message } = msgs[key];

  chrome.notifications.create({
    type: 'basic',
    iconUrl: 'icons/icon-128.png',
    title,
    message,
  });
}

// ── Site blocking (declarativeNetRequest dynamic rules) ─────────────────────

// A blocklist entry is used only if it is a plain host name (letters, digits, hyphens,
// dots; internationalised names are converted to their ASCII form). One bad entry must
// not make Chrome reject the whole rule batch, and it must never become a rule that
// matches every page.
function cleanDomain(raw) {
  if (typeof raw !== 'string') return null;
  let d = raw.trim().toLowerCase().replace(/^[a-z]+:\/\//, '').split(/[/?#]/)[0].replace(/^www\./, '');
  try { d = new URL('http://' + d).hostname; } catch { return null; }
  if (!/^(?=.{1,253}$)([a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z0-9-]{2,63}$/.test(d)) return null;
  return d;
}

async function enableSiteBlocking(blockedSites, siteBlockingEnabled) {
  const domains = [...new Set((siteBlockingEnabled && Array.isArray(blockedSites) ? blockedSites : [])
    .map(cleanDomain).filter(Boolean))];

  // Switched off or emptied (also mid-session): lift any rules that are still there.
  if (domains.length === 0) {
    await disableSiteBlocking();
    return;
  }

  // requestDomains matches the host and its subdomains exactly: blocking x.com also
  // blocks m.x.com, but no longer x.comcast.net (urlFilter '||x.com' had no end anchor).
  const rules = domains.map((domain, index) => ({
    id: index + 1,
    priority: 1,
    action: {
      type: 'redirect',
      redirect: { extensionPath: '/blocked.html' },
    },
    condition: {
      requestDomains: [domain],
      resourceTypes: ['main_frame'],
    },
  }));

  // Remove existing rules first, then add new ones
  const existing = await chrome.declarativeNetRequest.getDynamicRules();
  await chrome.declarativeNetRequest.updateDynamicRules({
    removeRuleIds: existing.map(r => r.id),
    addRules: rules,
  });
  await redirectOpenTabs(domains);
}

// The rule above acts on new page requests. A blocked site that is already open in a tab
// when the session starts makes none, so it stayed usable until a reload (found
// 2026-12-05). The open tabs are looked at once, here, when blocking comes on; host
// access (<all_urls>) lets the worker read their addresses, and nothing is stored.
async function redirectOpenTabs(domains) {
  try {
    for (const tab of await chrome.tabs.query({})) {
      let host;
      try {
        const u = new URL(tab.pendingUrl || tab.url || '');
        if (u.protocol !== 'http:' && u.protocol !== 'https:') continue;
        host = u.hostname;
      } catch (_) {
        continue;
      }
      // Same matching as requestDomains: the host itself and its subdomains.
      if (domains.some(d => host === d || host.endsWith('.' + d))) {
        await chrome.tabs.update(tab.id, { url: chrome.runtime.getURL('blocked.html') }).catch(() => {});
      }
    }
  } catch (e) {
    console.warn('[LoveSpark Focus] could not redirect open tabs:', e);
  }
}

async function disableSiteBlocking() {
  const existing = await chrome.declarativeNetRequest.getDynamicRules();
  if (existing.length === 0) return;
  await chrome.declarativeNetRequest.updateDynamicRules({
    removeRuleIds: existing.map(r => r.id),
    addRules: [],
  });
}

// ── Duration helpers ────────────────────────────────────────────────────────

function getDurationSeconds(sessionType, data) {
  const mins = {
    focus: data.focusDuration || 25,
    shortBreak: data.shortBreakDuration || 5,
    longBreak: data.longBreakDuration || 15,
  }[sessionType] || 25;
  return mins * 60;
}

// ── Alarm handler ───────────────────────────────────────────────────────────

chrome.alarms.onAlarm.addListener(async (alarm) => {
  if (alarm.name === 'sessionEnd') {
    await completeSessionOnce();
  } else if (alarm.name === 'badgeTick') {
    await updateBadge();
  } else if (alarm.name === 'autoStart') {
    // Only if nothing happened meanwhile: still idle, and still the session type the
    // completed session queued (a Reset, a manual start or a type switch cancels it).
    const data = await get('timerState', 'sessionType', 'autoStartFor');
    await set({ autoStartFor: null });
    if (data.timerState === 'idle' && data.autoStartFor && data.autoStartFor === data.sessionType) {
      await startTimer();
    }
  } else if (alarm.name === 'dailyReset') {
    const today = todayStr();
    const data = await get('lastResetDate');
    if (data.lastResetDate !== today) {
      await set({ sessionsCompletedToday: 0, focusMinutesToday: 0, lastResetDate: today });
    }
  }
});

// ── Message handler ─────────────────────────────────────────────────────────

chrome.runtime.onMessage.addListener((message, sender, sendResponse) => {
  (async () => {
    try {
    switch (message.action) {

      case 'START': {
        const data = await get('timerState');
        if (data.timerState === 'paused') {
          await resumeTimer();
        } else {
          // If idle or running, start fresh for current session type.
          // If running, reset to start of current session
          if (data.timerState === 'running') await chrome.alarms.clear('sessionEnd');
          await startTimer();
        }
        sendResponse({ ok: true });
        break;
      }

      case 'PAUSE': {
        await pauseTimer();
        sendResponse({ ok: true });
        break;
      }

      case 'RESET': {
        await resetTimer();
        sendResponse({ ok: true });
        break;
      }

      case 'SET_SESSION_TYPE': {
        // Allow switching session type while idle
        const data = await get('timerState');
        if (data.timerState === 'idle') {
          await set({ sessionType: message.sessionType, autoStartFor: null });
          await chrome.alarms.clear('autoStart');
        }
        sendResponse({ ok: true });
        break;
      }

      case 'GET_STATE': {
        const state = await getAll();
        sendResponse(state);
        break;
      }

      case 'UPDATE_SETTINGS': {
        const { settings } = message;
        await set(settings);

        // If site blocking settings changed, re-apply
        if ('blockedSites' in settings || 'siteBlockingEnabled' in settings) {
          const data = await get('timerState', 'sessionType', 'blockedSites', 'siteBlockingEnabled');
          if (data.timerState !== 'idle' && data.sessionType === 'focus') {
            await enableSiteBlocking(
              settings.blockedSites || data.blockedSites,
              settings.siteBlockingEnabled ?? data.siteBlockingEnabled
            );
          }
        }

        sendResponse({ ok: true });
        break;
      }

      case 'RESET_STATS': {
        const today = todayStr();
        await set({
          sessionsCompletedToday: 0,
          totalSessionsCompleted: 0,
          focusMinutesToday: 0,
          focusMinutesTotal: 0,
          currentStreak: 0,
          longestStreak: 0,
          lastSessionDate: null,
          lastResetDate: today,
        });
        sendResponse({ ok: true });
        break;
      }

      case 'TEST_CHIME': {
        // Trigger chime in content scripts for settings "test sound" button
        await set({ lastChimeTime: Date.now() });
        sendResponse({ ok: true });
        break;
      }

      case 'ADD_TASK': {
        const tasks = [...((await get('tasks')).tasks || [])];
        const id = Date.now().toString(36) + Math.random().toString(36).slice(2, 6);
        tasks.push({
          id,
          text: (message.text || '').slice(0, 200),
          estimatedPomos: message.estimatedPomos || 1,
          completedPomos: 0,
          completed: false,
          createdAt: new Date().toISOString(),
          completedAt: null,
        });
        await set({ tasks });
        sendResponse({ ok: true, id });
        break;
      }

      case 'UPDATE_TASK': {
        const tasks = [...((await get('tasks')).tasks || [])];
        const idx = tasks.findIndex(t => t.id === message.taskId);
        if (idx !== -1) {
          tasks[idx] = { ...tasks[idx], ...message.patch };
          await set({ tasks });
          // Sync currentTask if editing active task text
          const data = await get('activeTaskId');
          if (data.activeTaskId === message.taskId && message.patch.text != null) {
            await set({ currentTask: message.patch.text });
          }
        }
        sendResponse({ ok: true });
        break;
      }

      case 'DELETE_TASK': {
        const data = await get('tasks', 'activeTaskId');
        const tasks = (data.tasks || []).filter(t => t.id !== message.taskId);
        const updates = { tasks };
        if (data.activeTaskId === message.taskId) {
          updates.activeTaskId = null;
          updates.currentTask = '';
        }
        await set(updates);
        sendResponse({ ok: true });
        break;
      }

      case 'COMPLETE_TASK': {
        const data = await get('tasks', 'activeTaskId');
        const tasks = [...(data.tasks || [])];
        const idx = tasks.findIndex(t => t.id === message.taskId);
        if (idx !== -1) {
          const wasCompleted = tasks[idx].completed;
          tasks[idx] = {
            ...tasks[idx],
            completed: !wasCompleted,
            completedAt: wasCompleted ? null : new Date().toISOString(),
          };
          const updates = { tasks };
          if (!wasCompleted && data.activeTaskId === message.taskId) {
            updates.activeTaskId = null;
            updates.currentTask = '';
          }
          await set(updates);
        }
        sendResponse({ ok: true });
        break;
      }

      case 'SET_ACTIVE_TASK': {
        const data = await get('tasks');
        const tasks = data.tasks || [];
        const task = tasks.find(t => t.id === message.taskId);
        const updates = { activeTaskId: message.taskId };
        if (task) updates.currentTask = task.text;
        await set(updates);
        sendResponse({ ok: true });
        break;
      }

      case 'REORDER_TASKS': {
        const data = await get('tasks');
        const tasks = [...(data.tasks || [])];
        const { fromIndex, toIndex } = message;
        if (fromIndex >= 0 && fromIndex < tasks.length && toIndex >= 0 && toIndex < tasks.length) {
          const [moved] = tasks.splice(fromIndex, 1);
          tasks.splice(toIndex, 0, moved);
          await set({ tasks });
        }
        sendResponse({ ok: true });
        break;
      }

      case 'CLEAR_COMPLETED_TASKS': {
        const data = await get('tasks');
        const tasks = (data.tasks || []).filter(t => !t.completed);
        await set({ tasks });
        sendResponse({ ok: true });
        break;
      }

      case 'CLEAR_ALL_TASKS': {
        await set({ tasks: [], activeTaskId: null, currentTask: '' });
        sendResponse({ ok: true });
        break;
      }

      default:
        sendResponse({ ok: false, error: 'Unknown action' });
    }
    } catch (err) {
      // Always answer, so the page never waits on a closed channel.
      console.error('LoveSpark Focus:', message && message.action, err);
      sendResponse({ ok: false, error: String(err && err.message || err) });
    }
  })();
  return true;
});

// ── Cross-extension messaging (for LoveSpark Planner) ────────────────────────

chrome.runtime.onMessageExternal.addListener((msg, sender, sendResponse) => {
  if (msg.action === 'EXPORT_STATE') {
    (async () => {
      // Secure-by-default: external apps can only read data when the user has
      // explicitly enabled it in Settings. Without this gate any installed
      // extension could read the user's tasks + focus stats (CSO F1).
      const { externalSyncEnabled } = await get('externalSyncEnabled');
      if (!externalSyncEnabled) {
        sendResponse({ error: 'External sync is disabled. Enable it in LoveSpark Focus settings.' });
        return;
      }
      const data = await getAll();
      sendResponse({
        tasks: data.tasks || [],
        completedTasks: data.completedTasks || [],
        stats: {
          sessionsCompletedToday: data.sessionsCompletedToday || 0,
          focusMinutesToday: data.focusMinutesToday || 0,
          totalSessionsCompleted: data.totalSessionsCompleted || 0,
          currentStreak: data.currentStreak || 0,
          lastSessionDate: data.lastSessionDate,
        },
      });
    })();
    return true;
  }
});

// ── Startup ─────────────────────────────────────────────────────────────────

chrome.runtime.onInstalled.addListener(initStorage);
chrome.runtime.onStartup.addListener(async () => {
  await initStorage();
  // Schedule daily reset alarm
  chrome.alarms.create('dailyReset', { periodInMinutes: 60 });
});

// initStorage() is called via onInstalled and onStartup listeners above.
// Removed bare top-level call to prevent triple concurrent execution.
