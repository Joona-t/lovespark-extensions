// LoveSpark Ad Blocker — Background Service Worker
// Uses declarativeNetRequest for blocking + stats tracking

'use strict';

importScripts('ruleset-planner.js');

const DEFAULTS = {
  adsBlockedToday: 0,
  adsBlockedTotal: 0,
  lastResetDate: todayStr(),
  whitelistedDomains: [],
  isEnabled: true,
  filterIntensity: 'medium',
};

const CORE_RULESET_TIERS = {
  ads: ['ruleset_ads', 'ruleset_easylist', 'ruleset_youtube'],
  tracking: ['ruleset_tracking', 'ruleset_easyprivacy'],
  annoyances: ['ruleset_annoyances', 'ruleset_fanboy_annoyances'],
};

const RULESET_RESOURCES = chrome.runtime.getManifest().declarative_net_request.rule_resources;
const ALL_RULESET_IDS = RULESET_RESOURCES.map(({ id }) => id);
let rulesetIndexPromise;

function loadRulesetIndex() {
  if (!rulesetIndexPromise) {
    rulesetIndexPromise = fetch(chrome.runtime.getURL('ruleset-index.json')).then((response) => {
      if (!response.ok) throw new Error(`ruleset index unavailable: ${response.status}`);
      return response.json();
    });
  }
  return rulesetIndexPromise;
}

async function planRulesets(intensity) {
  const index = await loadRulesetIndex();
  const current = await chrome.declarativeNetRequest.getEnabledRulesets();
  let capacity = 30000;
  if (typeof chrome.declarativeNetRequest.getAvailableStaticRuleCount === 'function') {
    const additional = await chrome.declarativeNetRequest.getAvailableStaticRuleCount();
    capacity = additional + current.reduce((sum, id) => sum + (index[id]?.count || 0), 0);
  }
  const maxEnabled = chrome.declarativeNetRequest.MAX_NUMBER_OF_ENABLED_STATIC_RULESETS || 10;
  return {
    current,
    index,
    plan: globalThis.LoveSparkRulesetPlanner.select(index, RULESET_RESOURCES, intensity, capacity, maxEnabled),
  };
}

function todayStr() {
  // Local calendar date (YYYY-MM-DD) so "today" rolls over at the user's midnight, not UTC.
  const d = new Date();
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;
}

// Chrome auto-displays the per-tab block count in the toolbar badge via
// declarativeNetRequest.setExtensionActionOptions. Firefox doesn't implement it and throws
// synchronously — isolate + feature-detect so an unsupported API can NEVER abort the rest of
// blocking/whitelist initialization (regression class: Firefox init abort).
function enableBadgeCount() {
  try {
    if (typeof chrome.declarativeNetRequest.setExtensionActionOptions === 'function') {
      chrome.declarativeNetRequest.setExtensionActionOptions({ displayActionCountAsBadgeText: true });
    }
    chrome.action.setBadgeBackgroundColor({ color: '#FF69B4' });
  } catch (err) {
    console.warn('[LoveSpark Ad Blocker] badge count unavailable (Firefox):', err);
  }
}

// ── Init ──────────────────────────────────────────────────────────────────────

chrome.runtime.onInstalled.addListener(async ({ reason }) => {
  if (reason === 'install') {
    await chrome.storage.local.set(DEFAULTS);
  } else if (reason === 'update') {
    // Fill in any missing keys without overwriting existing data
    const existing = await chrome.storage.local.get(null);
    const toSet = {};
    for (const [k, v] of Object.entries(DEFAULTS)) {
      if (!(k in existing)) toSet[k] = v;
    }
    if (Object.keys(toSet).length) await chrome.storage.local.set(toSet);
  }

  // Show block count in badge automatically (Chromium-only; guarded so Firefox install can't abort).
  enableBadgeCount();

  // Apply saved state
  const data = await chrome.storage.local.get(['isEnabled', 'filterIntensity', 'whitelistedDomains']);
  await applyIntensity(data.filterIntensity || 'medium', data.isEnabled !== false);
  await syncWhitelist(data.whitelistedDomains || []);

  // Schedule daily reset alarm
  scheduleResetAlarm();

  // Reconcile the day boundary before the first poll so "today" never reflects a stale day.
  await checkDailyReset();

  // Immediate poll so stats appear without waiting for the 1-minute alarm
  pollMatchedRules();
});

// ── Alarms ────────────────────────────────────────────────────────────────────

function scheduleResetAlarm() {
  chrome.alarms.create('dailyReset', { periodInMinutes: 60 });
  chrome.alarms.create('pollStats', { periodInMinutes: 1 });
}

chrome.alarms.onAlarm.addListener(async (alarm) => {
  if (alarm.name === 'dailyReset') {
    await checkDailyReset();
  }
  if (alarm.name === 'pollStats') {
    await pollMatchedRules();
  }
});

// Re-register alarms when service worker wakes up
chrome.runtime.onStartup.addListener(async () => {
  scheduleResetAlarm();
  enableBadgeCount();
  const { isEnabled, filterIntensity } = await chrome.storage.local.get(['isEnabled', 'filterIntensity']);
  await applyIntensity(filterIntensity || 'medium', isEnabled !== false);
  // Reconcile the day boundary on cold start before polling.
  await checkDailyReset();
  pollMatchedRules();
});

// ── Stats tracking ────────────────────────────────────────────────────────────

// onRuleMatchedDebug fires in developer/unpacked mode (best accuracy).
// The API object exists even in packed extensions but never fires — so we
// track whether it has actually fired to decide which stats path to use.
let _debugListenerFired = false;

// Matched-rule records include allow matches as well as blocks (the bundled static rulesets
// carry 1,919 allow rules, and the whitelist adds allowAllRequests rules). Only a match of a
// bundled `block` rule is a blocked request, so both stats paths ask this before counting.
// Block ids are read once per ruleset from the packaged JSON and cached for the worker's life.
const blockIdsByRuleset = new Map();
async function isBlockingMatch(rule) {
  const resource = RULESET_RESOURCES.find(({ id }) => id === rule?.rulesetId);
  if (!resource) return false; // Dynamic whitelist rules and unknown rulesets are never blocks.
  if (!blockIdsByRuleset.has(resource.id)) {
    const pending = fetch(chrome.runtime.getURL(resource.path)).then(async (response) => {
      if (!response.ok) throw new Error(`bundled rule data unavailable: ${resource.path}`);
      const rules = await response.json();
      return new Set(rules.filter((r) => r.action.type === 'block').map((r) => r.id));
    }).catch((error) => {
      blockIdsByRuleset.delete(resource.id); // retry on the next match instead of caching a failure
      throw error;
    });
    blockIdsByRuleset.set(resource.id, pending);
  }
  return (await blockIdsByRuleset.get(resource.id)).has(rule.ruleId);
}

// onRuleMatchedDebug only fires in unpacked/dev mode. Register it inside try/catch
// rather than a conditional guard (see ls-check MV3-DEBUG-GUARD): the event object can be
// absent in packed/older contexts, and accessing addListener there would throw.
try {
  chrome.declarativeNetRequest.onRuleMatchedDebug.addListener(async (info) => {
    if (!await isBlockingMatch(info.rule)) return;
    if (!_debugListenerFired) {
      _debugListenerFired = true;
      // Persist the chosen stats mode so a service-worker restart can't reopen a
      // poll-vs-debug double-count window (dev/unpacked only).
      await chrome.storage.local.set({ _statsMode: 'debug' });
    }
    await writeStats(1);
  });
} catch (_) {
  // Packed extension: no debug events — the getMatchedRules poll is the stats source.
}

// Fallback: poll getMatchedRules (works in packed extensions with declarativeNetRequestFeedback).
// NOTE: this counter is a best-effort LOWER BOUND — Chrome only retains matched-rule records for
// a short rolling window, so blocks that occur while the service worker is asleep past that window
// are lost. The badge (Chrome's own displayActionCountAsBadgeText) is the authoritative per-tab count.
let _pollInFlight = null;

async function pollMatchedRules() {
  if (_debugListenerFired) return;
  // If a debug event ever fired (even in a prior SW lifetime), that's the stats source — never poll.
  const { _statsMode } = await chrome.storage.local.get('_statsMode');
  if (_statsMode === 'debug') return;
  // Coalesce concurrent callers (the 1-min alarm + GET_STATS) so the same window isn't processed twice.
  if (_pollInFlight) return _pollInFlight;

  _pollInFlight = (async () => {
    try {
      const { _lastPollTs: stored } = await chrome.storage.local.get('_lastPollTs');
      const since = stored || 0;
      const result = await chrome.declarativeNetRequest.getMatchedRules({ minTimeStamp: since });
      const infos = result.rulesMatchedInfo || [];
      // Count only matches strictly newer than the cursor, and advance the cursor to the newest
      // timestamp seen. Re-polling an overlapping window is therefore idempotent — no double-count,
      // no read→write gap (the old code advanced to Date.now() AFTER the await, dropping matches).
      let maxTs = since;
      let count = 0;
      for (const info of infos) {
        if (info.timeStamp > since) {
          if (await isBlockingMatch(info.rule)) count++;
          if (info.timeStamp > maxTs) maxTs = info.timeStamp;
        }
      }
      if (count > 0) await writeStats(count);
      if (maxTs > since) await chrome.storage.local.set({ _lastPollTs: maxTs });
    } catch (err) {
      console.warn('[LoveSpark Ad Blocker] pollMatchedRules failed:', err);
    } finally {
      _pollInFlight = null;
    }
  })();
  return _pollInFlight;
}

// Write stats directly to storage. No debounce — service workers can die
// at any moment, so every write must be durable immediately.
// Each write is a read-modify-write, so two overlapping writes (several debug events at once,
// or a poll racing a debug event) would read the same old value and lose counts. The queue runs
// them one after another; each also applies the daily reset first, so a count that lands just
// after midnight goes to the new day instead of the old one.
let statsWriteQueue = Promise.resolve();
function writeStats(n) {
  const write = statsWriteQueue.then(async () => {
    await checkDailyReset();
    const data = await chrome.storage.local.get(['adsBlockedToday', 'adsBlockedTotal']);
    await chrome.storage.local.set({
      adsBlockedToday: (data.adsBlockedToday || 0) + n,
      adsBlockedTotal: (data.adsBlockedTotal || 0) + n,
    });
  });
  // A failed write must not stop later writes from running.
  statsWriteQueue = write.catch((err) => console.warn('[LoveSpark Ad Blocker] stats write failed:', err));
  return write;
}

async function checkDailyReset() {
  const data = await chrome.storage.local.get(['lastResetDate', 'adsBlockedToday']);
  const today = todayStr();
  if (data.lastResetDate !== today) {
    await chrome.storage.local.set({
      adsBlockedToday: 0,
      lastResetDate: today,
    });
  }
}

// ── Enable / Disable ──────────────────────────────────────────────────────────

async function setEnabled(enabled) {
  const data = await chrome.storage.local.get('filterIntensity');
  const intensity = data.filterIntensity || 'medium';

  if (enabled) {
    await applyIntensity(intensity, true);
  } else {
    // Disable all rulesets
    await chrome.declarativeNetRequest.updateEnabledRulesets({
      disableRulesetIds: ALL_RULESET_IDS,
    });
  }
  await chrome.storage.local.set({ isEnabled: enabled });
}

// ── Filter intensity ──────────────────────────────────────────────────────────

async function applyIntensity(intensity, enabled = true) {
  if (!enabled) {
    await chrome.declarativeNetRequest.updateEnabledRulesets({
      disableRulesetIds: ALL_RULESET_IDS,
    });
    return;
  }

  try {
    const { current, plan } = await planRulesets(intensity);
    const desired = new Set(plan.ids);
    await chrome.declarativeNetRequest.updateEnabledRulesets({
      enableRulesetIds: plan.ids.filter((id) => !current.includes(id)),
      disableRulesetIds: current.filter((id) => !desired.has(id)),
    });
  } catch (error) {
    // Capacity can change if another extension enables rules during the calculation.
    // Fall back to the guaranteed core instead of leaving the user's requested tier half-applied.
    console.warn('[LoveSpark Ad Blocker] supplemental rules unavailable; using guaranteed core:', error);
    const coreIds = intensity === 'light'
      ? CORE_RULESET_TIERS.ads
      : intensity === 'strong'
        ? [...CORE_RULESET_TIERS.ads, ...CORE_RULESET_TIERS.tracking, ...CORE_RULESET_TIERS.annoyances]
        : [...CORE_RULESET_TIERS.ads, ...CORE_RULESET_TIERS.tracking];
    await chrome.declarativeNetRequest.updateEnabledRulesets({
      enableRulesetIds: coreIds,
      disableRulesetIds: ALL_RULESET_IDS.filter((id) => !coreIds.includes(id)),
    });
  }
}

// ── Whitelist (dynamic allow rules) ──────────────────────────────────────────

// Dynamic rule IDs for whitelist: 50000–50999 (1000 max)
const WHITELIST_ID_BASE = 50000;

// Conservative hostname check — reject protocol/path/empty so a malformed entry can't
// reject the whole updateDynamicRules() batch.
const DOMAIN_RE = /^(?=.{1,253}$)([a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,}$/;

// Returns the validated/deduped domain list that was actually applied, so callers can
// keep storage in sync with the rules that exist.
async function syncWhitelist(domains) {
  const valid = [...new Set((domains || [])
    .map((d) => String(d).trim().toLowerCase())
    .filter((d) => DOMAIN_RE.test(d)))].slice(0, 1000);

  // Remove all existing whitelist rules
  const existing = await chrome.declarativeNetRequest.getDynamicRules();
  const oldIds = existing
    .filter((r) => r.id >= WHITELIST_ID_BASE && r.id < WHITELIST_ID_BASE + 1000)
    .map((r) => r.id);

  const newRules = valid.map((domain, i) => ({
    id: WHITELIST_ID_BASE + i,
    priority: 100, // Beats bundled blocks, including converted $important rules.
    // allowAllRequests exempts the ENTIRE page (including 3rd-party ad iframes whose
    // initiator is the iframe origin, not the page) when the top-level/sub-frame URL is on
    // a whitelisted domain — a true per-site allow, unlike an `allow` keyed on initiatorDomains.
    action: { type: 'allowAllRequests' },
    condition: { requestDomains: [domain], resourceTypes: ['main_frame', 'sub_frame'] },
  }));

  await chrome.declarativeNetRequest.updateDynamicRules({
    removeRuleIds: oldIds,
    addRules: newRules,
  });
  return valid;
}

// ── Message passing (from popup / settings) ───────────────────────────────────

chrome.runtime.onMessage.addListener((msg, _sender, sendResponse) => {
  handleMessage(msg).then(sendResponse).catch((err) => sendResponse({ error: err.message }));
  return true; // keep channel open for async response
});

async function handleMessage(msg) {
  switch (msg.type) {
    case 'GET_STATS': {
      // Reconcile the day boundary first so "today" reflects the current calendar day.
      await checkDailyReset();
      // Poll for latest matched rules so popup shows fresh data immediately
      await pollMatchedRules();
      const data = await chrome.storage.local.get([
        'adsBlockedToday',
        'adsBlockedTotal',
        'lastResetDate',
        'isEnabled',
        'filterIntensity',
        'whitelistedDomains',
      ]);
      // Chrome gates live block counts behind getMatchedRules (declarativeNetRequestFeedback);
      // Firefox has no such API, so signal the UI to show an honest placeholder, not a frozen 0.
      data.statsSupported = typeof chrome.declarativeNetRequest.getMatchedRules === 'function';
      return data;
    }

    case 'SET_ENABLED': {
      await setEnabled(msg.enabled);
      return { ok: true };
    }

    case 'SET_INTENSITY': {
      const { isEnabled } = await chrome.storage.local.get('isEnabled');
      await applyIntensity(msg.intensity, isEnabled !== false);
      await chrome.storage.local.set({ filterIntensity: msg.intensity });
      return { ok: true };
    }

    case 'ADD_WHITELIST': {
      const domain = String(msg.domain || '').trim().toLowerCase();
      if (!DOMAIN_RE.test(domain)) return { error: 'Invalid domain' };
      const { whitelistedDomains: list = [] } = await chrome.storage.local.get('whitelistedDomains');
      if (!list.includes(domain)) {
        // Sync first; if updateDynamicRules throws it propagates to onMessage's catch as {error},
        // and storage is only written once the rules actually applied.
        const valid = await syncWhitelist([...list, domain]);
        await chrome.storage.local.set({ whitelistedDomains: valid });
      }
      return { ok: true };
    }

    case 'REMOVE_WHITELIST': {
      const { whitelistedDomains: list = [] } = await chrome.storage.local.get('whitelistedDomains');
      const valid = await syncWhitelist(list.filter((d) => d !== msg.domain));
      await chrome.storage.local.set({ whitelistedDomains: valid });
      return { ok: true };
    }

    case 'SET_WHITELIST': {
      const valid = await syncWhitelist(msg.domains);
      await chrome.storage.local.set({ whitelistedDomains: valid });
      return { ok: true };
    }

    case 'RESET_STATS': {
      await chrome.storage.local.set({
        adsBlockedToday: 0,
        adsBlockedTotal: 0,
        lastResetDate: todayStr(),
        _lastPollTs: Date.now(), // don't re-count matches still in the retention window
      });
      return { ok: true };
    }

    default:
      return { error: 'Unknown message type' };
  }
}
