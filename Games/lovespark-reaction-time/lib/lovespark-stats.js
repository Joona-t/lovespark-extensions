/* lovespark-stats.js — Shared stats tracking for LoveSpark extensions
   Canonical source: Extensions/infrastructure/lovespark-shared-lib/
   Usage in background.js: importScripts('lib/lovespark-stats.js')
   Usage in popup.html:    <script src="lib/lovespark-stats.js"></script>

   Two globals:
   - LoveSparkStats: todayStr(), checkDailyReset(), createAccumulator().
     todayStr() is the UTC date (kept as it was, for stored keys written by it).
   - LoveSparkDay: the LOCAL calendar day, for "today" counters that should roll
     over at the person's own midnight, not at UTC midnight (02:00 or 03:00 in
     Finland). LoveSparkDay.todayKey() -> 'YYYY-MM-DD' in local time;
     LoveSparkDay.isNewLocalDay(lastKey) -> true when lastKey is not today's key. */
'use strict';

const LoveSparkDay = (() => {
  const pad = (n) => String(n).padStart(2, '0');

  // Local calendar date as YYYY-MM-DD. Pass a Date to get its key instead of now's.
  function todayKey(date) {
    const d = date instanceof Date ? date : new Date();
    return d.getFullYear() + '-' + pad(d.getMonth() + 1) + '-' + pad(d.getDate());
  }

  // True when a stored key is missing or belongs to another local day.
  function isNewLocalDay(lastKey, date) {
    return lastKey !== todayKey(date);
  }

  return { todayKey, isNewLocalDay };
})();

const LoveSparkStats = (() => {
  function todayStr() {
    return new Date().toISOString().slice(0, 10);
  }

  async function checkDailyReset(todayKey, dateKey) {
    dateKey = dateKey || 'lastResetDate';
    const data = await chrome.storage.local.get([dateKey, todayKey]);
    const today = todayStr();
    if (data[dateKey] !== today) {
      await chrome.storage.local.set({ [todayKey]: 0, [dateKey]: today });
      return true;
    }
    return false;
  }

  function createAccumulator(todayKey, totalKey, onFlush) {
    let pending = 0;
    let timer = null;

    async function flush() {
      timer = null;
      const n = pending;
      if (n === 0) return;
      pending = 0;
      const data = await chrome.storage.local.get([todayKey, totalKey]);
      await chrome.storage.local.set({
        [todayKey]: (data[todayKey] || 0) + n,
        [totalKey]: (data[totalKey] || 0) + n,
      });
      if (onFlush) onFlush();
    }

    function bump(n) {
      pending += (n || 1);
      if (!timer) timer = setTimeout(flush, 500);
    }

    return { bump, flush };
  }

  return { todayStr, checkDailyReset, createAccumulator };
})();

if (typeof globalThis !== 'undefined') globalThis.LoveSparkStats = LoveSparkStats;
if (typeof globalThis !== 'undefined') globalThis.LoveSparkDay = LoveSparkDay;
