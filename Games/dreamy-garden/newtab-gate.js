/* newtab-gate.js — Check toggle before loading the game engine.
   Reads chrome.storage.local on page load; if game is disabled,
   shows a "napping" screen instead of injecting the game scripts. */
'use strict';

(async function gate() {
    const forcePlay = new URLSearchParams(location.search).has('play');
    const { gameOnNewTab } = await chrome.storage.local.get('gameOnNewTab');

    if (!forcePlay && gameOnNewTab === false) {
        document.querySelector('.game-root').style.display = 'none';
        const paused = document.getElementById('paused-screen');
        paused.style.display = '';

        document.getElementById('enable-btn').addEventListener('click', async () => {
            await chrome.storage.local.set({ gameOnNewTab: true });
            location.reload();
        });
        return;
    }

    // levels.js and meta.js define what game.js uses: injected in this order, and
    // async = false keeps dynamically inserted scripts executing in order.
    for (const src of ['levels.js', 'meta.js', 'game.js']) {
        const s = document.createElement('script');
        s.src = src;
        s.async = false;
        document.body.appendChild(s);
    }
})();
