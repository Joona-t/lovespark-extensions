# LoveSpark Notes audit (productivity/lovespark-notes and productivity/lovespark-notes-app), 2026-12

**Summary**
1. The store item is `lovespark-notes` (manifest 1.0.42 = store); `lovespark-notes-app` (1.1.0, new-tab override) is NOT dead, is likely unpublished, and uses the same store name, so one must be renamed or merged.
2. `lovespark-notes` breaks the privacy promise and rules: Google Fonts requests on every open (blocked by its own CSP anyway), Drive sync with a placeholder OAuth client id, and sync code that probably never runs.
3. A real markdown highlighter bug corrupts apostrophes in code blocks.

Coverage note: app.js (80 KB) read in parts (about 150-200, 290-420, 600-700, 1800-1975) plus greps; newtab.js read 36-100 plus greps; notes-core read at import only.

## Facts
| Item | notes (store) | notes-app |
|---|---|---|
| Version | 1.0.42 | 1.1.0 (cws-listing.json says 1.0.1) |
| Surface | popup + options page `app/app.html`, context menu clip, alarms, Drive sync | new-tab override |
| Permissions | storage, unlimitedStorage, alarms, contextMenus, identity; oauth2 scope drive.appdata | storage only |
| Size | 1,153,218 B (fonts 612 KB, index.html 66,010 B, plan.md/research.md shipped) | 3,894,487 B (3,575,538 B cws-shots) |
| Hosts | www.googleapis.com, accounts.google.com, fonts.googleapis.com | none |
| Per-open bytes | popup/app | JS 35,738 + CSS 22,012 + HTML 9,512 |
| Name / description | "LoveSpark Notes" (15) / "A calm, beautiful notes app for neurodivergent coders" + emoji (55 chars) | "LoveSpark Notes" (15) / 100 chars |
| Storage schema | `ls_notes_index` {notes:[]} + `note_<id>` {id,content} | `note_index` [] + `note_<id>` string |
| Polyfill | 473 B no-op stub (`globalThis.browser = globalThis.chrome`) | n/a |
| Missing docs | LICENSE, PRIVACY.md, BUGS_AND_ITERATIONS.md | has README, PRIVACY.md, e2e `tests/e2e.py` |

Relationship: `notes-app/BUGS_AND_ITERATIONS.md` ITER-003 (2026-10-25, Joona) un-archived it as the "active new-tab notes app", with `lovespark-notes` staying "the popup / quick-capture build". Schemas are incompatible, so no data sharing today.

## P0
1. **Remote fonts.** `popup/popup.html:7-8` and `app/app.html:7-8` load `<link rel="preconnect" href="https://fonts.googleapis.com">` and `family=DM+Mono...`. Violates no-remote-fonts rule and the privacy promise. The extension CSP `font-src 'self'` blocks the font files so the default font (DM Mono) never loads: a pure network leak. Fix: bundle DM Mono locally, delete the links.
2. **Privacy claim false and undeclared permissions.** README says "Zero Data Collection / Everything stays local" but `sync-google.js` uploads notes to Google Drive appdata. `contextMenus`, `identity`, oauth2 are not documented (README lists storage, unlimitedStorage, alarms). Fix: opt-in, clearly disclosed, or remove sync.
3. **Placeholder OAuth id.** `oauth2.client_id: "YOUR_CLIENT_ID_HERE.apps.googleusercontent.com"`. NEEDS-RUN: check the store build's manifest for a real id; if placeholder, sign-in cannot work.
4. **Sync likely dead.** `background.js:14`: `const mod = await import('./shared/sync-google.js');` inside try/catch. Dynamic `import()` is disallowed in service workers per the HTML spec (Chrome behaviour for extension workers unverified). NEEDS-RUN: in service worker devtools run `import('./shared/sync-google.js')`. Fix: static `importScripts` or a static import with `"type":"module"`.
5. **Two products, one store name.** Rename one (e.g. "LoveSpark Notes: New Tab") or merge.

## P1
- `background.js:116-117` alarms `version-snapshot` (2 min) and `google-sync` (5 min) created at top level even if never signed in: about 42 service-worker wakes per hour. Create only when needed.
- `shared/storage-chrome.js`: `syncGet/syncSet` call `chrome.storage.local` while comments say "synced across devices"; nothing uses `storage.sync` (so no quota issue, but the claim is misleading). Every save rewrites the whole index.
- `app/app.js:608-628` `scheduleContentSave`: 800 ms debounce then `updateNote` (content + full index), `loadIndex`, DOM updates and `markDirty` writing the full note text to `storage.session`; a 3 s `setInterval` runs the "covenant" timer. Fix: write note only, index lazily.
- `background.js:266-308` context-menu clip does read-modify-write on `ls_notes_index`, can lose updates against an open app (NEEDS-RUN).
- **Markdown bug (reproduced in node):** `shared/markdown.js:174-182` `highlightCode`: input js `const a = 'hi';` yields `<span class="hl-string">&#<span class="hl-number">39</span>;hi&#<span class="hl-number">39</span>;</span>`. The number regex corrupts the `&#39;` entity, so apostrophes show as literal text. Fix: tokenise on raw text, escape afterwards.
- notes-app: no `unlimitedStorage` and no quota handling (no QUOTA string in code); gecko block lacks `data_collection_permissions`.
- A11y (notes): `app.html` has 6 inputs with no aria-label; theme toggle HTML has no aria attributes; `popup.html`/`app.html` do not load shared theme/base/footer libs consistently.

## P2
- `app.js:301,314` interpolate `data-id="${note.id}"` unescaped; imported ids unsanitised (`notes-core.js` about line 437); CSP blocks inline handlers so low risk. `popup/popup.js:125` innerHTML on constants only (safe).
- `index.html` (66 KB standalone web copy), `plan.md`, `research.md` shipped; 612 KB OpenDyslexic/Atkinson fonts shipped; `lib/` mostly unused; 3 reduced-motion blocks in app.css.
- notes-app: cws-shots 3.5 MB must be excluded via `.zipignore`. Good: DOM API only (no innerHTML), 21 aria-labels, radiogroup, aria-modal dialogs, theme menu with radio items and `aria-expanded`.
- Description contains an emoji.

## Top 3 upgrades
1. Remove Google Fonts, bundle fonts, add PRIVACY.md/LICENSE/BUGS file, make Drive sync opt-in (or remove) with a real client id and a working service-worker load.
2. Decide the product line: rename or merge notes and notes-app, with one schema and a migration.
3. Fix `highlightCode`, trim periodic alarms and save churn, label all inputs.
