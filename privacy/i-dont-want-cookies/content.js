'use strict';

// ── Config ────────────────────────────────────────────────────────────────────

// Selectors for MutationObserver — mirrors critical entries from content-styles.css.
// CSS handles document_start visual hiding; this JS handles dynamic injection + stats.
const CONTAINER_SELECTORS = [
  '#CybotCookiebotDialog',
  '#CybotCookiebotDialogBodyUnderlay',
  '#CybotCookiebotBackdrop',
  '#onetrust-consent-sdk',
  '#onetrust-banner-sdk',
  '#onetrust-pc-sdk',
  '.onetrust-pc-dark-filter',
  '#cookie-law-info-bar',
  '#cookie-law-info-again',
  '.cli-modal-backdrop',
  '#qc-cmp2-container',
  '#qc-cmp2-ui',
  '#truste-consent-track',
  '.truste_overlay',
  '.truste_box_overlay',
  '#termly-code-snippet-support',
  '.t-consentPrompt',
  '#iubenda-cs-banner',
  '.iubenda-cs-container',
  '.iubenda-backdrop',
  '.osano-cm-window',
  '.osano-cm-dialog',
  '#cmplz-cookiebanner-container',
  '.cmplz-cookiebanner',
  '#cookiescript_injected',
  '#didomi-host',
  '#didomi-consent-popup',
  '.didomi-overlay',
  '#axeptio_overlay',
  '.klaro',
  'div[id^="sp_message_container"]',
  '.admiral-cmp',
  '#_evidon-banner',
  '#usercentrics-root',
  '#cookiehub-overlay',
  '.ch2-container',
  '#cmpbox',
  '#cmpbox2',
  '#ccc',
  '#BorlabsCookie',
  '#cookiefirst-root',
  '.rcb-backdrop',
  '.cc-window',
  '.cc-banner',
  '#cookie-notice',
  '#gdpr-cookie-compliance',
  '.moove-gdpr-infobar',
  '.termsfeed-com---nb',
  '#hs-banner-parent',
  '#sliding-popup',
  '.eu-cookie-compliance-popup',
  '#ppms_cm_consent_popup',
  '.ppms_cm_popup_overlay',
  '#sirdata-cmp-container',
  '[data-hook="cookie-banner"]',
  '.sqs-cookie-banner-v2',
  '[data-testid="cookie-policy-banner"]',
  '.js-consent-banner',
  '#cookie-consent-banner',
  '#bbccookies',
  '[data-testid="gdpr-consent-notice"]',
  '#consent_blackbar',
  '.cn-privacy-notification-widget',
];

// Selectors for reject/decline buttons — tried in order, first match wins
const REJECT_SELECTORS = [
  // Named CMP reject buttons (highest specificity first)
  '#CybotCookiebotDialogBodyButtonDecline',
  '#CybotCookiebotDialogBodyLevelButtonLevelOptinDeclineAll',
  '.onetrust-reject-all-handler',
  '#onetrust-reject-all-handler',
  '#accept-necessary',
  '.cookie-consent-deny',
  '[data-action="reject"]',
  '[data-action="decline"]',
  '[data-action="deny"]',
  '[data-cookiefirst-action="reject"]',
  '[data-testid*="reject" i]',
  '[data-testid*="decline" i]',
  '.cmplz-deny',
  '#cmplz-btn-deny',
  '.didomi-components-button--secondary',
  '#didomi-notice-disagree-button',
  '.osano-cm-denyAll',
  '.cookiescript_reject',
  '#cookiescript_reject',
  '.ch2-btn-secondary',
  '#ch2-reject',
  '[aria-label*="reject" i]',
  '[aria-label*="decline" i]',
  '[aria-label*="deny" i]',
  '[aria-label*="refuse" i]',
  '[aria-label*="only necessary" i]',
  '[aria-label*="essential only" i]',
];

// Text patterns for reject button text-content matching (JS-only, not CSS)
const REJECT_TEXT = [
  /reject\s*all/i,
  /decline\s*all/i,
  /deny\s*all/i,
  /refuse\s*all/i,
  /no[,\s]+thanks/i,
  /only\s*(strictly\s*)?necessary/i,
  /essential\s*only/i,
  /strictly\s*necessary\s*only/i,
  /accept\s*necessary\s*only/i,
];

// ── State ─────────────────────────────────────────────────────────────────────

let settings = { isEnabled: true, whitelisted: false, autoDecline: false };
let observer = null;
const scrollGuard = LoveSparkConsentScroll.create(LoveSparkCookieSelectors);
const hiddenStyles = new Map();

// One selector string for every consent container, built once. Each group is checked
// on its own first, so a group this browser cannot parse (e.g. :has() in an older
// Firefox) is dropped instead of breaking the whole list. A page mutation then costs
// one matches() and at most one querySelectorAll() per added element instead of two
// calls per selector group.
const CONTAINER_QUERY = [...CONTAINER_SELECTORS, ...LoveSparkCookieSelectors].filter((sel) => {
  try { document.createDocumentFragment().querySelector(sel); return true; } catch (_) { return false; }
}).join(',');

// Reject buttons are searched only inside the consent container that was hidden (or
// its outermost known CMP root), never across the whole page.
const BUTTONS = 'button, [role="button"], a[class*="consent" i], a[class*="cookie" i], input[type="button"], input[type="submit"]';

// Badge update batching (max 1 update/second)
let pendingCount = 0;
let batchTimer = null;

// Auto-decline debounce — wait for CMP to fully render before clicking
let declineTimer = null;

// ── Bootstrap ─────────────────────────────────────────────────────────────────

async function init() {
  try {
    const hostname = location.hostname.replace(/^www\./, '');
    if (!hostname) return;

    // Read the three settings straight from local storage: no service-worker wake-up
    // on every page load.
    const data = await chrome.storage.local.get(['isEnabled', 'whitelistedDomains', 'autoDecline']);
    settings = {
      isEnabled: data.isEnabled !== false,
      whitelisted: (data.whitelistedDomains || []).includes(hostname),
      autoDecline: !!data.autoDecline,
    };
  } catch (err) {
    // Fail open when settings cannot be read: do not hide a dialog on a possibly allowed site.
    console.warn('[cookie-banner-blocker] settings unavailable, not hiding:', err);
    settings = { isEnabled: false, whitelisted: false, autoDecline: false };
  }

  if (!settings.isEnabled || settings.whitelisted) return;

  document.documentElement.setAttribute("data-idwc-active", "");
  scrollGuard.start();

  // Hide anything already in DOM that CSS may have missed
  hideExisting();

  // Watch for dynamic injections
  startObserver();

}

// ── Hiding logic ──────────────────────────────────────────────────────────────

function hideExisting() {
  if (!CONTAINER_QUERY) return;
  const found = [...document.querySelectorAll(CONTAINER_QUERY)].filter(hideEl);
  if (found.length && settings.autoDecline) scheduleDecline(found);
}

function hideEl(el) {
  if (!el || el._idwcDone || ['HTML', 'BODY', 'MAIN'].includes(el.tagName)) return false;
  hiddenStyles.set(el, {value: el.style.getPropertyValue('display'), priority: el.style.getPropertyPriority('display')});
  el._idwcDone = true;
  el.style.setProperty('display', 'none', 'important');
  restoreConsentScrolling();
  scheduleBadgeUpdate(1);
  return true;
}

// Keep scroll recovery paired with the consent elements hidden by this extension.
function restoreConsentScrolling() { scrollGuard.refresh(); }

// ── MutationObserver ──────────────────────────────────────────────────────────

function startObserver() {
  if (!document.body) {
    // body not ready — wait for it
    document.addEventListener('DOMContentLoaded', startObserver, { once: true });
    return;
  }

  observer = new MutationObserver((mutations) => {
    const found = [];
    for (const m of mutations) {
      for (const node of m.addedNodes) {
        if (node.nodeType !== Node.ELEMENT_NODE) continue;
        checkNode(node, found);
      }
    }
    if (found.length) {
      restoreConsentScrolling();
      if (settings.autoDecline) scheduleDecline(found);
    }
  });

  observer.observe(document.body, { childList: true, subtree: true });
}

function checkNode(el, found) {
  if (!CONTAINER_QUERY) return;
  if (el.matches(CONTAINER_QUERY)) {
    if (hideEl(el)) found.push(el);
    return;
  }
  if (!el.firstElementChild) return;
  for (const child of el.querySelectorAll(CONTAINER_QUERY)) {
    if (hideEl(child)) found.push(child);
  }
}

// ── Auto-decline ──────────────────────────────────────────────────────────────

let declineRoots = new Set();

function scheduleDecline(containers) {
  // Debounce: wait 500ms for CMP to fully render before clicking
  for (const el of containers) declineRoots.add(consentRoot(el));
  clearTimeout(declineTimer);
  declineTimer = setTimeout(() => {
    const roots = [...declineRoots];
    declineRoots = new Set();
    attemptDecline(roots);
  }, 500);
}

// The outermost known consent container around el (a CMP often puts its buttons in a
// sibling of the inner element that matched, inside the same SDK root).
function consentRoot(el) {
  let root = el;
  for (let p = el.parentElement; p && p !== document.body && p !== document.documentElement; p = p.parentElement) {
    if (p.matches(CONTAINER_QUERY)) root = p;
  }
  return root;
}

function attemptDecline(roots) {
  for (const root of roots) {
    if (!root.isConnected) continue;

    // 1. Named reject buttons of known CMPs, inside this banner only
    for (const sel of REJECT_SELECTORS) {
      try {
        const btn = root.matches(sel) ? root : root.querySelector(sel);
        if (btn) { btn.click(); return; }
      } catch (err) { console.warn('[cookie-banner-blocker] reject selector failed:', sel, err); }
    }

    // 2. Button text inside this banner only
    for (const btn of root.querySelectorAll(BUTTONS)) {
      const text = (btn.textContent || btn.value || '').trim();
      if (text && REJECT_TEXT.some((pat) => pat.test(text))) { btn.click(); return; }
    }
  }
}

// ── Badge / stats ─────────────────────────────────────────────────────────────

function scheduleBadgeUpdate(n) {
  pendingCount += n;
  clearTimeout(batchTimer);
  batchTimer = setTimeout(flushBadge, 1000);
}

function flushBadge() {
  if (pendingCount <= 0) return;
  const count = pendingCount;
  pendingCount = 0;
  try {
    chrome.runtime.sendMessage({ type: 'HIDDEN', count })
      .catch((err) => console.warn('[cookie-banner-blocker] count not saved:', err));
  } catch (err) {
    // The extension was reloaded or updated under this page; its context is gone.
    console.warn('[cookie-banner-blocker] count not saved:', err);
  }
}

// ── Settings change listener (storage-based, no tabs permission needed) ───────

chrome.storage.onChanged.addListener((changes, area) => {
  if (area !== 'local') return;
  const hostname = location.hostname.replace(/^www\./, '');
  let changed = false;

  if ('isEnabled' in changes) {
    settings.isEnabled = changes.isEnabled.newValue !== false;
    changed = true;
  }
  if ('autoDecline' in changes) {
    settings.autoDecline = !!changes.autoDecline.newValue;
    changed = true;
  }
  if ('whitelistedDomains' in changes) {
    settings.whitelisted = (changes.whitelistedDomains.newValue || []).includes(hostname);
    changed = true;
  }

  if (!changed) return;

  if (!settings.isEnabled || settings.whitelisted) {
    if (observer) { observer.disconnect(); observer = null; }
    document.documentElement.removeAttribute('data-idwc-active');
    scrollGuard.stop();
    clearTimeout(declineTimer);
    for (const [el, prior] of hiddenStyles) {
      if (el.style.getPropertyValue('display') === 'none') {
        if (prior.value) el.style.setProperty('display', prior.value, prior.priority);
        else el.style.removeProperty('display');
      }
      delete el._idwcDone;
    }
    hiddenStyles.clear();
  } else if (!observer) {
    document.documentElement.setAttribute('data-idwc-active', '');
    scrollGuard.start();
    startObserver();
    hideExisting();
    restoreConsentScrolling();
  }
});

// ── Start ─────────────────────────────────────────────────────────────────────

init();
