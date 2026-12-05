'use strict';

// ── Tracking parameters (mirrors rules.json) ────────────
const TRACKING_PARAMS = new Set([
  // Google Analytics / Ads
  'utm_source', 'utm_medium', 'utm_campaign', 'utm_term', 'utm_content',
  'utm_id', 'utm_source_platform', 'utm_creative_format', 'utm_marketing_tactic',
  'gclid', 'gclsrc', 'dclid', 'gbraid', 'wbraid', '_ga', '_gid', '_gl',

  // Facebook / Meta
  'fbclid', 'fb_action_ids', 'fb_action_types', 'fb_source', 'fb_ref',
  'action_object_map', 'action_type_map', 'action_ref_map',

  // Microsoft / Bing
  'msclkid',

  // Email marketing
  'mc_eid', 'mc_cid', '_bta_tid', '_bta_c', 'vero_id', 'vero_conv',
  'oly_enc_id', 'oly_anon_id', 'ml_subscriber', 'ml_subscriber_hash',
  '_ke', 'sb_referer_host',

  // Social platforms
  'twclid', 'li_fat_id', 'igshid', 's_cid', 'tt_medium', 'tt_content',
  'pin_unauth',

  // Analytics / attribution
  '_hsenc', '_hsmi', '__hssc', '__hstc', '__hsfp', 'hubspotutk',
  'mkt_tok', 'trk', 'wickedid', 'si', 'icid', 'ictx', '__s',
  '_openstat', 'yclid', 'ymclid',

  // Misc / catch-all
  'spm', 'share_source_id', 'vn_source', '_kx', 'scm',
  'irclickid', 'irgwc', 'partner_id', 'campaign_id', 'ad_id',
  'rb_clickid', 'cjevent', 'cjdata', 'zanpid', 'epik', 'pp', 'cpn',
  'sharedid', 'redirect_log_mongo_id', 'redirect_mongo_id',
  'mkwid', 'pcrid', 'ef_id', 's_kwcid', 'dm_i',
  'pk_campaign', 'pk_kwd', 'pk_source', 'pk_medium', 'pk_content',
]);

// ── State ────────────────────────────────────────────────
let isEnabled = true;
let observer = null;
let pendingCount = 0;
let batchTimer = null;

// ── Core: clean a URL string ─────────────────────────────
function cleanURL(href) {
  let url;
  try { url = new URL(href); } catch (_) { return null; }

  // Only clean http/https
  if (url.protocol !== 'http:' && url.protocol !== 'https:') return null;

  if (!url.search) return null;

  // Filter the raw query string so the parameters that stay keep their exact
  // bytes (URLSearchParams would re-encode `%20` as `+` and `/` as `%2F`).
  let count = 0;
  const kept = url.search.slice(1).split('&').filter((part) => {
    const rawKey = part.split('=', 1)[0];
    let key = rawKey;
    try { key = decodeURIComponent(rawKey.replace(/\+/g, ' ')); } catch (_) {}
    if (TRACKING_PARAMS.has(key.toLowerCase())) {
      count++;
      return false;
    }
    return true;
  });

  if (count === 0) return null;
  url.search = kept.length ? '?' + kept.join('&') : '';
  return { url: url.toString(), count };
}

// ── Report stripped count to background ──────────────────
function reportStripped(n) {
  pendingCount += n;
  clearTimeout(batchTimer);
  batchTimer = setTimeout(flushReport, 1000);
}

function flushReport() {
  if (pendingCount <= 0) return;
  try {
    // sendMessage returns a promise; it rejects when the background cannot answer
    // (for example right after the extension was updated). The count is best effort.
    browser.runtime.sendMessage({
      type: 'TRACKERS_STRIPPED',
      count: pendingCount,
    }).catch(() => {});
  } catch (_) {}
  pendingCount = 0;
}

// ── Job 1: Clean the URL bar ─────────────────────────────
function cleanCurrentURL() {
  const result = cleanURL(window.location.href);
  if (!result) return;

  // Keep the page's own history state: single-page apps store their routing data there.
  history.replaceState(history.state, '', result.url);
  reportStripped(result.count);
}

// ── Job 2: Clean <a> links on the page ───────────────────
// The marker on a link holds the address it was checked at. A page that reuses one <a>
// and gives it a new address (single-page feeds, carousels) is checked again; until
// 1.0.9 the marker was a plain flag, so the new address kept its tracking parameters.
// If the page puts back the very address that was just cleaned (a script of its own that
// rewrites its links), the link is left alone: fighting over it would never end, and the
// network rule still cleans the navigation.
const lastDirty = new WeakMap();

function cleanLink(a) {
  const href = a.getAttribute('href');
  if (!href) return;
  if (a.dataset.lovesparkCleaned === href) return;
  if (lastDirty.get(a) === href) {
    a.dataset.lovesparkCleaned = href;
    return;
  }

  // Skip non-URL values
  if (href.startsWith('#') || href.startsWith('javascript:') || href.startsWith('mailto:')) return;

  // Build absolute URL for parsing
  let absolute;
  try { absolute = new URL(href, document.baseURI).href; } catch (_) { return; }

  const result = cleanURL(absolute);
  if (!result) {
    a.dataset.lovesparkCleaned = href;
    return;
  }

  // Preserve relative structure if original was relative
  if (!href.startsWith('http://') && !href.startsWith('https://') && !href.startsWith('//')) {
    try {
      const cleaned = new URL(result.url);
      const path = cleaned.pathname + cleaned.search + cleaned.hash;
      a.setAttribute('href', path);
    } catch (_) {
      a.setAttribute('href', result.url);
    }
  } else {
    a.setAttribute('href', result.url);
  }

  lastDirty.set(a, href);
  a.dataset.lovesparkCleaned = a.getAttribute('href');
  reportStripped(result.count);
}

function cleanAllLinks() {
  // Every link, marked or not: an address may have changed while cleaning was switched
  // off. A link already checked at its current address costs one comparison.
  const links = document.querySelectorAll('a[href]');
  for (const a of links) {
    cleanLink(a);
  }
}

// ── MutationObserver for dynamic links ───────────────────
// Added nodes are collected and cleaned together at most every 100 ms, so a page that
// inserts links one at a time (infinite feeds, chat) costs one pass, not one per insert.
// Navigations to a link cleaned late are still cleaned by the network rule.
const OBSERVER_DEBOUNCE_MS = 100;
let pendingNodes = [];
let observerTimer = null;

function flushAddedNodes() {
  observerTimer = null;
  const nodes = pendingNodes;
  pendingNodes = [];
  if (!isEnabled) return;
  for (const node of nodes) {
    if (!node.isConnected) continue;
    // Check the node itself
    if (node.tagName === 'A') cleanLink(node);
    // Check descendants
    const links = node.querySelectorAll?.('a[href]:not([data-lovespark-cleaned])');
    if (links) {
      for (const a of links) cleanLink(a);
    }
  }
}

function processAddedNodes(mutations) {
  for (const m of mutations) {
    // A link whose address changed. Our own rewrite also lands here once; cleanLink
    // sees the marker equal to the address and returns.
    if (m.type === 'attributes') {
      if (m.target.tagName === 'A') pendingNodes.push(m.target);
      continue;
    }
    for (const node of m.addedNodes) {
      if (node.nodeType === Node.ELEMENT_NODE) pendingNodes.push(node);
    }
  }
  if (pendingNodes.length && !observerTimer) {
    observerTimer = setTimeout(flushAddedNodes, OBSERVER_DEBOUNCE_MS);
  }
}

function startObserver() {
  if (observer) return;
  observer = new MutationObserver(processAddedNodes);
  observer.observe(document.body, { childList: true, subtree: true, attributes: true, attributeFilter: ['href'] });
}

function stopObserver() {
  if (!observer) return;
  observer.disconnect();
  observer = null;
  clearTimeout(observerTimer);
  observerTimer = null;
  pendingNodes = [];
}

// ── Settings propagation via storage.onChanged ───────────
browser.storage.onChanged.addListener((changes, area) => {
  if (area !== 'local') return;
  if (changes.isEnabled === undefined) return;

  isEnabled = changes.isEnabled.newValue !== false;

  if (isEnabled) {
    cleanCurrentURL();
    cleanAllLinks();
    startObserver();
  } else {
    stopObserver();
  }
});

// ── Init ─────────────────────────────────────────────────
async function init() {
  try {
    const data = await browser.storage.local.get('isEnabled');
    isEnabled = data.isEnabled !== false;
  } catch (_) {}

  if (!isEnabled) return;

  cleanCurrentURL();
  cleanAllLinks();
  startObserver();
}

init();
