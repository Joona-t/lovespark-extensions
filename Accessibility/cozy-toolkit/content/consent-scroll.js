/* Shared source copied into the three affected candidates. No remote dependencies. */
(function (scope) {
  'use strict';
  const selectors = [
    '#CybotCookiebotDialog', '#onetrust-consent-sdk', '#onetrust-banner-sdk',
    '#qc-cmp2-container', '#didomi-host', '#didomi-consent-popup', '#iubenda-cs-banner',
    '.cc-window', '.cc-banner', '.cmplz-cookiebanner', '#cookiescript_injected',
    '[class*="cookie-banner" i]', '[class*="cookie-notice" i]', '[class*="cookie-dialog" i]',
    '[class*="consent-banner" i]', '[class*="consent-dialog" i]', '[class*="gdpr-banner" i]',
    '[id*="cookie-banner" i]', '[id*="consent-banner" i]',
  ];
  function create(customSelectors = selectors) {
    const query = customSelectors.join(',');
    const patches = new Map();
    let observer = null, frame = 0, active = false;
    const visible = (el) => getComputedStyle(el).display !== 'none' &&
      getComputedStyle(el).visibility !== 'hidden' && el.getClientRects().length > 0;
    function restore() {
      for (const [el, properties] of patches) {
        for (const [property, prior] of properties) {
          // A later site change belongs to the site; do not overwrite it.
          if (el.style.getPropertyValue(property) !== prior.applied ||
              el.style.getPropertyPriority(property) !== 'important') continue;
          if (prior.value) el.style.setProperty(property, prior.value, prior.priority);
          else el.style.removeProperty(property);
        }
      }
      patches.clear();
    }
    function set(el, property, value) {
      if (!patches.has(el)) patches.set(el, new Map());
      const saved = patches.get(el);
      if (!saved.has(property)) saved.set(property, {
        value: el.style.getPropertyValue(property), priority: el.style.getPropertyPriority(property), applied: value,
      });
      if (el.style.getPropertyValue(property) !== value || el.style.getPropertyPriority(property) !== 'important') {
        el.style.setProperty(property, value, 'important');
      }
    }
    function refresh() {
      frame = 0;
      if (!active || !document.body) return;
      const hiddenConsent = [...document.querySelectorAll(query)].some(el =>
        !['HTML', 'BODY', 'MAIN'].includes(el.tagName) && getComputedStyle(el).display === 'none');
      const otherDialog = [...document.querySelectorAll('dialog[open], [role="dialog"], [aria-modal="true"]')]
        .some(el => visible(el));
      if (!hiddenConsent || otherDialog) { restore(); return; }
      for (const root of [document.documentElement, document.body]) {
        const style = getComputedStyle(root);
        if (['hidden', 'clip'].includes(style.overflowY)) set(root, 'overflow-y', 'auto');
        if (style.position === 'fixed') {
          const offset = -parseFloat(style.top);
          set(root, 'position', 'static');
          if (Number.isFinite(offset) && offset > 0) scope.scrollTo(0, offset);
        }
      }
    }
    function schedule() { if (!frame) frame = requestAnimationFrame(refresh); }
    return {
      start() {
        if (active) { schedule(); return; }
        active = true;
        observer = new MutationObserver(schedule);
        observer.observe(document.documentElement, { childList: true, subtree: true,
          attributes: true, attributeFilter: ['class', 'style', 'open', 'aria-modal'] });
        refresh();
      },
      stop() {
        active = false; observer?.disconnect(); observer = null;
        if (frame) cancelAnimationFrame(frame);
        frame = 0; restore();
      },
      refresh: schedule,
    };
  }
  scope.LoveSparkConsentScroll = { create, selectors };
})(globalThis);
