'use strict';

(function() {
  let blockedCount = 0;
  let enabled = false;
  let observer = null;
  const pendingMedia = new Set();
  let flushTimer = null;
  const FLUSH_DEBOUNCE_MS = 150;

  function loadEnabled() {
    return new Promise((resolve) => {
      chrome.storage.local.get(['isEnabled'], (data) => {
        resolve(data.isEnabled !== false);
      });
    });
  }

  function pauseMedia(el) {
    if (!el) return false;
    let blocked = false;

    // Pause the element if it is playing
    if (!el.paused) {
      el.pause();
      blocked = true;
    }

    // Remove autoplay attribute to prevent future auto-starts
    if (el.hasAttribute('autoplay')) {
      el.removeAttribute('autoplay');
      blocked = true;
    }

    return blocked;
  }

  function reportBlocked(count) {
    if (count <= 0) return;
    blockedCount += count;
    try {
      chrome.runtime.sendMessage({ type: 'MEDIA_BLOCKED', count: count });
    } catch (e) {
      // Extension context may be invalidated
    }
  }

  function blockElements(elements) {
    let count = 0;
    elements.forEach((el) => {
      if (pauseMedia(el)) {
        count++;
      }
    });
    reportBlocked(count);
  }

  function scanAndBlock() {
    if (!enabled) return;
    blockElements(document.querySelectorAll('video, audio'));
  }

  function flushPendingMedia() {
    flushTimer = null;
    if (!enabled || pendingMedia.size === 0) {
      pendingMedia.clear();
      return;
    }
    const batch = Array.from(pendingMedia);
    pendingMedia.clear();
    blockElements(batch);
  }

  function scheduleFlush() {
    if (flushTimer !== null) return;
    if (typeof setTimeout === 'function') {
      flushTimer = setTimeout(flushPendingMedia, FLUSH_DEBOUNCE_MS);
    } else {
      flushPendingMedia();
    }
  }

  function stopObserver() {
    if (observer) {
      observer.disconnect();
      observer = null;
    }
    if (flushTimer !== null && typeof clearTimeout === 'function') {
      clearTimeout(flushTimer);
      flushTimer = null;
    }
    pendingMedia.clear();
  }

  // Observe DOM for dynamically added media elements (debounced & incremental —
  // avoids calling chrome.storage.local.get and rescanning the full document
  // on every DOM mutation across <all_urls>).
  function startObserver() {
    if (observer || !enabled) return observer;
    observer = new MutationObserver((mutations) => {
      if (!enabled) return;
      let queued = false;
      for (let i = 0; i < mutations.length; i++) {
        const added = mutations[i].addedNodes;
        for (let j = 0; j < added.length; j++) {
          const node = added[j];
          if (!node || node.nodeType !== 1) continue;
          const tag = node.tagName;
          if (tag === 'VIDEO' || tag === 'AUDIO') {
            pendingMedia.add(node);
            queued = true;
          } else if (node.childElementCount !== 0 && node.querySelectorAll) {
            const nested = node.querySelectorAll('video, audio');
            for (let k = 0; k < nested.length; k++) {
              pendingMedia.add(nested[k]);
              queued = true;
            }
          }
        }
      }
      if (queued) {
        scheduleFlush();
      }
    });

    observer.observe(document.documentElement, {
      childList: true,
      subtree: true,
    });

    return observer;
  }

  // Listen for enable/disable changes and connect/disconnect observer cleanly
  chrome.storage.onChanged.addListener((changes) => {
    if (!changes.isEnabled) return;
    enabled = changes.isEnabled.newValue !== false;
    if (enabled) {
      scanAndBlock();
      startObserver();
    } else {
      stopObserver();
    }
  });

  // Single initial storage read: wires both initial scan and observer
  loadEnabled().then((isOn) => {
    enabled = isOn;
    if (!enabled) return;
    if (document.readyState === 'loading') {
      document.addEventListener('DOMContentLoaded', () => {
        if (enabled) scanAndBlock();
      }, { once: true });
    } else {
      scanAndBlock();
    }
    startObserver();
  });
})();
