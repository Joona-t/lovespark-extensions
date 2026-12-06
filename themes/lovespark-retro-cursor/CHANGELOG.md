# Changelog

All notable changes to LoveSpark Retro Cursor Pack.

## [1.1.46] - 2026-12-06
- The three still Classic packs (Retro Pink, Sakura Peach, Starlight Purple) are
  removed; the 14 animated Korean packs stay. If you had a Classic pack, it moves to
  the nearest Korean one: Retro Pink to Strawberry Milk, Sakura Peach to Coquette
  Ribbon, Starlight Purple to Cyber Butterfly. Never to a random default.

## [1.1.45] - 2026-12-05
- The three Classic packs (Retro Pink, Sakura Peach, Starlight Purple) are back, as
  still cursors, in their own "Classic" group. Retro Pink was the default until 1.1.41:
  if you had it (or any pack that still exists), your cursor no longer changes on update.
  17 packs in all.
- New **Animations** switch. Off shows each cursor's first frame and runs no animation
  on pages (and stops the moving previews in the popup). It starts off if your system
  asks for reduced motion; your own choice always wins.
- Lighter on pages with many iframes: the still cursor is now a CSS-only content script,
  so frames carry no extension JavaScript (about 0.22 MB of memory saved per frame).
  Animation runs in each tab's main page only; inside iframes the cursor stays still.

## [1.1.44] - 2026-11-01
- Trimmed to 14 packs: all 9 Emoji packs plus the Cyworld Dotti, Bubble Boba, Phone
  Charm, Heart Locket and Cyber Butterfly Pointer packs. Cyworld Dotti (Pointer) is
  the new default. If you used a removed Pointer pack, you get the Emoji version of
  the same theme.
- Download 3.1 MB → 2.7 MB.

## [1.1.43] - 2026-11-01
- **Animated cursors that stay light.** The wiggle now comes from small pre-rendered
  frames that step only while the mouse moves, and only on the element under it.
  With the mouse still, CPU use is back to the same as with cursors off (was about
  30% of a core per visible tab); while moving it is 7x lower on a 2,000-element
  page and 6x lower on a 20,000-element page.
- New `gen_frames.mjs` renders the frames from the source SVGs (run after
  `gen_cursors.py`). The download is about 1.6 MB larger.

## [1.1.42] - 2026-11-01
- **Fix: picking a cursor now switches immediately in tabs that were open when the
  extension updated.** The update-time re-injection lacked `host_permissions` and
  failed silently, so those tabs needed a refresh. Same site access as before; no
  new permission prompt.
- Removed popup themes Retro Pink, Dark, Beige and Slate. Seoul Y2K, Gingham
  Sticker, Holo Mochi, Neon Usagi and Bubblegum remain.
- Removed the three OG PNG cursor packs; the 18 Y2K Korean packs remain. The default
  is Honey Bunny (Pointer), and a saved OG pack moves to it.
- Lighter: mascot image 150 KB → 24 KB, unused cursor images and script removed,
  cursor applied at page start.

## [1.1.41] - 2026-10-25
- **Seoul Y2K 서울 is now the default popup theme** (a saved choice still wins) and
  sits first in Change Theme; the popup starts in it, so there is no flash.
- Three new kawaii themes, all CSS with bundled fonts:
  - **Gingham Sticker 깅엄**: pink gingham ground, paper card with an ink outline
    and white die-cut ring, hard pink offset shadows, rows tilted ±0.6° like
    stickers, striped toggle, heart / bow / sparkle stickers on the card corners.
  - **Holo Mochi 모찌**: slowly drifting pastel mesh gradient behind thick frosted
    glass, an iridescent ring that rotates around the selected pack, rainbow toggle,
    twinkling sparkles. Lexend type.
  - **Neon Usagi 네온**: violet night with a star field, magenta bloom on edges
    (never on small text), glowing toggle, neon bunny ears on the card.
- Switching themes crossfades (View Transitions); every animation stops under
  "reduce motion".
- Fixes: theme textures (Dark stars, Seoul dots) could paint over content (content
  now stacks above them); the menu was too narrow for long names; the trigger's
  hover turned its label pink (failed AA); menu Hangul was 4.17:1 on Slate.

## [1.1.40] - 2026-10-25
- Two new popup themes in Change Theme: **Bubblegum** (the suite's glass-sticker
  pink) and **Seoul Y2K 서울** (Cyworld-era Korean palette taken from this pack's own
  Y2K Korean cursors: sky blue, strawberry milk, butter yellow, lavender pixel
  borders, dotted grid). Same values as the notes app's themes of the same name.
- Contrast fixes found while checking the new themes: the Pointer/Emoji group
  chevron and the active Change Theme item used pink accent as small text (2.3–3.3:1);
  both now use body/muted text colours in every theme.

## [1.1.39] - 2026-10-13
- Y2K packs redesigned for native-size legibility: every arrow, hand, I-beam and
  companion now carries a white halo under a dark outline (shared `arrow()`/`hand()`/
  `ibeam()` helpers in `cursor_lib.py`), the I-beam stem is 2px instead of 1px,
  companions hug the arrow/hand instead of floating in corners, emoji-variant pointer
  cursors got a real pointing-hand cue, and wait cursors show a busy ring even in the
  static (Firefox) frame.
- Hotspots corrected: pointer-variant arrow "5 4" (tip), hand "11 3" (fingertip),
  emoji pointer "15 12" (mini-hand fingertip); OG text/crosshair/not-allowed/wait now
  fill the 32px canvas and use "16 16" instead of a quarter-size shape at "8 8".
- Generator split into `cursor_lib.py` + `packs/<name>.py` (one file per pack) with
  `render_pack.py` for headless-Chrome contact sheets; dev files, screenshots and
  planning docs are excluded from the store zips via `.zipignore` (zip −1.3 MB).
- Popup redesign: live "Try it — hover here" preview strip that applies the selected
  pack's cursors inside the popup; the Pointer pack group now comes before the Emoji
  (charm) group; pack chips are a WAI-ARIA radiogroup with roving tabindex and arrow-key
  navigation; chip/selection styling redesigned on the candy design system.
- OG packs regenerated from `gen_og_cursors.py` (Pillow, 8x supersample + LANCZOS):
  starlight-purple is now actually purple (it shipped orange since 1.0), arrows are
  filled gradient shapes with dark outline + white halo so they no longer vanish on
  white pages, and the link cursor is a pointing hand instead of an arrow with a
  minus-circle badge. Popup OG swatches match the real pack colours.

## [1.1.38] - 2026-10-13
- Fix "cursor doesn't show" right after install: the content script is now injected
  into every already-open http(s)/file tab on install and update, so users no longer
  have to reload each tab. Pages Chrome refuses to script are skipped.
- Cursors now apply inside iframes and about:blank frames (`all_frames` +
  `match_about_blank`), so embedded widgets no longer flash the system cursor.
- Popup states the browser limitation up front: the New Tab page, chrome:// pages
  and the Web Store always keep Chrome's own cursor (no extension can change that).
- Popup detects limited site access ("On click" / "On specific sites" in Chrome, opt-in
  site permissions in Firefox) and tells the user to switch to "On all sites".
- Adds the `scripting` permission only (no new install warning on Chrome; Firefox users
  who have not granted site access keep their per-site prompt).

## [1.1.37] - 2026-07-08
- Owner placement feedback: heart-locket's beating locket heart moved from the
  arrow's top-left to its bottom-left; coquette-ribbon's fluttering bow moved
  from bottom-left to bottom-right, under the drifting pearls.

## [1.1.36] - 2026-07-08
- **"Alive" update**: every Y2K pack now has 2-3 animated companion assets in the
  cyber-butterfly style (SMIL — animates while the cursor moves in Chrome; perfect
  static rest pose in Firefox). Hopping bunnies + bobbing carrot (honey-bunny),
  twinkle-pop sparkles + beating chrome heart (cyworld-dotti), fluttering bow tails +
  drifting pearls (coquette-ribbon), wiggling strawberries + dripping milk droplet
  (strawberry-milk), shimmer-pulsing pearls (glossy-pearl), rising boba bubbles
  (bubble-boba), swinging star charm (phone-charm), beating locket + floating hearts
  (heart-locket), and butterflies on the hand cursor (cyber-butterfly parity).
- Companions added to arrow, hand, and emoji default cursors; I-beam and wait cursors
  unchanged. OG PNG packs (retro-pink, sakura-peach, starlight-purple) intentionally
  untouched.
- cyworld-dotti's old 1.7s sparkle superseded by the new twinkle+pop set,
  dark-outlined (#5A2A4A) so sparkles read on light pages.

## [1.1.35] - 2026-06-28
- **Fix**: selecting a different cursor now applies instantly on all open tabs instead of only after a page refresh. The live-apply `storage.onChanged` listener was guarding on the wrong storage area (`sync`) while all writes go to `local`.
- Simplified the settings path: the popup writes directly to `storage.local` (removed the dead popup→background message relay), and the popup's selected-pack tracking no longer races against initial load.

## [1.1.34] - 2026-06-28
- **Store title**: renamed to "Aesthetic Pink Retro Cursor Pack by LoveSpark" (45 chars) — adds the high-intent "aesthetic" search keyword while keeping the brand at the tail. Updated `extName` across all 55 locales, `action.default_title`, and the popup tab title.

## [1.1.33] - 2026-07-09
- Fix: `storage.onChanged` listener in `content_script.js` guarded on `"sync"` while every write uses `chrome.storage.local` — live cursor-pack/enabled updates never fired on open tabs (KI-039). Guard flipped to `"local"`.
- Remove duplicate `lib/lovespark-tokens.css` `<link>` from `popup.html` (`lovespark-base.css` already `@import`s it; cascade-neutral).
- Refresh `lib/lovespark-tokens.css` to canonical shared-lib build (KI-002/003/004 contrast fixes for slate/beige themes).

## [1.1.32] - 2026-05-05
- **Y2K Korean Collection**: replaced 7 New Collection SVG packs with 9 Y2K Korean themed packs in dual variants (Emoji + Pointer subcategories) — 18 new pack registrations, 21 packs total.
- New packs: Honey Bunny (꿀토끼), Cyworld Dotti (싸이월드), Coquette Ribbon (리본), Strawberry Milk (딸기우유), Glossy Pearl, Bubble Boba (버블티), Phone Charm (폰꽂이), Heart Locket (하트 로켓), Cyber Butterfly (나비).
- Removed: Moonlight Rose, Candy Floss, Cyber Cherry, Mint Blossom, Golden Hour, Holographic, Obsidian Heart (off-brand palette and flat icon style).
- Popup nav restructured into OG / Y2K Korean → Emoji + Pointer collapsible groups using native `<details>` for keyboard accessibility.
- Storage migration: stale New Collection pack IDs auto-fall-back to retro-pink on upgrade.
- Per-cursor-type hotspot map: Pointer variants use traditional offsets, Emoji variants center on the icon.

## [1.1.20] - 2026-04-09
- Shared lib sync and fleet audit compliance

## [1.1.19] - 2026-04-07
- Swarm audit: bundle fonts locally, add CSP, fix security + performance + reliability

## [1.1.18] - 2026-03-28
- Add bug report button to shared footer

## [1.1.17] - 2026-03-12
- Bump version, add browser-polyfill.min.js

## [1.1.16] - 2026-03-07
- Add MIT license

## [1.1.15] - 2026-03-04
- Fix: replace broken footer with aesthetic LoveSpark footer
- Add author credit and Ko-fi footer

## [1.1.14] - 2026-03-04
- Fix: theme title text visibility on beige and slate themes

## [1.1.13] - 2026-02-26
- Fix theme dropdown: add missing CSS styles for styled dropdown menu

## [1.1.12] - 2026-02-26
- Replace theme cycling button with dropdown menu

## [1.1.11] - 2026-02-24
- Production audit fixes: gecko block, mascot, permissions, storage.local migration

## [1.1.10] - 2026-02-23
- Bump version for i18n localization update
- Add i18n localization support (55 languages)

## [1.1.9] - 2026-02-22
- Add 4-theme system (dark/retro/beige/slate)

## [1.1.8] - 2026-02-21
- Add dark mode toggle (LoveSpark Noir)

## [1.1.7] - 2026-02-21
- Fix excessive permissions — strip to storage-only for CWS resubmission

## [1.1.0] - 2026-02-20
- Add 7 new cursor themes: Moonlight Rose, Candy Floss, Cyber Cherry, Mint Blossom, Golden Hour, Holographic, Obsidian Heart

## [1.0.0] - 2026-02-19
- Initial release: LoveSpark Retro Cursor extension with Retro Pink, Sakura Peach, Starlight Purple
