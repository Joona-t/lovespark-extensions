'use strict';
// Deterministic regression & resource-bound tests for the 4 optimized content
// scripts: yt-shield/inject.js, noise-blocker/content.js,
// focus-highlight/content.js, and page-ruler/content.js.
// Run: node tests/content-scripts-perf.test.js

const assert = require('assert');
const fs = require('fs');
const path = require('path');
const vm = require('vm');

const ROOT = path.resolve(__dirname, '..');

function loadSrc(relPath) {
  return fs.readFileSync(path.join(ROOT, relPath), 'utf8');
}

function makeFakeTimers() {
  let nextId = 1;
  const timers = new Map();
  const rafs = new Map();
  return {
    setTimeout(fn, ms) {
      const id = nextId++;
      timers.set(id, { fn, ms });
      return id;
    },
    clearTimeout(id) {
      timers.delete(id);
    },
    requestAnimationFrame(fn) {
      const id = nextId++;
      rafs.set(id, fn);
      return id;
    },
    cancelAnimationFrame(id) {
      rafs.delete(id);
    },
    flushTimers() {
      const entries = Array.from(timers.entries());
      timers.clear();
      for (const [, t] of entries) t.fn();
    },
    flushRaf() {
      const entries = Array.from(rafs.entries());
      rafs.clear();
      for (const [, fn] of entries) fn(16);
    },
    pendingTimers() { return timers.size; },
    pendingRafs() { return rafs.size; },
  };
}

let passed = 0;
async function test(name, fn) {
  await fn();
  passed++;
  console.log('ok   - ' + name);
}

(async () => {
  // 1. yt-shield/inject.js — debounced MutationObserver + conditional overflow + Set stripAds
  await test('yt-shield coalesces 500 DOM mutations into 1 scan & preserves ad/warning stripping', async () => {
    const src = loadSrc('full-power/lovespark-yt-shield/inject.js');
    const timers = makeFakeTimers();
    let observerCb = null;
    let qsCalls = 0;
    let qsaCalls = 0;
    let overflowWrites = 0;
    let enforcementRemoved = false;
    let videoPlayed = false;

    const makeStyle = (initialOverflow) => {
      let _ov = initialOverflow;
      return {
        get overflow() { return _ov; },
        set overflow(v) { overflowWrites++; _ov = v; },
      };
    };

    const enforcementEl = { remove() { enforcementRemoved = true; } };
    const videoEl = { paused: true, play() { videoPlayed = true; return Promise.resolve(); } };
    let hasWarning = false;

    const document = {
      documentElement: { style: makeStyle('') },
      body: { style: makeStyle('') },
      querySelector(sel) {
        qsCalls++;
        if (sel.includes('ytd-enforcement-message-view-model')) return hasWarning ? enforcementEl : null;
        if (sel.includes('video.html5-main-video')) return videoEl;
        return null;
      },
      querySelectorAll() {
        qsaCalls++;
        return [];
      },
    };

    let fetchPayload = null;
    class FakeResponse {
      constructor(body, init) { this.body = body; this.init = init; }
      clone() { return this; }
      async json() { return JSON.parse(JSON.stringify(fetchPayload)); }
    }

    const sandbox = {
      console,
      document,
      MutationObserver: class {
        constructor(cb) { observerCb = cb; }
        observe() {}
        disconnect() {}
      },
      XMLHttpRequest: class { open() {} send() {} addEventListener() {} },
      fetch: async () => new FakeResponse('{}', { status: 200, statusText: 'OK', headers: {} }),
      Response: FakeResponse,
      Request: class { constructor(url) { this.url = url; } },
      setTimeout: timers.setTimeout,
      clearTimeout: timers.clearTimeout,
      Set, JSON, Object, Promise, Array, String, Error, TypeError, Symbol, Reflect, Proxy,
    };
    sandbox.window = sandbox;
    sandbox.self = sandbox;
    sandbox.globalThis = sandbox;

    vm.runInNewContext(src, sandbox, { filename: 'inject.js' });
    // Initial pass ran once; reset counters.
    const initialOverflowWrites = overflowWrites;
    assert.strictEqual(initialOverflowWrites, 0, 'overflow should not be written when not hidden');
    qsCalls = 0;
    qsaCalls = 0;

    // Fire 200 text-only mutations (nodeType=3) -> 0 timers, 0 DOM scans
    for (let i = 0; i < 200; i++) {
      observerCb([{ addedNodes: [{ nodeType: 3 }] }]);
    }
    assert.strictEqual(timers.pendingTimers(), 0, 'text mutations must not schedule DOM scan');
    assert.strictEqual(qsCalls, 0);

    // Fire 500 rapid element mutations -> coalesced into 1 timer & 1 scan
    hasWarning = true;
    document.body.style.overflow = 'hidden';
    overflowWrites = 0;
    for (let i = 0; i < 500; i++) {
      observerCb([{ addedNodes: [{ nodeType: 1 }] }]);
    }
    assert.strictEqual(timers.pendingTimers(), 1, '500 mutations must coalesce into 1 pending timer');
    assert.strictEqual(qsCalls, 0, 'scan must be deferred until debounce fires');

    timers.flushTimers();
    assert.strictEqual(qsaCalls, 1, 'exactly 1 coalesced scan should run');
    assert.strictEqual(enforcementRemoved, true, 'enforcement overlay must still be removed');
    assert.strictEqual(videoPlayed, true, 'paused video must resume when warning removed');
    assert.strictEqual(overflowWrites, 1, 'overflow cleared once when hidden');

    // Verify stripAds cleans nested ad keys and playabilityStatus block via fetch
    fetchPayload = {
      adPlacements: [{ id: 1 }],
      playerAds: [1, 2],
      playabilityStatus: { status: 'UNPLAYABLE', reason: 'Ad blockers violate YouTube Terms' },
      nested: { bannerPromoRenderer: { x: 1 }, keep: 42 },
    };
    const res = await sandbox.window.fetch('https://www.youtube.com/youtubei/v1/player');
    const cleaned = JSON.parse(res.body);
    assert.strictEqual('adPlacements' in cleaned, false);
    assert.strictEqual('playerAds' in cleaned, false);
    assert.strictEqual('bannerPromoRenderer' in cleaned.nested, false);
    assert.strictEqual(cleaned.nested.keep, 42);
    assert.strictEqual(cleaned.playabilityStatus.status, 'OK');
  });

  // 2. noise-blocker/content.js — cached enabled state + disconnect on disable + incremental media flush
  await test('noise-blocker caches storage state, disconnects on disable, and avoids full-document rescans', async () => {
    const src = loadSrc('privacy/lovespark-noise-blocker/content.js');
    const timers = makeFakeTimers();
    let observerCb = null;
    let disconnected = 0;
    let storageReads = 0;
    let docQsaCalls = 0;
    let onChangedListener = null;
    const sentMessages = [];

    const document = {
      readyState: 'complete',
      documentElement: {},
      querySelectorAll() {
        docQsaCalls++;
        return [];
      },
      addEventListener() {},
    };

    const chrome = {
      storage: {
        local: {
          get(keys, cb) {
            storageReads++;
            cb({ isEnabled: true });
          },
        },
        onChanged: {
          addListener(fn) { onChangedListener = fn; },
        },
      },
      runtime: {
        sendMessage(msg) { sentMessages.push(msg); },
      },
    };

    const sandbox = {
      console,
      document,
      chrome,
      MutationObserver: class {
        constructor(cb) { observerCb = cb; }
        observe() {}
        disconnect() { disconnected++; }
      },
      setTimeout: timers.setTimeout,
      clearTimeout: timers.clearTimeout,
      Set, Array, Promise, Object,
    };
    sandbox.window = sandbox;
    sandbox.globalThis = sandbox;

    vm.runInNewContext(src, sandbox, { filename: 'noise-blocker/content.js' });
    await Promise.resolve();
    await Promise.resolve();

    assert.strictEqual(storageReads, 1, 'must read chrome.storage.local once on boot');
    assert.strictEqual(docQsaCalls, 1, 'initial scan runs once on boot');

    // Simulate 100 dynamically added playing <video> nodes + 200 leaf <span> nodes
    let pausedCount = 0;
    for (let i = 0; i < 200; i++) {
      observerCb([{ addedNodes: [{ nodeType: 1, tagName: 'SPAN', childElementCount: 0, querySelectorAll() { throw new Error('must skip leaf'); } }] }]);
    }
    const videos = [];
    for (let i = 0; i < 10; i++) {
      const v = {
        nodeType: 1,
        tagName: 'VIDEO',
        paused: false,
        pause() { this.paused = true; pausedCount++; },
        hasAttribute() { return true; },
        removeAttribute() {},
      };
      videos.push(v);
      observerCb([{ addedNodes: [v] }]);
    }
    timers.flushTimers();

    assert.strictEqual(storageReads, 1, 'mutations must NOT re-read chrome.storage.local');
    assert.strictEqual(docQsaCalls, 1, 'mutations must NOT rescan full document');
    assert.strictEqual(pausedCount, 10, 'all 10 newly added videos must be paused');
    assert.strictEqual(sentMessages.length, 1);
    assert.strictEqual(sentMessages[0].count, 10);

    // Disable via storage.onChanged -> must disconnect observer
    onChangedListener({ isEnabled: { newValue: false } });
    assert.strictEqual(disconnected, 1, 'disabling must disconnect MutationObserver');
  });

  // 3. focus-highlight/content.js — rAF throttle + lastEl memoization skips getBoundingClientRect
  await test('focus-highlight coalesces mousemoves via rAF and skips getBoundingClientRect on same element', async () => {
    const src = loadSrc('reading/lovespark-focus-highlight/content.js');
    const timers = makeFakeTimers();
    const listeners = {};
    const winListeners = {};
    let rectCalls = 0;
    let overlayEl = null;

    const p1 = {
      closest() { return p1; },
      getBoundingClientRect() { rectCalls++; return { top: 10, left: 20, bottom: 50, right: 300 }; },
    };
    const p2 = {
      closest() { return p2; },
      getBoundingClientRect() { rectCalls++; return { top: 80, left: 20, bottom: 120, right: 300 }; },
    };

    const document = {
      documentElement: { appendChild(el) { overlayEl = el; el.parentNode = this; }, removeChild() {} },
      createElement() { return { style: {}, setAttribute() {} }; },
      addEventListener(type, fn) { listeners[type] = fn; },
      removeEventListener(type) { delete listeners[type]; },
    };

    let msgHandler = null;
    const sandbox = {
      console,
      document,
      innerWidth: 1280,
      innerHeight: 800,
      addEventListener(type, fn) { winListeners[type] = fn; },
      removeEventListener(type) { delete winListeners[type]; },
      matchMedia: () => ({ matches: false, addEventListener() {} }),
      chrome: { runtime: { onMessage: { addListener(fn) { msgHandler = fn; } } } },
      requestAnimationFrame: timers.requestAnimationFrame,
      cancelAnimationFrame: timers.cancelAnimationFrame,
      setTimeout: timers.setTimeout,
      clearTimeout: timers.clearTimeout,
      Math,
    };
    sandbox.window = sandbox;
    sandbox.globalThis = sandbox;

    vm.runInNewContext(src, sandbox, { filename: 'focus-highlight/content.js' });
    msgHandler({ type: 'ENABLE_HIGHLIGHT', dimOpacity: 0.3 }, {}, () => {});

    // 200 mousemoves over the same paragraph across 20 animation frames
    for (let f = 0; f < 20; f++) {
      for (let m = 0; m < 10; m++) {
        listeners.mousemove({ target: p1 });
      }
      timers.flushRaf();
    }
    assert.strictEqual(rectCalls, 1, '200 mousemoves over same <p> must invoke getBoundingClientRect once');
    assert.ok(overlayEl.style.clipPath.includes('polygon('), 'clipPath must be applied');

    // Moving to a different paragraph recomputes once
    listeners.mousemove({ target: p2 });
    timers.flushRaf();
    assert.strictEqual(rectCalls, 2);

    // Scrolling resets memoized lastEl so hovering p2 again recomputes fresh position
    listeners.scroll();
    listeners.mousemove({ target: p2 });
    timers.flushRaf();
    assert.strictEqual(rectCalls, 3);
  });

  // 4. page-ruler/content.js — rAF throttle + GPU transform translate3d (zero style.top churn)
  await test('page-ruler uses rAF-throttled translate3d and never mutates style.top on mousemove', async () => {
    const src = loadSrc('reading/lovespark-page-ruler/content.js');
    const timers = makeFakeTimers();
    const listeners = {};
    let topWrites = 0;
    let transformWrites = 0;
    let lastTransform = '';

    const rulerNode = {
      style: {
        cssText: '',
        set top(v) { topWrites++; this._top = v; },
        get top() { return this._top; },
        set transform(v) { transformWrites++; lastTransform = v; },
        get transform() { return lastTransform; },
      },
      setAttribute() {},
    };

    const document = {
      documentElement: { appendChild(el) { el.parentNode = this; }, removeChild() {} },
      createElement() { return rulerNode; },
      addEventListener(type, fn) { listeners[type] = fn; },
      removeEventListener(type) { delete listeners[type]; },
    };

    let msgHandler = null;
    const sandbox = {
      console,
      document,
      matchMedia: () => ({ matches: false, addEventListener() {} }),
      chrome: { runtime: { onMessage: { addListener(fn) { msgHandler = fn; } } } },
      requestAnimationFrame: timers.requestAnimationFrame,
      cancelAnimationFrame: timers.cancelAnimationFrame,
    };
    sandbox.window = sandbox;
    sandbox.globalThis = sandbox;

    vm.runInNewContext(src, sandbox, { filename: 'page-ruler/content.js' });
    msgHandler({ type: 'ENABLE_RULER', rulerHeight: 40 }, {}, () => {});

    // 100 mousemoves within a single frame -> 1 rAF -> 1 GPU transform write, 0 style.top writes
    for (let y = 100; y < 200; y++) {
      listeners.mousemove({ clientY: y });
    }
    assert.strictEqual(timers.pendingRafs(), 1);
    assert.strictEqual(transformWrites, 0);
    timers.flushRaf();
    assert.strictEqual(topWrites, 0, 'must never mutate style.top during mousemove');
    assert.strictEqual(transformWrites, 1, '100 mousemoves in one frame must coalesce to 1 transform write');
    assert.strictEqual(lastTransform, 'translate3d(0, 179px, 0)');
  });

  console.log(`\n${passed}/4 content-script perf tests passed`);
})().catch((err) => {
  console.error(err);
  process.exit(1);
});
