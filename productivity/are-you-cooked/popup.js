'use strict';

const TIERS = [
  { max:  4, verdict: "you're fine bestie \u{1F338}",                     state: 'fine',   panic: 0 },
  { max:  9, verdict: "getting spicy in here \u{1F336}\u{FE0F}",          state: 'spicy',  panic: 1 },
  { max: 14, verdict: "bestie... this is a lot \u{1F440}",                state: 'spicy',  panic: 2 },
  { max: 19, verdict: "ok we need to talk \u{1F928}",                     state: 'cooked', panic: 3 },
  { max: 24, verdict: "you're getting cooked bestie \u{1F525}",           state: 'cooked', panic: 4 },
  { max: 29, verdict: "BESTIE. PUT THE TABS DOWN. \u{1F480}",             state: 'cooked', panic: 5 },
  { max: Infinity, verdict: "call 911. this is not a drill \u{1F480}\u{1F525}", state: '911', panic: 6 },
];

(async () => {
// Theme dropdown: the shared LoveSpark menu button (lib/lovespark-theme.js).
// Installs from before 2.1 stored a darkMode boolean instead of a theme name.
{
  const { theme, darkMode } = await chrome.storage.local.get(['theme', 'darkMode']);
  if (!theme && darkMode) await chrome.storage.local.set({ theme: 'dark' });
  LoveSparkTheme.init();
}

  // Tab count
  let tabs;
  try { tabs = await chrome.tabs.query({ windowType: 'normal' }); } catch (err) {
    console.warn('[AYC] tab count', err);
    document.getElementById('verdict').textContent = "couldn't count your tabs right now";
    return;
  }
  const count = tabs.length;

  document.getElementById('tabCount').textContent = count;

  const tier = TIERS.find(t => count <= t.max);

  document.getElementById('verdict').textContent = tier.verdict;
  document.body.classList.add(`state-${tier.state}`);

  const mascot = document.getElementById('mascot');
  mascot.className = `mascot panic-${tier.panic}`;

  // Stats strip — peak today (Tier 2.1) + mindful saves all-time (Tier 2.2)
  const today = LoveSparkDay.todayKey(); // local day, as the service worker keeps it
  chrome.storage.local.get([
    'worstToday', 'ayc_worstResetDate', 'mindfulHelpTotal',
  ]).then(data => {
    const peak = data.ayc_worstResetDate === today ? (data.worstToday || 0) : 0;
    const peakEl = document.getElementById('worstToday');
    const helpEl = document.getElementById('mindfulHelp');
    if (peakEl) peakEl.textContent = peak;
    if (helpEl) helpEl.textContent = data.mindfulHelpTotal || 0;
  }).catch(err => console.warn('[AYC] stats load', err));
})();

/* ── Author / Ko-fi Footer ── */
document.body.insertAdjacentHTML('beforeend', LoveSparkFooter.render());
