'use strict';

(() => {
  if (window.__lsPageRulerInit) return;
  window.__lsPageRulerInit = true;

  let ruler = null;
  let active = false;
  let rulerHeight = 40;
  let rulerOpacity = 0.15;
  let rulerColor = '#e8457c';
  let rafId = 0;
  let pendingY = null;

  function createRuler() {
    if (ruler) return;
    ruler = document.createElement('div');
    ruler.setAttribute('data-ls-page-ruler', '');
    ruler.setAttribute('aria-hidden', 'true');
    ruler.style.cssText = [
      'position: fixed',
      'left: 0',
      'top: 0',
      'width: 100%',
      'height: ' + rulerHeight + 'px',
      'background: ' + rulerColor,
      'opacity: ' + rulerOpacity,
      'z-index: 2147483646',
      'pointer-events: none',
      'transform: translate3d(0, -100px, 0)',
      'will-change: transform',
      'transition: transform 0.05s linear',
      'border-top: 1px solid ' + rulerColor,
      'border-bottom: 1px solid ' + rulerColor
    ].join(';');
    document.documentElement.appendChild(ruler);
  }

  function removeRuler() {
    if (!ruler) return;
    if (ruler.parentNode) {
      ruler.parentNode.removeChild(ruler);
    }
    ruler = null;
  }

  function flushMouseMove() {
    rafId = 0;
    if (!active || !ruler || pendingY === null) return;
    // Position ruler centered on cursor Y via GPU-composited transform
    const top = pendingY - (rulerHeight / 2);
    ruler.style.transform = 'translate3d(0, ' + top + 'px, 0)';
  }

  function handleMouseMove(e) {
    if (!ruler) return;
    pendingY = e.clientY;
    if (rafId) return;
    if (typeof requestAnimationFrame === 'function') {
      rafId = requestAnimationFrame(flushMouseMove);
    } else {
      flushMouseMove();
    }
  }

  function enable(opts) {
    if (opts) {
      if (typeof opts.rulerHeight === 'number') rulerHeight = opts.rulerHeight;
      if (typeof opts.rulerOpacity === 'number') rulerOpacity = opts.rulerOpacity;
      if (typeof opts.rulerColor === 'string') rulerColor = opts.rulerColor;
    }

    if (active) {
      // Just update existing ruler
      updateRulerStyle();
      return;
    }

    active = true;
    createRuler();
    applyMotionPref();
    document.addEventListener('mousemove', handleMouseMove, { passive: true });
  }

  function disable() {
    active = false;
    pendingY = null;
    if (rafId && typeof cancelAnimationFrame === 'function') {
      cancelAnimationFrame(rafId);
      rafId = 0;
    }
    document.removeEventListener('mousemove', handleMouseMove);
    removeRuler();
  }

  function updateRulerStyle() {
    if (!ruler) return;
    ruler.style.height = rulerHeight + 'px';
    ruler.style.opacity = rulerOpacity;
    ruler.style.background = rulerColor;
    ruler.style.borderTopColor = rulerColor;
    ruler.style.borderBottomColor = rulerColor;
  }

  // Respect prefers-reduced-motion
  const motionQuery = window.matchMedia('(prefers-reduced-motion: reduce)');
  function applyMotionPref() {
    if (ruler) {
      ruler.style.transition = motionQuery.matches ? 'none' : 'transform 0.05s linear';
    }
  }
  motionQuery.addEventListener('change', applyMotionPref);

  chrome.runtime.onMessage.addListener((msg, sender, sendResponse) => {
    switch (msg.type) {
      case 'ENABLE_RULER':
        enable(msg);
        sendResponse({ active: true });
        break;
      case 'DISABLE_RULER':
        disable();
        sendResponse({ active: false });
        break;
      case 'UPDATE_RULER':
        if (typeof msg.rulerHeight === 'number') rulerHeight = msg.rulerHeight;
        if (typeof msg.rulerOpacity === 'number') rulerOpacity = msg.rulerOpacity;
        if (typeof msg.rulerColor === 'string') rulerColor = msg.rulerColor;
        updateRulerStyle();
        sendResponse({ ok: true });
        break;
      case 'GET_STATUS':
        sendResponse({ active });
        break;
      default:
        sendResponse({ error: 'Unknown message' });
    }
  });
})();
