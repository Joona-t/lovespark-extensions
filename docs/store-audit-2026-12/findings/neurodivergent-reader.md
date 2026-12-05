# Neurodivergent Reader audit (neurodivergent/neurodivergent-reader), 2026-12

**Summary**
1. The extension never applies settings on page load: no `content_scripts`, injection only after a popup save, yet the store listing and `tabs` justification say it re-applies automatically (P0 policy and function).
2. It is a stripped copy of Cozy with the same bugs (j/k, Escape, Shift+Arrow, `!important` font-size on everything).
3. Merge into Cozy.

Coverage note: manifest, service worker, popup/settings JS, agents read; CSS and docs skimmed.

## Facts
| Item | Value |
|---|---|
| Version (repo / store) | 1.0.34 / 1.0.8 |
| Size | 2,336,952 B (fonts 1,174,128 B in 36 files; lib/fonts 291,020 B) |
| Permissions | activeTab, scripting, storage, tabs; no host permissions |
| content_scripts | none |
| WAR | fonts, styles, use_dynamic_url false |
| Injected | JS 54,691 B (incl. 10,113 B polyfill) + CSS 4,459 B via insertCSS |
| Hosts contacted | none |
| Lib hashes | match canonical |
| Name | "Neurodivergent Reader by LoveSpark" (34 chars); description 124 chars |
| Storage | `storage.local` (docs say `storage.sync`) |

## P0
1. **Does not auto-apply.** Injection happens only via popup `ensureInjected` after a settings save, handled by `service-worker.js` `INJECT_TAB`; no `tabs.onUpdated`; `popup.js init()` does not inject. `docs/DECISIONS.md` admits "Content scripts don't auto-inject on page load. The user must click the extension icon to activate it on each tab." Yet `CWS-LISTING.md:43` justifies `tabs` as "re-apply automatically as the user reads across pages" and `CWS-LISTING.md:83` says "reload the page. The setting re-applies automatically". Both false. Fix: either add a registered content script / `tabs.onUpdated` injection for enabled sites, or fix listing and drop `tabs`.

## P1
- Same agent bugs as Cozy: `FocusAgent` Escape and j/k handlers (about lines 202-237, no modifier check), Ruler Shift+Arrow with no editable exemption, font-size/weight `!important` on all elements.
- Settings page has no theme code and `settings.html` does not load the theme; chosen theme is ignored there.
- `popup.html` loads unused lib scripts.
- Docs/README say `storage.sync`, code uses `storage.local` (misleading).

## P2
- `docs/cws-listing.json` stale (version 1.0.13).
- 7/7 range inputs labelled (good). Popup theme dropdown is proper (arrow keys, Escape, aria-expanded) and the best in the fleet; its HTML uses `role="listbox"` with `role="option"` buttons; reuse it as the shared version.
- `lib/fonts` shipped though mostly unused; `fonts/OFL.txt` present (good).

## Top 3 upgrades
1. Fold into Cozy (superset) and retire this listing, redirecting its 14 users.
2. If kept: auto-apply on page load or correct the listing.
3. Promote its popup theme dropdown to the shared lib.
