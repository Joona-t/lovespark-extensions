'use strict';

// ============================================================
// LoveSpark YouTube Shield — Layer 2: MAIN World Injector
// Intercepts YouTube's player API responses and strips ad data
// BEFORE the player ever sees it. No ads load = no detection.
// ============================================================

(function() {

  // All known ad-related keys in YouTube's player/next API responses.
  // Removing these from the JSON means the player has no ad config
  // to act on — it simply plays the video.
  const AD_KEYS_SET = new Set([
    'adPlacements',
    'adSlots',
    'playerAds',
    'adBreakParams',
    'adBreakHeartbeatParams',
    'instreamAdBreakConfig',
    'linearAdSequenceRenderer',
    'instreamVideoAdRenderer',
    'adPlacementRenderer',
    'adBreakServiceRenderer',
    'promotedSparklesWebRenderer',
    'searchPyvRenderer',
    'promotedSparklesTextSearchRenderer',
    'adSlotRenderer',
    'playerLegacyDesktopWatchAdsRenderer',
    'adLayoutLoggingData',
    'invideoOverlayAdRenderer',
    'bannerPromoRenderer',
    'statementBannerRenderer',
    'promotedVideoRenderer',
    'sparklesPlayerResponse',
    'adBreakAutoPlayParams',
  ]);

  // Pre-lowercased needles that indicate adblock detection messaging
  const ADBLOCK_DETECT_NEEDLES = [
    'ad blockers',
    'ad blocker',
    'adblock',
    'ad blockers violate',
    'allow youtube ads',
  ];

  /**
   * Recursively strip ad-related keys from a YouTube API response object.
   * Operates in-place for performance — no cloning.
   */
  function stripAds(obj) {
    if (!obj || typeof obj !== 'object') return;

    if (Array.isArray(obj)) {
      for (let i = 0; i < obj.length; i++) {
        const item = obj[i];
        if (item && typeof item === 'object') stripAds(item);
      }
      return;
    }

    // Neuter adblock detection messages in playability status
    const status = obj.playabilityStatus;
    if (status && typeof status === 'object') {
      const reason = status.reason || '';
      const subreason = status.messages?.[0] || '';
      const lower = (reason + subreason).toLowerCase();

      for (let i = 0; i < ADBLOCK_DETECT_NEEDLES.length; i++) {
        if (lower.includes(ADBLOCK_DETECT_NEEDLES[i])) {
          // Clear the block — make video playable again
          status.status = 'OK';
          delete status.reason;
          delete status.messages;
          delete status.errorScreen;
          delete status.playabilityStatus;
          break;
        }
      }
    }

    // Single key pass: O(1) Set lookup per key instead of scanning AD_KEYS
    // on every nested object + allocating Object.values(obj).
    const keys = Object.keys(obj);
    for (let i = 0; i < keys.length; i++) {
      const key = keys[i];
      if (AD_KEYS_SET.has(key)) {
        delete obj[key];
      } else {
        const val = obj[key];
        if (val && typeof val === 'object') stripAds(val);
      }
    }
  }

  // ---- Patch fetch() ----
  // YouTube's modern player loads config via fetch() to /youtubei/v1/player
  // and /youtubei/v1/next. We intercept the response, parse it, strip ads,
  // and return the cleaned JSON. The player never knows ads existed.

  const _origFetch = window.fetch;

  window.fetch = async function(...args) {
    const url = (args[0] instanceof Request) ? args[0].url : String(args[0]);

    const response = await _origFetch.apply(this, args);

    // Only intercept YouTube player/next API calls
    if (!url.includes('/youtubei/v1/player') && !url.includes('/youtubei/v1/next')) {
      return response;
    }

    try {
      const clone = response.clone();
      const json = await clone.json();

      stripAds(json);

      return new Response(JSON.stringify(json), {
        status: response.status,
        statusText: response.statusText,
        headers: response.headers,
      });
    } catch (_) {
      // If JSON parse fails, return original response untouched
      return response;
    }
  };

  // ---- Patch XMLHttpRequest ----
  // Legacy codepath — some YouTube embeds and older player versions
  // still use XHR instead of fetch.

  const _origXHROpen = XMLHttpRequest.prototype.open;
  const _origXHRSend = XMLHttpRequest.prototype.send;

  XMLHttpRequest.prototype.open = function(method, url, ...rest) {
    this._lsUrl = url;
    return _origXHROpen.call(this, method, url, ...rest);
  };

  XMLHttpRequest.prototype.send = function(...args) {
    const url = this._lsUrl || '';

    if (url.includes('/youtubei/v1/player') || url.includes('/youtubei/v1/next')) {
      this.addEventListener('readystatechange', function() {
        if (this.readyState !== 4) return;

        try {
          const json = JSON.parse(this.responseText);
          stripAds(json);
          const cleaned = JSON.stringify(json);

          // Override responseText with cleaned version
          Object.defineProperty(this, 'responseText', { value: cleaned, writable: false });
          Object.defineProperty(this, 'response', { value: cleaned, writable: false });
        } catch (_) {
          // Parse failed — leave response untouched
        }
      });
    }

    return _origXHRSend.apply(this, args);
  };

  // ---- Anti-detection: remove adblock warning overlays ----
  // YouTube may inject a modal overlay warning about ad blockers.
  // We watch for it and remove it immediately, then resume video.

  function nukeAdblockWarning() {
    let removedWarning = false;

    // The enforcement overlay
    const enforcementEl = document.querySelector(
      'ytd-enforcement-message-view-model, tp-yt-paper-dialog:has(.yt-ad-blocking-renderer)'
    );
    if (enforcementEl) {
      enforcementEl.remove();
      removedWarning = true;
    }

    // The popup dialog about ad blockers
    const dialogs = document.querySelectorAll('tp-yt-paper-dialog');
    for (let i = 0; i < dialogs.length; i++) {
      const dialog = dialogs[i];
      const lower = (dialog.textContent || '').toLowerCase();
      for (let j = 0; j < ADBLOCK_DETECT_NEEDLES.length; j++) {
        if (lower.includes(ADBLOCK_DETECT_NEEDLES[j])) {
          dialog.remove();
          removedWarning = true;
          break;
        }
      }
    }

    // Remove backdrop overlay
    const backdrop = document.querySelector('tp-yt-iron-overlay-backdrop');
    if (backdrop && backdrop.style.display !== 'none') {
      backdrop.style.display = 'none';
      removedWarning = true;
    }

    // Restore video playback only when a detection overlay/backdrop was cleared
    if (removedWarning) {
      const video = document.querySelector('video.html5-main-video');
      if (video && video.paused) {
        video.play().catch(() => {});
      }
    }

    // Restore body scrolling only when actually locked to 'hidden' (avoids
    // forcing root style recalculation on every pass). Guard document.body
    // because this script runs at document_start (BUG-006).
    if (document.body && document.body.style && document.body.style.overflow === 'hidden') {
      document.body.style.overflow = '';
    }
    if (document.documentElement && document.documentElement.style && document.documentElement.style.overflow === 'hidden') {
      document.documentElement.style.overflow = '';
    }
  }

  // Coalesce high-frequency YouTube DOM mutations (playback bar, live chat)
  // and ignore non-element mutations so we do not run :has() queries 100+/s.
  const OBSERVER_COALESCE_MS = 200;
  let nukeTimer = null;

  function hasAddedElement(mutations) {
    if (!Array.isArray(mutations)) return false;
    for (let i = 0; i < mutations.length; i++) {
      const added = mutations[i] && mutations[i].addedNodes;
      if (!added || !added.length) continue;
      for (let j = 0; j < added.length; j++) {
        if (added[j] && added[j].nodeType === 1) return true;
      }
    }
    return false;
  }

  function handleMutations(mutations) {
    if (!hasAddedElement(mutations)) return;
    if (nukeTimer !== null) return;
    if (typeof setTimeout === 'function') {
      nukeTimer = setTimeout(() => {
        nukeTimer = null;
        nukeAdblockWarning();
      }, OBSERVER_COALESCE_MS);
    } else {
      nukeAdblockWarning();
    }
  }

  // Run anti-detection on a mutation observer — catches dynamically injected warnings.
  // No setInterval fallback: the observer already covers this (YouTube's DOM
  // churns constantly, so any injected warning triggers a mutation almost
  // immediately), and a poll loop here would contradict the suite's
  // no-setInterval-for-DOM-watching rule this file's own header claims to follow.
  const observer = new MutationObserver(handleMutations);
  observer.observe(document.documentElement, { childList: true, subtree: true });

  // One-shot initial pass in case a warning is already present at inject time
  // (before any mutation has occurred for the observer to react to).
  nukeAdblockWarning();

})();
