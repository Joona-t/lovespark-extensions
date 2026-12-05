# Attribution

LoveSpark AdBlock's expanded blocklist can be generated at build time from community filter lists
via `scripts/build-rules.mjs` (`npm run build:rules`). When you do so, the generated
`rules-*.json` files are **derivative works of those lists** and carry their licenses. This file
satisfies that attribution / share-alike obligation.

## Filter lists (content)

- **EasyList** — © The EasyList authors — https://easylist.to/
- **EasyPrivacy** — © The EasyList authors — https://easylist.to/
- **Fanboy's Annoyance List** — © The EasyList authors — https://easylist.to/

The EasyList authors dual-license these lists under **GPL-3.0-or-later** and **CC BY-SA 3.0
Unported-or-later** and allow use under **either** one (https://easylist.to/pages/licence.html).
The converted rule files in this package are distributed under **CC BY-SA 3.0 Unported**: they credit
"The EasyList authors (https://easylist.to/)", link the licence, say what was changed, and stay
share-alike. The notice that ships inside the package and is linked from the settings page is
[`THIRD-PARTY-NOTICES.txt`](THIRD-PARTY-NOTICES.txt); keep the two files in step. The
hand-curated rules that ship by default (`rules-ads.json`, `rules-tracking.json`,
`rules-annoyances.json`, `rules-youtube.json`) are original LoveSpark work under the project's MIT
license; the generated `rules-easylist.json`, `rules-easyprivacy.json`, and
`rules-fanboy-annoyances.json` (and their `-extra-N` files) carry CC BY-SA 3.0 as above, not MIT.

## Build tooling (code, not shipped)

- **@ghostery/adblocker** — © Ghostery GmbH — https://github.com/ghostery/adblocker
  Licensed under **MPL-2.0**. Used **only at build time** (a `devDependency`) to validate filter
  syntax. It is never bundled into the published extension, so no MPL code ships.

## YouTube page script

`youtube-main.js` is an independent MIT implementation of the well-known "remove the ad fields from the
player response" technique. No code from uBlock Origin, uBO Lite or Adblock Plus (all GPLv3) is used.

## The extension itself

LoveSpark AdBlock's own source code is **MIT** licensed — see [LICENSE](LICENSE).
