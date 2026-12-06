// LoveSpark Notes — Service Worker (MV3)
// Stateless. Handles: commands, tab registration, install.

import { migrateNewtabNotes } from './shared/migrate-newtab.js';
import { SYNC_DEBOUNCE_AFTER_SAVE } from './shared/constants.js';

// ── Google Sync (lazy-loaded, Chrome-only) ────────────────────

let _sync = null;
let _syncUnavailable = false; // decided once per service-worker life
let _syncDebounceTimer = null;

async function getSyncModule() {
  if (_sync) return _sync;
  if (_syncUnavailable) return null;
  try {
    const mod = await import('./shared/sync-google.js');
    if (mod.isGoogleSyncSupported()) {
      _sync = mod;
      return _sync;
    }
  } catch (err) {
    console.warn('[LoveSpark Notes] Google sync module could not be loaded:', err && err.message);
  }
  _syncUnavailable = true;
  return null;
}

// ── Chrome Commands ───────────────────────────────────────────

// The quick-capture popup shortcut is _execute_action in manifest.json: Chrome opens
// the popup itself and never sends it here.
chrome.commands.onCommand.addListener(async (command) => {
  if (command === 'open-app') {
    await openOrFocusApp();
  }
});

async function openOrFocusApp() {
  try {
    const result = await chrome.storage.session.get('appTab');
    const appTab = result.appTab;

    if (appTab && appTab.tabId) {
      try {
        await chrome.tabs.update(appTab.tabId, { active: true });
        await chrome.windows.update(appTab.windowId, { focused: true });
        return;
      } catch {
        // Tab no longer exists
        await chrome.storage.session.remove('appTab');
      }
    }

    // No existing tab — create new
    await chrome.tabs.create({ url: chrome.runtime.getURL('app/app.html') });
  } catch (err) {
    console.error('LoveSpark Notes: failed to open app', err);
    await chrome.tabs.create({ url: chrome.runtime.getURL('app/app.html') });
  }
}

// ── Message Handlers ──────────────────────────────────────────

chrome.runtime.onMessage.addListener((msg, sender, sendResponse) => {
  if (msg.type === 'register-app-tab' && sender.tab) {
    chrome.storage.session.set({
      appTab: { tabId: sender.tab.id, windowId: sender.tab.windowId },
    });
    sendResponse({ ok: true });
    return;
  }

  if (msg.type === 'open-app') {
    openOrFocusApp().then(() => sendResponse({ ok: true }));
    return true; // async response
  }

  if (msg.type === 'open-app-with-note') {
    chrome.storage.local.get('ls_prefs', (result) => {
      const prefs = result.ls_prefs || {};
      prefs.pendingFocusId = msg.noteId;
      chrome.storage.local.set({ ls_prefs: prefs }, () => {
        openOrFocusApp().then(() => sendResponse({ ok: true }));
      });
    });
    return true; // async response
  }

  // ── Sync Messages ──
  if (msg.type === 'sync.trigger') {
    handleSyncTrigger(msg).then(r => sendResponse(r));
    return true;
  }
  if (msg.type === 'sync.now') {
    handleSyncNow().then(r => sendResponse(r));
    return true;
  }
  if (msg.type === 'sync.status') {
    handleSyncStatus().then(r => sendResponse(r));
    return true;
  }
  if (msg.type === 'sync.signin') {
    handleSyncSignIn().then(r => sendResponse(r));
    return true;
  }
  if (msg.type === 'sync.signout') {
    handleSyncSignOut().then(r => sendResponse(r));
    return true;
  }
  if (msg.type === 'sync.tombstone') {
    handleSyncTombstone(msg.noteIds).then(r => sendResponse(r));
    return true;
  }
});

// Version snapshots are taken by the open app page (app.js startSnapshotTimer): store
// 1.0.49 ships with only `storage`, and alarms/contextMenus (snapshots, Google sync,
// the right-click clipper) need dashboard justifications the API cannot set. They are
// in git history (1.0.48) for when those are written.

// ── Sync Handlers ────────────────────────────────────────────

async function handleSyncTrigger(msg) {
  const sync = await getSyncModule();
  if (!sync) return { ok: false };

  if (msg.reason === 'manual') {
    try {
      await sync.fullSync();
    } catch (err) {
      console.warn('[LoveSpark Notes] Manual sync failed:', err && err.message);
      return { ok: false, error: String((err && err.message) || err) };
    }
    return { ok: true };
  }

  // Debounced trigger (30s) for post-save syncs
  if (_syncDebounceTimer) clearTimeout(_syncDebounceTimer);
  _syncDebounceTimer = setTimeout(async () => {
    _syncDebounceTimer = null;
    try {
      const status = await sync.getSignInStatus();
      if (status.signedIn) await sync.fullSync();
    } catch (err) {
      console.error('LoveSpark Notes: debounced sync failed', err);
    }
  }, SYNC_DEBOUNCE_AFTER_SAVE);

  return { ok: true };
}

async function handleSyncNow() {
  try {
    const sync = await getSyncModule();
    if (!sync) return { ok: false };
    const result = await sync.fullSync();
    return { ok: true, ...result };
  } catch (err) {
    return { ok: false, error: err.message };
  }
}

async function handleSyncStatus() {
  try {
    const sync = await getSyncModule();
    if (!sync) return { supported: false };

    const status = await sync.getSignInStatus();
    const stateResult = await chrome.storage.local.get('ls_sync_state');
    const state = stateResult.ls_sync_state || {};

    return {
      supported: true,
      signedIn: status.signedIn,
      email: status.email || state.userEmail || null,
      lastSyncTime: state.lastSyncTime || 0,
      lastError: state.lastError || null,
      syncing: false,
    };
  } catch {
    return { supported: false };
  }
}

async function handleSyncSignIn() {
  try {
    const sync = await getSyncModule();
    if (!sync) return { signedIn: false };
    return sync.signIn();
  } catch (err) {
    return { signedIn: false, error: err.message };
  }
}

async function handleSyncSignOut() {
  try {
    const sync = await getSyncModule();
    if (!sync) return { ok: false };
    await sync.signOut();
    return { ok: true };
  } catch (err) {
    return { ok: false, error: err.message };
  }
}

async function handleSyncTombstone(noteIds) {
  try {
    const sync = await getSyncModule();
    if (!sync) return { ok: false };
    const ids = Array.isArray(noteIds) ? noteIds : [noteIds];
    for (const id of ids) {
      await sync.addTombstone(id);
    }
    return { ok: true };
  } catch (err) {
    return { ok: false, error: err.message };
  }
}

// ── Install / Update ──────────────────────────────────────────

chrome.runtime.onInstalled.addListener(async (details) => {
  // Notes written by the New Tab edition (store 1.0.42) are carried into this
  // edition's index, so an update never shows an empty list.
  try { await migrateNewtabNotes(); } catch (err) { console.warn('LoveSpark Notes: New Tab notes not carried over', err); }

  if (details.reason === 'install') {
    // Seed welcome note (deferred to first app/popup open via notes-core.seedWelcomeNote)
    // Migration from localStorage also happens on first page load
  }
});
