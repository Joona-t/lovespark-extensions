// LoveSpark Popup Blocker — content-main.js
// Runs in MAIN world at document_start (via manifest), before any page script.
// Multi-factor popup decision engine: gesture budget, target scoring,
// cross-origin heuristic, popunder detection, rate limiting.
//
// Everything lives inside this function's closure: nothing is put on window, so a page
// can neither read nor change the engine's state (before 1.0.4 the on/off flag was
// window.__loveSparkEnabled and 15 `var` names leaked onto window). Whether the
// blocker is on is asked of the isolated content script (content-general.js) at the
// moment of each decision; see isEnabled() below for why a page cannot fake the answer.
'use strict';

(function () {
  // ── Private channel to the isolated world ─────────────────────────────────
  // The DOM functions are captured now, before any page script runs, so a page that
  // later replaces EventTarget.prototype.dispatchEvent, the Event constructor, the
  // defaultPrevented getter or Function.prototype.call cannot change the answer.
  var QUERY_EVENT = 'lovespark-popup-blocker:query';
  var BLOCKED_EVENT = 'lovespark-popup-blocker:blocked';
  var _apply = Reflect.apply;
  var _Event = Event;
  var _CustomEvent = CustomEvent;
  var _dispatch = EventTarget.prototype.dispatchEvent;
  var _defaultPrevented = Object.getOwnPropertyDescriptor(Event.prototype, 'defaultPrevented').get;
  var _win = window;

  // On when the isolated script cancels the query event. Its capturing listener on
  // window was registered before any page script, so it runs first, and a page
  // cannot undo preventDefault(): a page can only force "on", never "off".
  function isEnabled() {
    var ev = new _Event(QUERY_EVENT, { cancelable: true });
    _apply(_dispatch, _win, [ev]);
    return _apply(_defaultPrevented, ev, []);
  }

  function reportBlocked(url) {
    _apply(_dispatch, _win, [new _CustomEvent(BLOCKED_EVENT, { detail: String(url || '') })]);
  }

  // ── Constants ──────────────────────────────────────────────────────────────

  var INTERACTION_WINDOW    = 400;   // ms — tight window, down from 1200
  var POPUPS_PER_GESTURE    = 1;     // max window.open calls per user gesture
  var RAPID_POPUP_WINDOW    = 2000;  // ms — global rate limit window
  var MAX_RAPID_POPUPS      = 2;     // max popups in any RAPID_POPUP_WINDOW
  var POPUNDER_FOCUS_WINDOW = 200;   // ms — detect focus-steal after popup

  // ── Popup allowlist — OAuth, payments, auth flows ─────────────────────────

  var POPUP_ALLOWLIST = [
    // OAuth & SSO providers
    'accounts.google.com', 'login.microsoftonline.com', 'appleid.apple.com',
    'github.com', 'facebook.com', 'twitter.com', 'x.com',
    'auth0.com', 'okta.com', 'duo.com',
    // Payment & banking
    'paypal.com', 'stripe.com', 'square.com', 'venmo.com',
    'wise.com', 'transferwise.com', 'klarna.com', 'adyen.com',
    'chase.com', 'wellsfargo.com', 'bankofamerica.com', 'citi.com',
    'ally.com', 'fidelity.com', 'schwab.com', 'vanguard.com',
    'coinbase.com', 'kraken.com', 'gemini.com', 'binance.com',
    // Productivity & communication
    'discord.com', 'twitch.tv', 'slack.com', 'notion.so', 'linear.app',
    'zoom.us', 'meet.google.com'
  ];

  function isAllowlisted(url) {
    try {
      var domain = new URL(url, location.href).hostname.replace(/^www\./, '');
      return POPUP_ALLOWLIST.some(function (d) {
        return domain === d || domain.endsWith('.' + d);
      });
    } catch (e) { return false; }
  }

  // ── Gesture state ─────────────────────────────────────────────────────────

  var _gesture = {
    timestamp: 0,
    budget: 0,
    targetQuality: 0,
    isTrusted: false
  };

  // ── Click target quality scoring ──────────────────────────────────────────

  var INTERACTIVE_TAGS = {
    A: 1, BUTTON: 1, INPUT: 1, SELECT: 1, TEXTAREA: 1, SUMMARY: 1, LABEL: 1
  };
  var INTERACTIVE_ROLES = {
    button: 1, link: 1, menuitem: 1, tab: 1, option: 1, switch: 1
  };

  function _scoreTarget(el) {
    if (!el || el === document.body || el === document.documentElement) return 0;

    var node = el;
    for (var i = 0; i < 5 && node && node !== document.body; i++) {
      if (node.tagName && INTERACTIVE_TAGS[node.tagName]) return 2;
      var role = node.getAttribute && node.getAttribute('role');
      if (role && INTERACTIVE_ROLES[role]) return 2;
      if (node.tagName === 'DIV' || node.tagName === 'SPAN') {
        if (node.hasAttribute('onclick') || node.hasAttribute('tabindex')) return 1;
      }
      node = node.parentElement;
    }
    return 0;
  }

  // ── Gesture tracking ──────────────────────────────────────────────────────

  ['click', 'submit', 'touchend', 'pointerup'].forEach(function (evt) {
    document.addEventListener(evt, function (e) {
      _gesture.timestamp = Date.now();
      _gesture.budget = POPUPS_PER_GESTURE;
      _gesture.isTrusted = e.isTrusted;
      _gesture.targetQuality = _scoreTarget(e.target);
    }, true);
  });

  document.addEventListener('keydown', function (e) {
    _gesture.timestamp = Date.now();
    _gesture.budget = POPUPS_PER_GESTURE;
    _gesture.isTrusted = e.isTrusted;
    _gesture.targetQuality = 2; // keyboard = intentional
  }, true);

  // ── Rapid-fire rate limiter ───────────────────────────────────────────────

  var _recentPopups = [];

  function _recordPopup() {
    var now = Date.now();
    _recentPopups.push(now);
    while (_recentPopups.length > 0 && now - _recentPopups[0] > RAPID_POPUP_WINDOW) {
      _recentPopups.shift();
    }
  }

  function _isRapidFire() {
    var now = Date.now();
    var count = 0;
    for (var i = _recentPopups.length - 1; i >= 0; i--) {
      if (now - _recentPopups[i] <= RAPID_POPUP_WINDOW) count++;
      else break;
    }
    return count >= MAX_RAPID_POPUPS;
  }

  // ── Cross-origin heuristic ────────────────────────────────────────────────

  function _isSameOriginish(url) {
    try {
      var target = new URL(url, location.href);
      if (target.origin === location.origin) return true;
      var curParts = location.hostname.replace(/^www\./, '').split('.');
      var tgtParts = target.hostname.replace(/^www\./, '').split('.');
      if (curParts.length >= 2 && tgtParts.length >= 2) {
        var curBase = curParts.slice(-2).join('.');
        var tgtBase = tgtParts.slice(-2).join('.');
        if (curBase === tgtBase) return true;
      }
      return false;
    } catch (e) { return false; }
  }

  // ── Decision function ─────────────────────────────────────────────────────

  function _shouldAllow(url) {
    // 1. Allowlisted destinations always pass
    if (url && isAllowlisted(url)) return true;

    // 2. Global rate limit
    if (_isRapidFire()) return false;

    // 3. No recent gesture — block (timer/onload popups)
    if (Date.now() - _gesture.timestamp >= INTERACTION_WINDOW) return false;

    // 4. Gesture budget exhausted — block (2nd popup from same click)
    if (_gesture.budget <= 0) return false;

    // 5. Untrusted event — block (programmatic dispatchEvent)
    if (!_gesture.isTrusted) return false;

    // 6. Target quality + cross-origin analysis
    var sameOrigin = !url || _isSameOriginish(url);
    var quality = _gesture.targetQuality;

    // Interactive element (link, button): allow all
    if (quality === 2) return true;

    // Semi-interactive or non-interactive: allow same-origin only
    return sameOrigin;
  }

  // ── Override window.open ──────────────────────────────────────────────────

  var _originalOpen = window.open.bind(window);
  var _lastPopupTime = 0;
  var _lastPopupUrl = '';

  window.open = function (url, target, features) {
    if (!isEnabled()) return _originalOpen(url, target, features);

    if (_shouldAllow(url)) {
      _gesture.budget--;
      _recordPopup();
      _lastPopupTime = Date.now();
      _lastPopupUrl = url;
      return _originalOpen(url, target, features);
    }

    // Blocked
    reportBlocked(url);
    return null;
  };

  // ── Popunder detection — override window.focus ────────────────────────────

  var _originalFocus = window.focus.bind(window);

  window.focus = function () {
    if (_lastPopupTime > 0 &&
        isEnabled() &&
        (Date.now() - _lastPopupTime) < POPUNDER_FOCUS_WINDOW) {
      _lastPopupTime = 0;
      reportBlocked(_lastPopupUrl);
      return;
    }
    return _originalFocus();
  };

  // ── Programmatic .click() defense ─────────────────────────────────────────

  var _originalClick = HTMLElement.prototype.click;
  HTMLElement.prototype.click = function () {
    if (!isEnabled()) return _apply(_originalClick, this, []);

    if (this.tagName === 'A' && this.target === '_blank') {
      var now = Date.now();
      if (now - _gesture.timestamp >= INTERACTION_WINDOW || !_gesture.isTrusted) {
        reportBlocked(this.href);
        return;
      }
    }
    return _apply(_originalClick, this, []);
  };

  // Block all untrusted click events on target="_blank" anchors
  document.addEventListener('click', function (e) {
    if (e.isTrusted) return;
    var a = e.target && e.target.closest && e.target.closest('a[target="_blank"]');
    if (!a || !isEnabled()) return;
    e.preventDefault();
    e.stopImmediatePropagation();
    reportBlocked(a.href);
  }, true);

})();
