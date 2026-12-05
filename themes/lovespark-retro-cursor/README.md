# LoveSpark Retro Cursor

A retro-pink cursor pack browser extension (Manifest V3) with a cute LoveSpark aesthetic.

## Features
- Toggle cursors ON/OFF from popup
- Popup themes: Seoul Y2K (서울, default), Gingham Sticker (깅엄), Holo Mochi (모찌), Neon Usagi (네온), Bubblegum
- 17 cursor packs:
  - 14 animated Y2K Korean packs: 9 Emoji + 5 Pointer (Cyworld Dotti, Bubble Boba, Phone Charm, Heart Locket, Cyber Butterfly):
    - **Emoji** subcategory — symmetric kawaii icon as the cursor
    - **Pointer** subcategory — traditional arrow with theme decoration
    - Themes: Honey Bunny (꿀토끼), Cyworld Dotti (싸이월드), Coquette Ribbon (리본), Strawberry Milk (딸기우유), Glossy Pearl, Bubble Boba (버블티), Phone Charm (폰꽂이), Heart Locket (하트 로켓), Cyber Butterfly (나비)
  - 3 static Classic packs: Retro Pink, Sakura Peach, Starlight Purple
- **Animations** switch: off shows each cursor's first frame and runs nothing on pages. It starts off when the system asks for reduced motion; your own choice always wins
- Lightweight: the still cursor is a CSS-only content script (no JavaScript in any frame, so iframes cost nothing extra); one small script in each tab's top frame steps pre-rendered PNG frames on the hovered element, only while the mouse moves and only when Animations is on (no DOM crawling, no mutation observers, no CPU when the mouse is still)
- Settings stored locally in `chrome.storage.local` (nothing leaves the browser)
- Live updates open tabs after toggle/pack changes, including tabs open across an extension update

## Where the cursor shows
Custom cursors are applied by CSS injected into web pages, so they appear on every
regular `http(s)://` page, including iframes (in iframes the cursor is shown still, without animation) (and on local `file://` pages if you enable
"Allow access to file URLs" on `chrome://extensions`). No extension can script Chrome's
own pages, so the cursor stays default on the **New Tab page**, `chrome://` pages, the
Chrome Web Store, the built-in PDF viewer and other extensions' pages. Tabs that were
already open get the cursor automatically on install (v1.1.38+).

If cursors show on only *some* sites, check the extension's site access: Chrome →
`chrome://extensions` → Details → "Site access" → **On all sites**. Firefox → Add-ons →
the extension → Permissions → allow access for all sites.

## Regenerating cursors
- Y2K SVG packs: `python3 gen_cursors.py` (or `--only honey-bunny`); one file per pack in
  `packs/`, shared drawing helpers in `cursor_lib.py`.
- Then the animation frames the extension actually uses: `node gen_frames.mjs` (or name packs).
  Needs Playwright's Chrome for Testing (`npx playwright install chromium` at the monorepo root).
  Writes `cursors/<pack>/frames/*.png` and `cursor_frames.js`.
- Then the page stylesheets: `node gen_css.mjs` writes `css/<pack>.css` and `css/off.css` from
  `packs.js` (`--check` exits 1 if they are out of date or point at a missing image).
- Review at native size on white / pink / dark: `python3 render_pack.py [pack-id ...] --out sheet.png`
  (headless Chrome). Judge the small 32px rows, not the big tiles.

## Install Locally (Chrome / Edge)
1. Open `chrome://extensions` (or `edge://extensions`)
2. Enable Developer mode
3. Click **Load unpacked**
4. Select this folder

## Packaging
Zip this folder with `manifest.json` at the zip root for store submission.

## Firefox Notes
For AMO upload/signing, add `browser_specific_settings.gecko` in `manifest.json`.
