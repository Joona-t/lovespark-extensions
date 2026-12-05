/**
 * Anti Brainrot — Content Script
 * Hides YouTube distractions via CSS body classes + autoplay disable
 * Architecture: hide-by-default, show-on-demand
 *
 * CSS hides everything at document_start via :not(.ab-show-*) selectors.
 * This script adds ab-show-* classes for features the user wants visible.
 * Storage read starts immediately at document_start — not waiting for body.
 */

const DEFAULT_SETTINGS = {
  masterToggle: true,
  hideHomepage: true,
  hideSidebar: true,
  hideEndscreen: true,
  hideShorts: true,
  hideMix: true,
  hideComments: true,
  hideDescription: false,
  hideLiveChat: true,
  hideMerch: true,
  hideVideoButtons: false,
  hideChannelInfo: false,
  hideNotifications: false,
  hideAnnotations: true,
  hidePlaylist: false,
  disableAutoplay: true
};

const FEATURE_CLASSES = {
  hideHomepage:     'ab-show-homepage',
  hideSidebar:      'ab-show-sidebar',
  hideEndscreen:    'ab-show-endscreen',
  hideShorts:       'ab-show-shorts',
  hideMix:          'ab-show-mix',
  hideComments:     'ab-show-comments',
  hideDescription:  'ab-show-description',
  hideLiveChat:     'ab-show-livechat',
  hideMerch:        'ab-show-merch',
  hideVideoButtons: 'ab-show-videobuttons',
  hideChannelInfo:  'ab-show-channelinfo',
  hideNotifications:'ab-show-notifications',
  hideAnnotations:  'ab-show-annotations',
  hidePlaylist:     'ab-show-playlist',
  disableAutoplay:  'ab-show-autoplay'
};

let settings = { ...DEFAULT_SETTINGS };
let didInit = false;

/* ── Core: apply body classes based on settings ─────────────────────────── */

function applySettings() {
  const body = document.body;
  if (!body) return;

  if (!settings.masterToggle) {
    for (const cls of Object.values(FEATURE_CLASSES)) {
      body.classList.add(cls);
    }
    return;
  }

  for (const [key, cls] of Object.entries(FEATURE_CLASSES)) {
    body.classList.toggle(cls, !settings[key]);
  }
}

/* Autoplay: one check per watch-page navigation, then nothing left running.
   YouTube ignores a click on the toggle until its player has really started:
   not while #movie_player is in unstarted-mode or buffering-mode, not during an
   ad, not before the video's clock has moved (checked on live YouTube
   2026-12-05). So: a short timer chain finds the player (at most ~5 s), then one
   MutationObserver on the player's class attribute waits until it plays. The
   toggle is clicked only while it says autoplay is on, at most 3 times, and the
   check stops as soon as it says off. Everything is also stopped on the next
   navigation. */
const AUTOPLAY_FIND_ATTEMPTS = 17;
const AUTOPLAY_RETRY_MS = 300;
const AUTOPLAY_CONFIRM_MS = 600;
const AUTOPLAY_MAX_CLICKS = 3;
let autoplayTimer = 0;
let autoplayObserver = null;

function stopAutoplayCheck() {
  clearTimeout(autoplayTimer);
  autoplayTimer = 0;
  if (autoplayObserver) {
    autoplayObserver.disconnect();
    autoplayObserver = null;
  }
}

function disableAutoplay() {
  stopAutoplayCheck();
  if (!settings.disableAutoplay || !settings.masterToggle) return;
  if (location.pathname !== '/watch') return;

  let clicks = 0;
  function attempt(player) {
    autoplayTimer = 0;
    const toggle = player.querySelector('.ytp-autonav-toggle-button');
    if (!toggle) return;
    if (toggle.getAttribute('aria-checked') !== 'true') {
      stopAutoplayCheck();
      return;
    }
    const video = player.querySelector('video');
    const cls = player.classList;
    if (cls.contains('unstarted-mode') || cls.contains('buffering-mode') || cls.contains('ad-showing') ||
        !video || !(video.currentTime > 0)) {
      return; // not started yet: the observer calls again on the next state change
    }
    if (clicks >= AUTOPLAY_MAX_CLICKS) {
      stopAutoplayCheck();
      return;
    }
    clicks++;
    toggle.click();
    autoplayTimer = setTimeout(() => attempt(player), AUTOPLAY_CONFIRM_MS);
  }

  let attempts = 0;
  function findPlayer() {
    autoplayTimer = 0;
    const player = document.getElementById('movie_player');
    if (player) {
      autoplayObserver = new MutationObserver(() => {
        if (!autoplayTimer) attempt(player);
      });
      autoplayObserver.observe(player, { attributes: true, attributeFilter: ['class'] });
      attempt(player);
      return;
    }
    if (++attempts < AUTOPLAY_FIND_ATTEMPTS) {
      autoplayTimer = setTimeout(findPlayer, AUTOPLAY_RETRY_MS);
    }
  }
  findPlayer();
}

/* Shorts: with Hide Shorts on, a /shorts/<id> page opens the same video in the
   normal watch page, where the player has pause, seek and no swipe-to-next feed. */
function redirectShorts() {
  if (!settings.hideShorts || !settings.masterToggle) return false;
  const m = location.pathname.match(/^\/shorts\/([A-Za-z0-9_-]{6,})/);
  if (!m) return false;
  location.replace('/watch?v=' + m[1]);
  return true;
}

/* ── Settings loading ───────────────────────────────────────────────────── */

function loadSettings() {
  browser.storage.local.get(DEFAULT_SETTINGS).then(result => {
    settings = result;
    if (redirectShorts()) return;
    applySettings();
    disableAutoplay();
  }).catch(() => {
    applySettings();
  });
}

function onNavigate() {
  if (redirectShorts()) return;
  applySettings();
  disableAutoplay();
}

/* ── Initialization ─────────────────────────────────────────────────────── */

function init() {
  if (didInit) return;
  didInit = true;

  applySettings();

  // YouTube SPA navigation (also fires on back/forward). One event per navigation,
  // so one autoplay check per navigation.
  document.addEventListener('yt-navigate-finish', onNavigate);

  // Settings changes from popup
  browser.storage.onChanged.addListener((changes, areaName) => {
    if (areaName === 'local') {
      loadSettings();
    }
  });
}

/* ── Bootstrap: start ASAP, don't wait ──────────────────────────────────── */

// 1. Start storage read IMMEDIATELY at document_start (before body exists)
//    This runs in parallel with HTML parsing — shaves ~100ms off the delay.
loadSettings();

// 2. Detect body creation as early as possible, then init
if (document.body) {
  init();
} else {
  // MutationObserver fires the instant <body> is created by the parser —
  // significantly earlier than DOMContentLoaded.
  const observer = new MutationObserver(() => {
    if (document.body) {
      observer.disconnect();
      init();
    }
  });
  observer.observe(document.documentElement, { childList: true });

  // Fallback: DOMContentLoaded (in case MutationObserver misses it)
  document.addEventListener('DOMContentLoaded', () => {
    observer.disconnect();
    init();
  });
}
