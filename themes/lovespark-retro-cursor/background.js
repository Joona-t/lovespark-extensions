importScripts("packs.js");

const P = globalThis.LOVESPARK_PACKS;
const K = P.KEYS;
const REG_ID = "lovespark-cursor-css";

// Never changes what a person picked while it exists: a stored pack that still exists
// stays, a retired pack (the Pointer packs of v1.1.44, the three still Classic packs of
// v1.1.46) moves to its replacement in packs.js, anything else unknown gets the default. Only a new
// install gets DEFAULT.
async function ensureDefaults() {
  const current = await chrome.storage.local.get([K.enabled, K.pack]);
  const patch = {};

  if (typeof current[K.enabled] !== "boolean") {
    patch[K.enabled] = true;
  }
  const stored = current[K.pack];
  const safe = P.sanitize(stored);
  if (stored !== safe) {
    patch[K.pack] = safe;
  }

  if (Object.keys(patch).length > 0) {
    await chrome.storage.local.set(patch);
  }
}

async function readState() {
  const s = await chrome.storage.local.get([K.enabled, K.pack]);
  return {
    enabled: typeof s[K.enabled] === "boolean" ? s[K.enabled] : true,
    pack: P.sanitize(s[K.pack])
  };
}

const sheetFor = (state) => (state.enabled ? P.cssFile(state.pack) : null);

// The still cursor is a CSS-only content script in every frame: no JavaScript world
// per frame (about 0.22 MB of heap each), and it is there before the first paint.
//
// Older Chrome (docs, read 2026-12-05): registerContentScripts and friends are
// Chrome 96+, matchOriginAsFallback Chrome 119+. Chrome 109 is the last version for
// Windows 7/8.1, so: register with matchOriginAsFallback, and if that is rejected,
// without it (only about:blank/srcdoc frames go without). If the API is missing
// (Chrome 88-95) or still fails, this returns false and pages get the sheet through
// insertCSS when their top frame asks (content_script.js checkSheet).
const FALLBACK_KEY = "matchOriginAsFallback";

async function syncRegistration(state) {
  const s = chrome.scripting;
  if (!s || !s.registerContentScripts || !s.getRegisteredContentScripts) return false;
  try {
    const file = sheetFor(state);
    const regs = await s.getRegisteredContentScripts({ ids: [REG_ID] });
    if (!file) {
      if (regs.length) await s.unregisterContentScripts({ ids: [REG_ID] });
      return true;
    }
    if (regs.length && regs[0].css && regs[0].css[0] === file) return true;
    const script = {
      id: REG_ID,
      css: [file],
      matches: ["<all_urls>"],
      allFrames: true,
      runAt: "document_start",
      persistAcrossSessions: true,
      [FALLBACK_KEY]: true // about:blank, srcdoc and blob frames, as match_about_blank did
    };
    const call = (sc) => (regs.length ? s.updateContentScripts([sc]) : s.registerContentScripts([sc]));
    try {
      await call(script);
    } catch {
      const plain = { ...script };
      delete plain[FALLBACK_KEY];
      await call(plain);
    }
    return true;
  } catch {
    return false;
  }
}

async function openTabs() {
  try {
    return (await chrome.tabs.query({ discarded: false })).filter((t) => typeof t.id === "number");
  } catch {
    return [];
  }
}

// Pages already open keep the sheet they loaded with, so a change is applied on top
// of it: insert the new sheet (a later injected sheet wins at equal specificity),
// then drop the one inserted before. Turning cursors off inserts off.css.
async function applyToTab(tabId, next, prev) {
  const target = { tabId, allFrames: true };
  try {
    await chrome.scripting.insertCSS({ target, files: [next] });
    // removeCSS is Chrome 90+; below it the newer sheet still wins, being later.
    if (prev && prev !== next && chrome.scripting.removeCSS) await chrome.scripting.removeCSS({ target, files: [prev] });
  } catch {
    // Pages the browser refuses to script (chrome://, the Web Store, other extensions,
    // file:// without access) or no site access: nothing to do.
  }
}

async function applyToOpenTabs(next, prev) {
  const tabs = await openTabs();
  await Promise.all(tabs.map((t) => applyToTab(t.id, next, prev)));
}

// Content scripts declared in the manifest only run in pages loaded after the
// extension is installed or updated (BUG 2026-10-13), and executeScript/insertCSS need
// host_permissions (BUG 2026-11-01). On install/update: put the cursor into every open
// tab, start the animation script in each top frame, and remove the <style> a v1.1.44
// copy left in open pages (its script is orphaned and would no longer follow changes).
async function setUpOpenTabs(state, fromOldVersion) {
  const sheet = sheetFor(state) || P.OFF_CSS;
  const tabs = await openTabs();
  await Promise.all(tabs.map(async (t) => {
    if (fromOldVersion) {
      // One-off, only when updating from a version that injected a <style> per frame.
      try {
        await chrome.scripting.executeScript({
          target: { tabId: t.id, allFrames: true },
          func: () => { const old = document.getElementById("lovespark-cursors"); if (old) old.remove(); }
        });
      } catch {
        // Not scriptable, or no executeScript func (Chrome < 92): go on, the steps
        // below fail quietly on pages that cannot be scripted.
      }
    }
    await applyToTab(t.id, sheet, null);
    try {
      await chrome.scripting.executeScript({
        target: { tabId: t.id },
        files: ["packs.js", "cursor_frames.js", "content_script.js"]
      });
    } catch {
      // ignore, as above
    }
  }));
}

function olderThan(version, ref) {
  const v = String(version || "0").split(".").map((n) => parseInt(n, 10) || 0);
  for (let i = 0; i < ref.length; i++) {
    if ((v[i] || 0) !== ref[i]) return (v[i] || 0) < ref[i];
  }
  return false;
}

// Each step runs even if the one before it failed: a registration problem must never
// keep open tabs from getting their cursor.
async function step(fn) {
  try {
    return await fn();
  } catch {
    return undefined;
  }
}

chrome.runtime.onInstalled.addListener((details) => {
  void (async () => {
    await step(ensureDefaults);
    const state = (await step(readState)) || { enabled: true, pack: P.DEFAULT };
    await step(() => syncRegistration(state));
    if (details.reason === "install" || details.reason === "update") {
      await step(() => setUpOpenTabs(state, details.reason === "update" && olderThan(details.previousVersion, [1, 1, 45])));
    }
  })();
});

chrome.runtime.onStartup.addListener(() => {
  void (async () => {
    await step(ensureDefaults);
    const state = await step(readState);
    if (state) await step(() => syncRegistration(state));
  })();
});

// The popup writes settings straight to storage.local. Pack and on/off are applied
// here (registration for new pages, insertCSS for open ones); the animation switch is
// read by content_script.js itself.
chrome.storage.onChanged.addListener((changes, area) => {
  if (area !== "local" || (!changes[K.enabled] && !changes[K.pack])) return;
  void (async () => {
    const state = await readState();
    const before = {
      enabled: changes[K.enabled] ? changes[K.enabled].oldValue !== false : state.enabled,
      pack: changes[K.pack] ? P.sanitize(changes[K.pack].oldValue) : state.pack
    };
    await step(() => syncRegistration(state));
    await step(() => applyToOpenTabs(sheetFor(state) || P.OFF_CSS, sheetFor(before) || P.OFF_CSS));
  })();
});

// A top frame whose sheet does not match the settings (it loaded while the
// registration was being changed, or the registration was lost) asks for the right one.
chrome.runtime.onMessage.addListener((msg, sender) => {
  if (!msg || msg.type !== "lovespark-cursor-resync" || !sender.tab || typeof sender.tab.id !== "number") return;
  void (async () => {
    const state = (await step(readState)) || { enabled: true, pack: P.DEFAULT };
    await step(() => syncRegistration(state));
    await applyToTab(sender.tab.id, sheetFor(state) || P.OFF_CSS, null);
  })();
});
