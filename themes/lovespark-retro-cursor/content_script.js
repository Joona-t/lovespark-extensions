// Animation for the cursor packs, top frame only.
//
// The still cursor is not set here: it is css/<pack>.css, a CSS-only content script
// the service worker registers for every frame (background.js), so frames carry no
// JavaScript. This script only adds the frame loop of an animated pack, and only
// while it can be seen: cursors on, an animated pack, and Animations on (default on,
// off when the system asks for reduced motion; a stored choice always wins).
(() => {
  if (globalThis.__lovesparkCursorScriptLoaded || window !== window.top) {
    return;
  }
  globalThis.__lovesparkCursorScriptLoaded = true;

  const P = globalThis.LOVESPARK_PACKS;
  const K = P.KEYS;
  const STYLE_ID = "lovespark-cursor-frames";

  // Animated cursors ship as short PNG loops (gen_frames.mjs) instead of SMIL SVGs:
  // Chrome keeps an animated SVG cursor's timeline ticking and re-checks every element
  // that uses it, ~30% of a core per visible tab even with the mouse still. The page-wide
  // rules show frame 0; while the mouse moves, tick() puts the next frame number on the
  // hovered element only, so each step restyles one element.
  const FRAME_COUNTS = globalThis.LOVESPARK_CURSOR_FRAMES || {};
  const FRAME_MS = 150; // matches gen_frames.mjs STEP
  const IDLE_MS = 400;
  const FRAME_ATTR = "data-lsc-f";
  // Same lists as gen_css.mjs.
  const POINTER_SEL = 'a, area, button, summary, label[for], [role="button"], [role="link"], input[type="submit"], input[type="button"], .clickable, [onclick], [tabindex]:not([tabindex="-1"])';
  const TEXT_SEL = 'input:not([type="submit"]):not([type="button"]):not([type="reset"]):not([type="checkbox"]):not([type="radio"]), textarea, [contenteditable="true"], [contenteditable=""], [contenteditable="plaintext-only"]';
  const WAIT_SEL = '.loading, [aria-busy="true"]';
  // Never mark text fields, editors or busy elements: their cursors don't animate,
  // and an editor may record attribute changes inside it.
  const SKIP_SEL = `${TEXT_SEL}, ${WAIT_SEL}, [contenteditable] *`;

  const reducedMotion = matchMedia("(prefers-reduced-motion: reduce)");

  function frameCount(pack, kind) {
    return (FRAME_COUNTS[pack] && FRAME_COUNTS[pack][kind]) || 1;
  }

  function isAnimated(pack) {
    return frameCount(pack, "default") > 1 || frameCount(pack, "pointer") > 1;
  }

  // The frame rules repeat the attribute three times: specificity (0,3,0) beats every
  // selector of the still sheet a marked element can match ([tabindex]:not(...) is
  // (0,2,0)), wherever the browser puts injected sheets in the cascade.
  function frameCSS(pack) {
    const isEmoji = pack.endsWith("-emoji");
    const defH = isEmoji ? "16 16" : "5 4";
    const ptrH = isEmoji ? "15 12" : "11 3";
    let css = "";
    for (const [kind, letter, hotspot, fallback] of [["default", "d", defH, "auto"], ["pointer", "p", ptrH, "pointer"]]) {
      for (let i = 0; i < frameCount(pack, kind); i++) {
        const sel = `[${FRAME_ATTR}="${letter}${i}"][${FRAME_ATTR}][${FRAME_ATTR}]`;
        const one = chrome.runtime.getURL(`cursors/${pack}/frames/${kind}-${i}.png`);
        const two = chrome.runtime.getURL(`cursors/${pack}/frames/${kind}-${i}@2x.png`);
        css += `${sel}, ${sel}::before, ${sel}::after {
  cursor: url("${one}") ${hotspot}, ${fallback} !important;
  cursor: image-set(url("${one}") 1x, url("${two}") 2x) ${hotspot}, ${fallback} !important;
}
`;
      }
    }
    return css;
  }

  let live = { pack: P.DEFAULT, running: false };
  let hovered = null;
  let marked = null;
  let tickCount = 0;
  let timer = null;
  let lastMove = 0;

  function unmark() {
    if (marked) {
      marked.removeAttribute(FRAME_ATTR);
      marked = null;
    }
  }

  function stopTimer() {
    clearTimeout(timer);
    timer = null;
  }

  // The frame clock is a timeout that books the next frame only while one is due:
  // the mouse moved in the last IDLE_MS and the tab is visible. It stops by itself
  // otherwise, so nothing is scheduled in a still or hidden tab. 150 ms per frame, as
  // the loops were rendered (requestAnimationFrame would wake the page every display
  // frame, ~9x as often, to change the cursor 6.67 times a second).
  function tick() {
    timer = null;
    if (performance.now() - lastMove > IDLE_MS || document.visibilityState === "hidden") {
      // The hovered element keeps its last frame until the pointer moves on.
      return;
    }
    timer = setTimeout(tick, FRAME_MS);
    if (marked !== hovered) {
      unmark();
    }
    if (!hovered || !hovered.isConnected || hovered.matches(SKIP_SEL)) {
      return;
    }
    tickCount += 1;
    const kind = hovered.matches(POINTER_SEL) ? "pointer" : "default";
    const n = frameCount(live.pack, kind);
    if (n > 1) {
      hovered.setAttribute(FRAME_ATTR, (kind === "pointer" ? "p" : "d") + (tickCount % n));
      marked = hovered;
    }
  }

  function onMove(e) {
    lastMove = performance.now();
    hovered = e.target instanceof Element ? e.target : null;
    if (timer === null) {
      timer = setTimeout(tick, FRAME_MS);
    }
  }

  function readState(s) {
    const enabled = typeof s[K.enabled] === "boolean" ? s[K.enabled] : true;
    const animations = typeof s[K.animations] === "boolean" ? s[K.animations] : !reducedMotion.matches;
    return { enabled, pack: P.sanitize(s[K.pack]), animations };
  }

  // Animation off = no style element, no listener, no timer.
  function apply(state) {
    const run = state.enabled && state.animations && isAnimated(state.pack);
    stopTimer();
    unmark();
    let style = document.getElementById(STYLE_ID);
    if (!run) {
      if (style) style.remove();
      if (live.running) removeEventListener("mousemove", onMove, { capture: true });
      live = { pack: state.pack, running: false };
      return;
    }
    if (!style) {
      style = document.createElement("style");
      style.id = STYLE_ID;
      (document.head || document.documentElement).appendChild(style);
    }
    if (style.dataset.pack !== state.pack) {
      style.dataset.pack = state.pack;
      style.textContent = frameCSS(state.pack);
    }
    if (!live.running) addEventListener("mousemove", onMove, { capture: true, passive: true });
    live = { pack: state.pack, running: true };
  }

  const KEYS = [K.enabled, K.pack, K.animations];

  function reload() {
    chrome.storage.local.get(KEYS, (s) => {
      if (chrome.runtime.lastError) return;
      apply(readState(s));
    });
  }

  // If this page loaded while the service worker was changing the registered sheet,
  // or the registration is missing, the still cursor is wrong: ask for the right one.
  function checkSheet(state) {
    const shown = getComputedStyle(document.documentElement).cursor;
    const ok = state.enabled ? shown.includes(`/cursors/${state.pack}/`) : !shown.includes("/cursors/");
    if (!ok) {
      // Callback form: sendMessage returns a promise only from Chrome 99. It throws at
      // once when this copy was orphaned by an update ("Extension context invalidated").
      try {
        chrome.runtime.sendMessage({ type: "lovespark-cursor-resync" }, () => void chrome.runtime.lastError);
      } catch {
        // orphaned copy: the new one handles the page
      }
    }
  }

  chrome.storage.onChanged.addListener((changes, areaName) => {
    if (areaName !== "local" || !KEYS.some((k) => changes[k])) {
      return;
    }
    reload();
  });

  reducedMotion.addEventListener("change", reload);

  chrome.storage.local.get(KEYS, (s) => {
    if (chrome.runtime.lastError) return;
    const state = readState(s);
    apply(state);
    checkSheet(state);
  });
})();
