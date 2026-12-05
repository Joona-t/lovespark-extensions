# Audit: privacy/lovespark-reddit-promoted-block (store: "LoveSpark Reddit Ad Blocker", 22 users)

Summary
1. The whole extension is one JS sweep that runs a full set of `querySelectorAll` calls plus a text walk over `span, a` elements on every DOM mutation of Reddit, with no debounce and no CSS fast path; it never tests the added node itself, so promoted posts inserted as the root of a mutation can be missed.
2. Selectors were last touched 2026-04-20 (229 days before this audit) and cannot be checked statically against Reddit's current DOM; there is no on/off switch, no allowlist, and no network-level rules.
3. Easiest wins: move the stable selectors into a `document_start` CSS file, keep a small debounced JS fallback, and add the missing pause switch.

## Facts

| Item | Value |
|---|---|
| Version | `manifest.json:4` `"version": "1.0.30"` (CHANGELOG.md newest entry is 1.0.17; README title is "LoveSpark Reddit Promoted Block") |
| Folder size | 1,308,130 bytes in files; `du` 1.6M; no `.zipignore`; stray `icon128.png` at root plus `icons/` and `screenshots/` |
| Permissions | `storage` only (`manifest.json:11-13`); no `host_permissions`, no background script |
| Content scripts | 1 entry, `matches`: `www.`, `old.`, bare, `sh.`, `new.reddit.com` over https (`:22-36`), `run_at: document_end`, top frame only |
| Bytes injected per Reddit page | 16,272 (`lib/browser-polyfill.min.js` 10,113 + `content.js` 6,159); 0 elsewhere |
| DNR | None |
| Hosts contacted | None (`grep fetch|XMLHttpRequest|WebSocket` finds none). UI links: `lovespark.love`, `ko-fi.com/joonat` on click |
| API style | `browser.*` with the real polyfill (`content.js:61,65`, `popup.js:35,37`); `popup.html:44` loads the polyfill; matches the repo memory note for Anti Brainrot, differs from `chrome.*`-only sibling extensions |
| Storage | `storage.local` keys `hiddenToday`, `hiddenTotal`, `lastResetDate` only |
| Shared-lib shasum (first 12 hex) | `lovespark-base.css` 3c756e4fc8ad; `lovespark-theme.js` a139cc974294; `lovespark-tokens.css` a5246e1b5024 (identical across all five audited extensions) |
| Name (en) | "LoveSpark Reddit Ad Blocker", 27 chars |
| Description (en) | "Hides promoted posts on Reddit. No tracking, no data collection, just clean feeds.", 82 chars |
| Selector dates | `content.js` last commit 2026-04-20; `manifest.json` 2026-07-09 |
| Selector counts | 8 new-Reddit (`content.js:26-35`), 3 old-Reddit (`:37-41`), 4 sidebar (`:43-48`) |
| Theme selector | Dropdown, header "Change Theme" (`popup.html:21-27`), `aria-expanded` wired by `popup.js:5-13`; no `aria-haspopup` |
| Mascot | `popup.html:15` `alt="Sparky — LoveSpark mascot"` |

## P0 (broken or policy risk)

None found by static read. The Reddit selectors that decide whether the extension works at all are marked NEEDS-RUN under P1-3.

## P1 (user-visible or performance)

### P1-1 Every DOM mutation triggers 12 `querySelectorAll` calls and a text walk, undebounced
`content.js:154-164`
```
const observer = new MutationObserver((mutations) => {
  for (const mutation of mutations) {
    ...
    for (const node of mutation.addedNodes) {
      if (node.nodeType !== Node.ELEMENT_NODE) continue;
      sweep(node);
```
`sweep` (`:123-147`) runs, per added element, up to 8 new-Reddit selectors (two use `:has()`, `:33-34`), 4 sidebar selectors, then `hideByPromotedLabel` (`:92-119`) which selects every `span, a, faceplate-tracker, [data-testid*="promoted"]` in the subtree and reads `el.textContent.trim()` on each. Reddit's infinite feed adds many nodes per scroll; on a slow PC this is the main source of jank. The observer is never disconnected or throttled.
Fix: (1) ship the stable selectors as `document_start` CSS (`shreddit-ad-post { display:none !important }`, etc.) so hiding costs no JS; (2) batch added nodes into a `Set` and process them in one `requestIdleCallback`/`setTimeout(…, 150)`; (3) keep the text fallback only for nodes that contain a `faceplate-tracker`/label element and compare `textContent` length first; (4) test the added node itself (`node.matches(...)`) in addition to descendants.
NEEDS-RUN: Performance recording while scrolling 200 posts on a 6x CPU throttle with and without the extension; compare scripting time and long tasks.

### P1-2 The added node itself is never matched
`content.js:128,133,144` call `root.querySelectorAll(sel)`, which only returns descendants of `root`. When Reddit inserts `<shreddit-ad-post>` directly as the added node, `sweep(node)` does not select it; the text fallback only helps when its "Promoted" label is in the light DOM, `root.childElementCount > 3` (`:137`), and the label is a plain `span`/`a` rather than inside a shadow root (`querySelectorAll` does not enter shadow roots).
Fix: add `if (root.matches?.(sel)) hideElement(root)` per selector, or use one combined selector with `matches` + `querySelectorAll`.
NEEDS-RUN: on www.reddit.com scroll the home feed past 5 promoted posts; run in the console `document.querySelectorAll('shreddit-ad-post:not([data-lovespark-hidden])').length` (attribute name from `content.js:81`, `data-lovespark-hidden`) to count missed ones.

### P1-3 Selectors cannot be verified statically and are 229 days old
Reddit selectors in `content.js:26-48` encode DOM guesses; the header comment lists them (`:5-24`) but no test fixture or live check exists in the repo. [unverified: current Reddit markup; `shreddit-ad-post` was the promoted-post element at the time of the last edit]. Old Reddit uses `.promotedlink` on `.thing` [unverified], while the code lists `.sponsored-v2`, `.promoted-v2` and `div.thing.promoted` (`:38-40`). The text fallback matches only the exact English strings `Promoted`/`promoted` (`:99`), so non-English Reddit UI is not covered.
NEEDS-RUN (exact steps): (1) load unpacked in Chrome; (2) open https://www.reddit.com/ logged out and https://old.reddit.com/ logged out; (3) in DevTools run, for each selector in `content.js:26-48`, `document.querySelectorAll(sel).length` before enabling the extension and `document.querySelectorAll('[data-lovespark-hidden]').length` after; (4) look for visible posts whose label reads "Promoted" or "Sponsored" that are not hidden; (5) repeat in a non-English Reddit language.
Fix: add `tests/` fixtures captured from current Reddit pages and a scheduled check (headless browser against a logged-out feed) that fails if zero ad elements match across a week.

### P1-4 Content script runs only at `document_end`, so ads flash before hiding
`manifest.json:35` `"run_at": "document_end"`; the first `sweep(document)` (`content.js:152`) happens after load of the initial DOM, and later ads appear for at least one frame before the observer callback hides them. Fix: CSS at `document_start` (see P1-1).

### P1-5 No enable/disable control and no per-site or per-subreddit allow
`popup.html:30-42` shows only stats and a message; `content.js` has no `isEnabled` check; no background script exists, so there is no badge or toggle. A user who wants to see a promoted post (for example a sponsored post from a subreddit they follow) has no option. Fix: add an `isEnabled` key read in the content script and a toggle in the popup, consistent with the other four extensions.

### P1-6 Stats writes race across tabs and can throw after an extension update
`content.js:55-67`: `browser.storage.local.get(...).then(...)` followed by `set` with no `catch`; two Reddit tabs flushing within the same 3 s window overwrite each other's read-modify-write. After the extension updates, an old content script's `browser.storage` throws "Extension context invalidated" as an unhandled rejection. Pending counts (<3 s) are lost on tab close because there is no `pagehide` flush (`:69-76`). Fix: send counts to a service worker (or use `storage.session` keyed per tab) and add `.catch(() => {})`.

## P2 (cleanup)

- No network blocking: no DNR ruleset for Reddit's ad endpoints; ads are fetched, then hidden. A small static DNR list for known ad hosts would also save bandwidth; compare with uBlock Origin's `reddit.com` cosmetic rules [unverified specifics].
- `popup.html:44-50` loads seven shared scripts; `popup.js` uses only `LoveSparkTheme`, `LoveSparkFooter` and the polyfill. `lovespark-popup.js`, `-stats.js`, `-badge.js`, `-lifecycle.js` are loaded and unused (about 5 KB), and `lovespark-stats.js` carries a UTC date function while `content.js:60` and `popup.js:29` each compute the date again.
- `popup.js:9-13` adds a second MutationObserver only to mirror `aria-expanded`; the shared theme lib does not set it. Put it in the shared lib.
- Matches list omits other Reddit hosts (for example `m.reddit.com`, `np.reddit.com` [unverified]); `https://*.reddit.com/*` is simpler.
- Text fallback may over-hide: any `span`/`a` whose entire text is "Promoted" (a user flair, for example) walks up to 12 ancestors and hides the nearest `article`/`shreddit-post`/`.thing`/`.Post` (`content.js:97-118`) [unverified whether a real flair exists].
- Three version labels disagree: `manifest.json` 1.0.30, `CHANGELOG.md` 1.0.17 latest, README title "Promoted Block" vs store "Ad Blocker".
- Root has `icon128.png` and `generate_icons.py` besides `icons/`; filename scheme `icons/icon16.png` differs from siblings (`icon-16.png`).
- 55 locale files identical to English (same compare as other extensions); `mascot.png` 149,896 bytes shown at 32x32; `lib/fonts` 51 woff2 (1,108 KB) for a two-number popup.
- Counters use UTC dates (`content.js:60`, `popup.js:29`).
- `popup.js:42` picks a random message with no `prefers-reduced-motion` concern; no animation here, fine.

## Security and privacy review
- `innerHTML`/`insertAdjacentHTML` with page data: none. `popup.js:45` inserts only the static footer string. `hideElement` writes `style` and a dataset flag on page elements; it reads page text (`textContent`) but never stores or sends it. No `eval`/`new Function`, no network, no remote code or lists.
- Content script has access to the full Reddit DOM including logged-in pages; it only reads text equal to "Promoted". No exfiltration path exists (no background, no host permissions, storage holds three numbers/strings).

## Top 3 upgrades
1. Move hiding to `document_start` CSS for the stable selectors, and turn the JS into a debounced fallback that also tests the added node itself.
2. Add a live-DOM selector check (fixtures plus a scheduled headless run) and a pause switch/allow control, so selector rot is caught within days rather than months.
3. Trim the package: drop unused shared scripts and fonts, real localisation or no `_locales`, single version/name across README, CHANGELOG, manifest and store.
