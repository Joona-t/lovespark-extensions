// LoveSpark Popup Blocker — content-general.js
// Runs in the ISOLATED world at document_start on all pages, before any page script.
//
// It owns the on/off state for this page and answers the MAIN-world engine
// (content-main.js) through DOM events that the page cannot forge an answer to:
//
//   query:   content-main.js dispatches a cancelable "lovespark-popup-blocker:query"
//            event on window and reads event.defaultPrevented afterwards. This
//            script registered its capturing listener on window first (content
//            scripts run before page scripts), so it runs before any listener a page
//            can add, and it calls preventDefault() while the blocker is on. A page
//            cannot clear a preventDefault() once made, so the worst a page can do is
//            make the answer "on", never switch the blocker off.
//   report:  content-main.js dispatches "lovespark-popup-blocker:blocked" after it
//            blocks a popup. A page can dispatch that event too, so reports are
//            rate-limited here before they reach the background counter.
//
// Before 1.0.4 the state travelled by window.postMessage and lived on
// window.__loveSparkEnabled, so any page could switch the blocker off with one
// postMessage({__ls: 'setEnabled', enabled: false}) and then open its popups.
'use strict';

(function () {
  const QUERY_EVENT = 'lovespark-popup-blocker:query';
  const BLOCKED_EVENT = 'lovespark-popup-blocker:blocked';
  const OFF_ATTR = 'data-lovespark-popup-off'; // hides nothing while set: see content-styles.css

  // Report budget per page: at most REPORT_BURST reports in any REPORT_WINDOW_MS,
  // and REPORT_MAX per page load, so a page cannot inflate the counter or hammer storage.
  const REPORT_WINDOW_MS = 10000;
  const REPORT_BURST = 5;
  const REPORT_MAX = 50;

  let enabled = true; // optimistic default until storage answers; blocking is the safe side
  let reportTimes = [];
  let reportsSent = 0;

  window.addEventListener(QUERY_EVENT, function (event) {
    if (enabled) event.preventDefault();
  }, true);

  window.addEventListener(BLOCKED_EVENT, function () {
    if (!enabled || reportsSent >= REPORT_MAX) return;
    const now = Date.now();
    reportTimes = reportTimes.filter(function (t) { return now - t < REPORT_WINDOW_MS; });
    if (reportTimes.length >= REPORT_BURST) return;
    reportTimes.push(now);
    reportsSent++;
    chrome.runtime.sendMessage({ action: 'popupBlocked' }).catch(function () {});
  }, true);

  function setEnabled(value) {
    enabled = value !== false;
    // The ad-hiding stylesheets are injected unconditionally by the manifest; the
    // attribute switches them off while the blocker is disabled.
    const root = document.documentElement;
    if (root) root.toggleAttribute(OFF_ATTR, !enabled);
  }

  chrome.storage.local.get('isEnabled', function (data) {
    setEnabled(data.isEnabled !== false);
  });

  // Toggle changes from background.js (popup switch).
  chrome.runtime.onMessage.addListener(function (message) {
    if (message && message.action === 'enabledChanged') setEnabled(message.enabled);
  });
})();
