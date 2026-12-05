/* lovespark-theme.js — Shared theme dropdown for LoveSpark extension popups
   Canonical source: Extensions/infrastructure/lovespark-shared-lib/
   Usage in popup.html: <script src="lib/lovespark-theme.js"></script>
   Usage in popup.js:   LoveSparkTheme.init();

   Expected markup (unchanged since v1; the ARIA below is added by init()):
     <div class="theme-dropdown" id="themeDropdown">
       <button class="theme-dropdown-trigger" id="themeToggle">
         <span id="themeLabel">Retro Pink</span> ▾</button>
       <div class="theme-dropdown-menu" id="themeMenu">
         <div class="theme-dropdown-header">Change Theme</div>
         <button class="theme-option" data-theme="retro">Retro Pink</button> ...
       </div>
     </div>

   init() makes it a WAI-ARIA menu button (APG "menu button" pattern):
   - the trigger gets aria-haspopup="menu", aria-controls and aria-expanded, kept
     in sync on every open and close; its accessible name is
     "Change Theme: <current theme>";
   - the menu gets role="menu", the options role="menuitemradio" + aria-checked;
   - Enter/Space or ArrowDown on the trigger opens the menu and focuses the
     current theme (ArrowUp: the last one); ArrowUp/ArrowDown/Home/End move
     between options; Enter/Space selects; Escape closes and returns focus to the
     trigger; Tab or a click outside closes it.
   It stays a dropdown: the trigger never cycles themes. */
'use strict';

const LoveSparkTheme = (() => {
  const THEMES = ['retro', 'dark', 'beige', 'slate'];
  const THEME_NAMES = { retro: 'Retro Pink', dark: 'Dark', beige: 'Beige', slate: 'Slate' };
  const MENU_LABEL = 'Change Theme';

  function apply(theme) {
    THEMES.forEach(t => document.body.classList.remove('theme-' + t));
    document.body.classList.add('theme-' + theme);
    const name = THEME_NAMES[theme] || theme;
    const label = document.getElementById('themeLabel');
    if (label) label.textContent = name;
    const toggle = document.getElementById('themeToggle');
    if (toggle) toggle.setAttribute('aria-label', MENU_LABEL + ': ' + name);
    document.querySelectorAll('.theme-option').forEach(opt => {
      const on = opt.dataset.theme === theme;
      opt.classList.toggle('active', on);
      if (opt.getAttribute('role') === 'menuitemradio') opt.setAttribute('aria-checked', String(on));
    });
  }

  function init() {
    const toggle = document.getElementById('themeToggle');
    const menu = document.getElementById('themeMenu');

    if (toggle && menu && !toggle.dataset.lsMenuReady) {
      toggle.dataset.lsMenuReady = '1';
      const options = () => [...menu.querySelectorAll('.theme-option')];

      if (!menu.id) menu.id = 'themeMenu';
      toggle.setAttribute('aria-haspopup', 'menu');
      toggle.setAttribute('aria-controls', menu.id);
      toggle.setAttribute('aria-expanded', 'false');
      if (!toggle.hasAttribute('aria-label')) toggle.setAttribute('aria-label', MENU_LABEL);
      menu.setAttribute('role', 'menu');
      menu.setAttribute('aria-label', MENU_LABEL);
      menu.querySelectorAll('.theme-dropdown-header').forEach(h => h.setAttribute('aria-hidden', 'true'));
      options().forEach(opt => {
        opt.setAttribute('role', 'menuitemradio');
        opt.setAttribute('tabindex', '-1');
        opt.setAttribute('aria-checked', String(opt.classList.contains('active')));
      });

      const isOpen = () => menu.classList.contains('open');
      const setOpen = (open) => {
        menu.classList.toggle('open', open);
        toggle.setAttribute('aria-expanded', String(open));
      };
      const focusOption = (which) => {
        const opts = options();
        if (!opts.length) return;
        let i = opts.indexOf(document.activeElement);
        if (which === 'first') i = 0;
        else if (which === 'last') i = opts.length - 1;
        else if (which === 'current') i = Math.max(0, opts.findIndex(o => o.classList.contains('active')));
        else if (which === 'next') i = (i + 1) % opts.length;
        else if (which === 'prev') i = (i - 1 + opts.length) % opts.length;
        opts[i].focus();
      };
      const close = (returnFocus) => {
        if (!isOpen()) return;
        setOpen(false);
        if (returnFocus) toggle.focus();
      };

      toggle.addEventListener('click', (e) => {
        e.stopPropagation();
        const open = !isOpen();
        setOpen(open);
        // detail === 0: the click came from Enter or Space, so move focus into the menu
        if (open && e.detail === 0) focusOption('current');
      });

      toggle.addEventListener('keydown', (e) => {
        if (e.key === 'ArrowDown' || e.key === 'ArrowUp') {
          e.preventDefault();
          setOpen(true);
          focusOption(e.key === 'ArrowDown' ? 'current' : 'last');
        }
      });

      menu.addEventListener('keydown', (e) => {
        const keys = { ArrowDown: 'next', ArrowUp: 'prev', Home: 'first', End: 'last' };
        if (keys[e.key]) {
          e.preventDefault();
          focusOption(keys[e.key]);
        } else if (e.key === 'Tab') {
          close(false);
        }
        // Enter and Space reach the option <button> as a native click (below).
      });

      menu.addEventListener('click', (e) => {
        const opt = e.target.closest('.theme-option');
        if (!opt) return;
        const theme = opt.dataset.theme;
        apply(theme);
        chrome.storage.local.set({ theme });
        close(true);
      });

      document.addEventListener('keydown', (e) => {
        if (e.key === 'Escape' && isOpen()) {
          e.preventDefault();
          close(true);
        }
      });

      document.addEventListener('click', () => close(false));
    }

    chrome.storage.local.get(['theme'], ({ theme }) => {
      apply(theme || 'retro');
    });
  }

  return { apply, init, THEMES, THEME_NAMES };
})();

if (typeof globalThis !== 'undefined') globalThis.LoveSparkTheme = LoveSparkTheme;
