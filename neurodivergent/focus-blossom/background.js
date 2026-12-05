// Focus Blossom — Service Worker
// Authority on blocking, growth tracking, and streak management

const GROWTH_STAGES = [
  { stage: 0, name: "seed",   minMs: 0 },
  { stage: 1, name: "sprout", minMs: 1 * 60 * 60 * 1000 },
  { stage: 2, name: "bud",    minMs: 6 * 60 * 60 * 1000 },
  { stage: 3, name: "bloom",  minMs: 24 * 60 * 60 * 1000 },
  { stage: 4, name: "garden", minMs: 7 * 24 * 60 * 60 * 1000 }
];

const FLOWER_TYPE_COUNT = 5;

// Growth speed multiplier: more blocked sites = faster growth for all gardens
// 1 site = 1.0x, 2 = 1.1x, 5 = 1.4x, 10 = 1.9x, 16+ capped at 2.5x
const MULTIPLIER_PER_EXTRA_SITE = 0.10;
const MULTIPLIER_CAP = 2.5;

function calcMultiplier(gardens) {
  const blockedCount = Object.values(gardens).filter(g => g.isBlocked).length;
  if (blockedCount <= 0) return 1;
  return Math.min(MULTIPLIER_CAP, 1 + (blockedCount - 1) * MULTIPLIER_PER_EXTRA_SITE);
}

// --- Helpers ---

function today() {
  // Local date in YYYY-MM-DD (en-CA always outputs ISO format in local time)
  return new Date().toLocaleDateString("en-CA");
}

// Every change to stored gardens/stats/settings runs through this queue, one at a time,
// so a popup click landing during an alarm's read-modify-write cannot lose an update.
let _queue = Promise.resolve();
function serial(fn) {
  const run = _queue.then(fn, fn);
  _queue = run.catch(() => {});
  return run;
}

// A garden key is used for a blocking rule only if it is a plain host name. An empty or
// odd key ("", "*", "a") must never become a rule, because '||' + "" matches every page.
const DOMAIN_RE = /^(?=.{1,253}$)([a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z0-9-]{2,63}$/;
function cleanDomain(raw) {
  if (typeof raw !== "string") return null;
  let d = raw.trim().toLowerCase().replace(/^[a-z]+:\/\//, "").split(/[/?#]/)[0].replace(/^www\./, "");
  try { d = new URL("http://" + d).hostname; } catch { return null; }
  return DOMAIN_RE.test(d) ? d : null;
}

// requestDomains matches the host and its subdomains exactly: x.com and m.x.com, but not
// x.comcast.net (the old urlFilter '||x.com' had no end anchor and matched it).
function blockRule(ruleId, domain) {
  return {
    id: ruleId,
    priority: 1,
    action: {
      type: "redirect",
      redirect: { extensionPath: `/blocked.html?domain=${encodeURIComponent(domain)}` }
    },
    condition: {
      requestDomains: [domain],
      resourceTypes: ["main_frame"]
    }
  };
}

// --- Unblock friction, enforced here (not in the pages) ---
// The pages show the wait and the typing box; this worker decides. An unblock is accepted
// only after the blocked page has asked for it (beginUnblock) and the level's wait has
// passed, with the domain typed on "high". Lowering the level waits a cooling-off period.
const FRICTION_RANK = { low: 0, medium: 1, high: 2 };
const FRICTION_WAIT_MS = { low: 0, medium: 10 * 1000, high: 30 * 1000 };
const FRICTION_COOLDOWN_MS = 10 * 60 * 1000; // a lower level takes effect after 10 minutes
const TICKET_MAX_AGE_MS = 15 * 60 * 1000;    // an opened unblock dialog expires
const TIMER_SLACK_MS = 500;                   // page timer rounding

function frictionLevel(v) {
  return Object.prototype.hasOwnProperty.call(FRICTION_RANK, v) ? v : "high";
}

function ticketKey(domain) {
  return `unblockTicket:${domain}`;
}

// Tickets live in storage.session: they survive the worker sleeping, not a browser restart.
async function beginUnblock(domain) {
  const settings = await getSettings();
  const level = frictionLevel(settings.unblockFriction);
  const ticket = { startedAt: Date.now(), level };
  await chrome.storage.session.set({ [ticketKey(domain)]: ticket });
  return { ok: true, level, waitMs: FRICTION_WAIT_MS[level] };
}

async function cancelUnblock(domain) {
  await chrome.storage.session.remove(ticketKey(domain));
  return { ok: true };
}

async function checkFriction(domain, typed) {
  const settings = await getSettings();
  const level = frictionLevel(settings.unblockFriction);
  if (level === "low") return { ok: true };
  const key = ticketKey(domain);
  const ticket = (await chrome.storage.session.get(key))[key];
  const age = ticket ? Date.now() - ticket.startedAt : -1;
  if (!ticket || age < 0 || age > TICKET_MAX_AGE_MS) {
    return { ok: false, error: "friction", reason: "not-started", level };
  }
  // A level raised while the dialog was open counts from the higher level.
  const wait = FRICTION_WAIT_MS[level];
  if (age + TIMER_SLACK_MS < wait) {
    return { ok: false, error: "friction", reason: "wait", level, remainingMs: wait - age };
  }
  if (level === "high" && (typeof typed !== "string" || typed.trim().toLowerCase() !== domain)) {
    return { ok: false, error: "friction", reason: "typed", level };
  }
  return { ok: true };
}

// Collision-free rule ID allocator: sequential IDs persisted per-domain in storage.
// Legacy gardens (pre-1.0.34) relied on a hash → collision-prone; a migration step in
// syncBlockingRules() rewrites their rules to allocated IDs on first startup.
async function getRuleIdMap() {
  const { ruleIds } = await chrome.storage.local.get("ruleIds");
  return ruleIds || {};
}

async function assignRuleId(domain) {
  const data = await chrome.storage.local.get(["ruleIds", "nextRuleId"]);
  const ruleIds = data.ruleIds || {};
  if (ruleIds[domain]) return ruleIds[domain];
  const nextRuleId = data.nextRuleId || 1;
  ruleIds[domain] = nextRuleId;
  await chrome.storage.local.set({ ruleIds, nextRuleId: nextRuleId + 1 });
  return nextRuleId;
}

async function releaseRuleId(domain) {
  const { ruleIds } = await chrome.storage.local.get("ruleIds");
  if (!ruleIds || !ruleIds[domain]) return;
  delete ruleIds[domain];
  await chrome.storage.local.set({ ruleIds });
}

// Legacy hash (kept only so we can find and remove old-style rules during migration)
function legacyHashRuleId(domain) {
  let hash = 0;
  for (let i = 0; i < domain.length; i++) {
    hash = ((hash << 5) - hash + domain.charCodeAt(i)) | 0;
  }
  return (Math.abs(hash) % 2000000) + 1;
}

function calcStage(totalBlockedMs) {
  for (let i = GROWTH_STAGES.length - 1; i >= 0; i--) {
    if (totalBlockedMs >= GROWTH_STAGES[i].minMs) return i;
  }
  return 0;
}

async function getGardens() {
  const data = await chrome.storage.local.get(["gardens"]);
  return data.gardens || {};
}

async function getStats() {
  const data = await chrome.storage.local.get(["stats"]);
  return data.stats || { totalGardensGrown: 0, totalGardensDestroyed: 0, longestStreak: 0, totalBlockedTimeMs: 0 };
}

const DEFAULT_SETTINGS = { showAffirmations: true, showNotifications: true, unblockFriction: "high" };

// The settings in force. A lower friction level chosen earlier becomes the level here once
// its cooling-off time has passed.
async function getSettings() {
  const data = await chrome.storage.local.get(["settings"]);
  const settings = { ...DEFAULT_SETTINGS, ...(data.settings || {}) };
  settings.unblockFriction = frictionLevel(settings.unblockFriction);
  const pending = settings.pendingFriction;
  if (pending && Date.now() >= pending.effectiveAt) {
    settings.unblockFriction = frictionLevel(pending.level);
    delete settings.pendingFriction;
    await chrome.storage.local.set({ settings });
  }
  return settings;
}

// Accepts only the known settings. Raising friction applies at once; lowering it is held
// for FRICTION_COOLDOWN_MS, so the level cannot be dropped in the moment of an urge.
async function updateSettings(incoming) {
  const settings = await getSettings();
  if (typeof incoming.showAffirmations === "boolean") settings.showAffirmations = incoming.showAffirmations;
  if (typeof incoming.showNotifications === "boolean") settings.showNotifications = incoming.showNotifications;
  if (incoming.unblockFriction !== undefined) {
    const wanted = frictionLevel(incoming.unblockFriction);
    if (FRICTION_RANK[wanted] >= FRICTION_RANK[settings.unblockFriction]) {
      settings.unblockFriction = wanted;
      delete settings.pendingFriction;
    } else if (!settings.pendingFriction || settings.pendingFriction.level !== wanted) {
      settings.pendingFriction = { level: wanted, effectiveAt: Date.now() + FRICTION_COOLDOWN_MS };
    }
  }
  delete settings.isEnabled; // was written, never read
  await chrome.storage.local.set({ settings });
  return settings;
}

// --- Notifications ---

const STAGE_EMOJIS = ["\ud83c\udf31", "\ud83c\udf3f", "\ud83c\udf37", "\ud83c\udf38", "\ud83c\udf3a"];

function stageMessage(stage) {
  // Maps growth stage → localized notification body via _locales messages.json
  const key = `notifyStage${stage}`;
  const msg = chrome.i18n.getMessage(key);
  return msg && msg.length ? msg : chrome.i18n.getMessage("notifyFallback");
}

async function notifyStageUp(domain, stage) {
  const settings = await getSettings();
  if (settings.showNotifications === false) return;

  chrome.notifications.create(`stage-${domain}-${stage}`, {
    type: "basic",
    iconUrl: "icons/icon-128.png",
    title: `${STAGE_EMOJIS[stage]} ${domain}`,
    message: stageMessage(stage)
  });
}

// Clicking a stage-up notification opens the garden for that domain
chrome.notifications.onClicked.addListener((notificationId) => {
  const match = notificationId.match(/^stage-(.+)-(\d+)$/);
  if (match) {
    const domain = match[1];
    chrome.tabs.create({
      url: chrome.runtime.getURL(`blocked.html?domain=${encodeURIComponent(domain)}`)
    });
  }
  chrome.notifications.clear(notificationId);
});

// --- Badge ---

async function updateBadge() {
  const gardens = await getGardens();
  const count = Object.values(gardens).filter(g => g.isBlocked).length;
  chrome.action.setBadgeText({ text: count > 0 ? String(count) : "" });
  chrome.action.setBadgeBackgroundColor({ color: "#E8457C" });
}

// --- Blocking ---

async function blockSite(rawDomain) {
  const domain = cleanDomain(rawDomain);
  if (!domain) return null;
  const gardens = await getGardens();
  const ruleId = await assignRuleId(domain);

  await chrome.declarativeNetRequest.updateDynamicRules({
    removeRuleIds: [ruleId],
    addRules: [blockRule(ruleId, domain)]
  });

  const now = new Date().toISOString();
  if (!gardens[domain]) {
    gardens[domain] = {
      domain,
      blockedSince: now,
      totalBlockedMs: 0,
      lastGrowthTick: now,
      growthStage: 0,
      flowerType: Math.floor(Math.random() * FLOWER_TYPE_COUNT),
      isBlocked: true,
      streak: { currentDays: 0, longestDays: 0, lastCheckedDate: today() }
    };
  } else {
    gardens[domain].isBlocked = true;
    gardens[domain].lastGrowthTick = now;
  }

  await chrome.storage.local.set({ gardens });
  updateBadge();
  await redirectOpenTabs({ [domain]: { isBlocked: true } });
  return gardens[domain];
}

// --- Tabs that are already open ---
// The network rule acts on new page requests. A tab that was already showing the site
// when its block came on makes none, so it stayed usable until a reload. Every path that
// turns a block on (blockSite, and syncBlockingRules for startup and backup import)
// therefore looks at the open tabs once and sends matching ones to the block page.
// Host access (<all_urls>) is what lets the worker read a tab's address; nothing is
// stored. (The fix is from pull request 13 of 2026-11-03, which was never merged. Its
// second part, a tabs.onUpdated listener, is not taken: it woke the worker on every
// address change in every tab, and no case was found that the check below misses. Back
// to a cached page of a site blocked meanwhile already lands on the block page.)
function blockedDomainFor(url, gardens) {
  let host;
  try {
    const u = new URL(url);
    if (u.protocol !== "http:" && u.protocol !== "https:") return null;
    host = u.hostname.replace(/^www\./, "");
  } catch {
    return null;
  }
  // Same matching as the rule's requestDomains: the host itself and its subdomains.
  for (const [domain, garden] of Object.entries(gardens)) {
    if (garden && garden.isBlocked && (host === domain || host.endsWith("." + domain))) return domain;
  }
  return null;
}

function blockedPageUrl(domain) {
  return chrome.runtime.getURL(`blocked.html?domain=${encodeURIComponent(domain)}`);
}

async function redirectOpenTabs(gardens) {
  try {
    for (const tab of await chrome.tabs.query({})) {
      // pendingUrl: a tab that is on its way to the site while the block comes on.
      const domain = blockedDomainFor(tab.pendingUrl || tab.url || "", gardens);
      if (domain) await chrome.tabs.update(tab.id, { url: blockedPageUrl(domain) }).catch(() => {});
    }
  } catch (e) {
    console.warn("[Focus Blossom] could not redirect open tabs:", e);
  }
}

async function unblockSite(domain, typed) {
  const gardens = await getGardens();
  const stats = await getStats();
  const garden = gardens[domain];
  if (!garden) return { ok: false, error: "unknown site" };
  if (!garden.isBlocked) return { ok: true, garden };

  const verdict = await checkFriction(domain, typed);
  if (!verdict.ok) return verdict;
  await chrome.storage.session.remove(ticketKey(domain));

  const ruleIdMap = await getRuleIdMap();
  const ruleId = ruleIdMap[domain] || legacyHashRuleId(domain);
  await chrome.declarativeNetRequest.updateDynamicRules({
    removeRuleIds: [ruleId],
    addRules: []
  });

  stats.totalGardensDestroyed += 1;
  garden.isBlocked = false;
  // Lazy-init streak for gardens created before the streak feature existed
  garden.streak ??= { currentDays: 0, longestDays: 0, lastCheckedDate: today() };
  garden.streak.currentDays = 0;

  // 50% decay — not full reset, not free pass
  garden.totalBlockedMs = Math.floor(garden.totalBlockedMs * 0.5);
  garden.growthStage = calcStage(garden.totalBlockedMs);

  await chrome.storage.local.set({ gardens: gardens, stats: stats });
  updateBadge();
  return { ok: true, garden };
}

// Removing a garden that is still blocked would lift the block with no friction, so a
// blocked garden must be unblocked (through the friction) before it can be removed.
async function removeSite(domain) {
  const gardens = await getGardens();
  if (!gardens[domain]) return { ok: true };
  if (gardens[domain].isBlocked) return { ok: false, error: "blocked" };

  delete gardens[domain];
  await releaseRuleId(domain);
  await chrome.storage.local.set({ gardens });
  updateBadge();
  return { ok: true };
}

// --- Growth ---

// Cap credit per tick at ~25h so forward clock skew, VM snapshot restores, or multi-day
// browser closures can't instantly vault a garden through every stage. Normal overnight
// closes (<25h) still credit in full; longer gaps cap at this value.
const MAX_TICK_CREDIT_MS = 25 * 60 * 60 * 1000;

async function creditGrowth() {
  const gardens = await getGardens();
  const stats = await getStats();
  const now = Date.now();
  const multiplier = calcMultiplier(gardens);
  let changed = false;

  for (const domain of Object.keys(gardens)) {
    const garden = gardens[domain];
    if (!garden.isBlocked) continue;

    const rawElapsed = now - new Date(garden.lastGrowthTick).getTime();
    if (!(rawElapsed >= 0)) continue; // clock skew backwards (or a missing tick) → skip
    const elapsed = Math.min(rawElapsed, MAX_TICK_CREDIT_MS); // forward-skew / long-close cap

    const boosted = Math.floor(elapsed * multiplier);
    garden.totalBlockedMs += boosted;
    garden.lastGrowthTick = new Date(now).toISOString();

    const newStage = calcStage(garden.totalBlockedMs);
    if (newStage > garden.growthStage) {
      garden.growthStage = newStage;
      if (newStage === 4) stats.totalGardensGrown += 1;
      notifyStageUp(domain, newStage);
    }

    stats.totalBlockedTimeMs += boosted;
    changed = true;
  }

  if (changed) {
    await chrome.storage.local.set({ gardens: gardens, stats: stats });
  }
}

async function updateStreaks() {
  const gardens = await getGardens();
  const stats = await getStats();
  const todayStr = today();
  let changed = false;

  for (const garden of Object.values(gardens)) {
    if (!garden.isBlocked) continue;
    // Lazy-init streak for gardens predating the streak feature
    garden.streak ??= { currentDays: 0, longestDays: 0, lastCheckedDate: todayStr };
    if (garden.streak.lastCheckedDate === todayStr) continue;

    garden.streak.currentDays += 1;
    garden.streak.longestDays = Math.max(garden.streak.longestDays, garden.streak.currentDays);
    garden.streak.lastCheckedDate = todayStr;
    stats.longestStreak = Math.max(stats.longestStreak, garden.streak.currentDays);
    changed = true;
  }

  if (changed) {
    await chrome.storage.local.set({ gardens: gardens, stats: stats });
  }
}

// Renamed-host aliases: a blocked garden for one side must also block the other
// (e.g. "twitter.com" gardens predating the rename to "x.com").
const ALIASES = {
  "twitter.com": ["x.com"],
  "x.com": ["twitter.com"]
};

// One-shot migration: ensure every blocked garden's aliases are also blocked.
// Adds them via blockSite() so rule + garden state stay in sync.
async function migrateAliases() {
  const gardens = await getGardens();
  for (const [domain, garden] of Object.entries(gardens)) {
    if (!garden.isBlocked) continue;
    for (const alias of ALIASES[domain] || []) {
      if (!gardens[alias] || !gardens[alias].isBlocked) {
        await blockSite(alias);
      }
    }
  }
}

// --- Re-sync blocking rules on startup ---
// If the extension was updated or restarted, ensure dynamic rules match stored gardens

async function syncBlockingRules() {
  await migrateAliases();
  const gardens = await getGardens();
  const existing = await chrome.declarativeNetRequest.getDynamicRules();

  // Drop gardens whose key is not a usable domain (from an old import or a hand edit).
  let dropped = false;
  for (const key of Object.keys(gardens)) {
    if (cleanDomain(key) !== key) { delete gardens[key]; dropped = true; }
  }
  if (dropped) await chrome.storage.local.set({ gardens });

  // Rebuild every rule from the stored gardens: this also moves rules written by older
  // versions (urlFilter without an end anchor, legacy hash IDs) to the current form.
  const addRules = [];
  for (const [domain, garden] of Object.entries(gardens)) {
    if (!garden.isBlocked) continue;
    addRules.push(blockRule(await assignRuleId(domain), domain));
  }
  await chrome.declarativeNetRequest.updateDynamicRules({
    removeRuleIds: existing.map(r => r.id),
    addRules
  });
  await redirectOpenTabs(gardens);
}

// --- Import (validated here; the settings page only reads the file) ---
// A backup can add gardens and restore stats, but it cannot lift a block that is on now,
// and a lower friction level in it goes through the same cooling-off as the settings page.
function num(v, min = 0) {
  const n = Number(v);
  return Number.isFinite(n) && n >= min ? n : min;
}

function isoOr(v, fallback) {
  const t = new Date(v).getTime();
  return Number.isFinite(t) ? new Date(t).toISOString() : fallback;
}

async function importData(data) {
  if (!data || typeof data !== "object" || !data.gardens || typeof data.gardens !== "object") {
    return { ok: false, error: "invalid" };
  }
  const gardens = await getGardens();
  const now = new Date().toISOString();
  let added = 0, skipped = 0;
  for (const [key, g] of Object.entries(data.gardens)) {
    const domain = cleanDomain(key);
    if (!domain || domain !== key.trim().toLowerCase() || !g || typeof g !== "object") { skipped++; continue; }
    if (gardens[domain] && gardens[domain].isBlocked) { skipped++; continue; } // on now: keep as is
    const total = num(g.totalBlockedMs);
    const streak = g.streak && typeof g.streak === "object" ? g.streak : {};
    gardens[domain] = {
      domain,
      blockedSince: isoOr(g.blockedSince, now),
      totalBlockedMs: total,
      lastGrowthTick: now, // growth before the import is already in totalBlockedMs
      growthStage: calcStage(total),
      flowerType: Math.floor(num(g.flowerType)) % FLOWER_TYPE_COUNT,
      isBlocked: g.isBlocked === true,
      streak: {
        currentDays: Math.floor(num(streak.currentDays)),
        longestDays: Math.floor(num(streak.longestDays)),
        lastCheckedDate: typeof streak.lastCheckedDate === "string" ? streak.lastCheckedDate.slice(0, 10) : today()
      }
    };
    added++;
  }
  const update = { gardens };
  if (data.stats && typeof data.stats === "object") {
    const cur = await getStats();
    update.stats = {
      totalGardensGrown: Math.max(cur.totalGardensGrown, Math.floor(num(data.stats.totalGardensGrown))),
      totalGardensDestroyed: Math.max(cur.totalGardensDestroyed, Math.floor(num(data.stats.totalGardensDestroyed))),
      longestStreak: Math.max(cur.longestStreak, Math.floor(num(data.stats.longestStreak))),
      totalBlockedTimeMs: Math.max(cur.totalBlockedTimeMs, num(data.stats.totalBlockedTimeMs))
    };
  }
  if (["retro", "dark", "beige", "slate"].includes(data.theme)) update.theme = data.theme;
  await chrome.storage.local.set(update);
  if (data.settings && typeof data.settings === "object") await updateSettings(data.settings);
  await syncBlockingRules();
  await updateBadge();
  return { ok: true, added, skipped };
}

// --- Alarms ---

// Guard: only create alarms if they don't already exist (MV3 SW restarts)
chrome.alarms.get("growthTick", (existing) => {
  if (!existing) chrome.alarms.create("growthTick", { periodInMinutes: 5 });
});
chrome.alarms.get("dailyStreak", (existing) => {
  if (!existing) chrome.alarms.create("dailyStreak", { periodInMinutes: 60 });
});

chrome.alarms.onAlarm.addListener((alarm) => {
  if (alarm.name === "growthTick") return serial(creditGrowth);
  if (alarm.name === "dailyStreak") return serial(updateStreaks);
});

// --- Install / Startup ---

chrome.runtime.onInstalled.addListener((details) => serial(async () => {
  if (details.reason === "install") {
    await chrome.storage.local.set({
      gardens: {},
      settings: { ...DEFAULT_SETTINGS },
      stats: { totalGardensGrown: 0, totalGardensDestroyed: 0, longestStreak: 0, totalBlockedTimeMs: 0 }
    });
  }
  await syncBlockingRules();
  await updateBadge();
}));

chrome.runtime.onStartup.addListener(() => serial(async () => {
  await syncBlockingRules();
  await creditGrowth();
  await updateStreaks();
  await updateBadge();
}));

// --- Message handling from popup + blocked page ---

chrome.runtime.onMessage.addListener((msg, sender, sendResponse) => {
  (async () => {
    try {
      sendResponse(await handleMessage(msg));
    } catch (err) {
      // Always answer, so a page never waits on a closed channel.
      console.error("Focus Blossom:", msg && msg.type, err);
      sendResponse({ ok: false, error: String((err && err.message) || err) });
    }
  })();
  return true; // keep channel open for async response
});

async function handleMessage(msg) {
  switch (msg.type) {
    case "blockSite": {
      const garden = await serial(() => blockSite(msg.domain));
      return garden ? { ok: true, garden } : { ok: false, error: "invalid domain" };
    }
    case "beginUnblock":
      return beginUnblock(msg.domain);
    case "cancelUnblock":
      return cancelUnblock(msg.domain);
    case "unblockSite":
      return serial(() => unblockSite(msg.domain, msg.typed));
    case "removeSite":
      return serial(() => removeSite(msg.domain));
    case "importData":
      return serial(() => importData(msg.data));
    case "getGardens": {
      const gardens = await getGardens();
      // Credit real-time growth for display accuracy, including speed multiplier
      const now = Date.now();
      const multiplier = calcMultiplier(gardens);
      for (const g of Object.values(gardens)) {
        if (g.isBlocked) {
          const elapsed = now - new Date(g.lastGrowthTick).getTime();
          g._displayTotalMs = g.totalBlockedMs + Math.floor((elapsed > 0 ? elapsed : 0) * multiplier);
          g._displayStage = calcStage(g._displayTotalMs);
        } else {
          g._displayTotalMs = g.totalBlockedMs;
          g._displayStage = g.growthStage;
        }
      }
      return { gardens, multiplier };
    }
    case "getStats":
      return { stats: await getStats() };
    case "getSettings":
      return { settings: await serial(getSettings) };
    case "updateSettings":
      return { ok: true, settings: await serial(() => updateSettings(msg.settings || {})) };
    default:
      return { error: "unknown message type" };
  }
}
