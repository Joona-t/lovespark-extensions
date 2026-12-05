# Public Knowledge Unblocker audit (reading/public-knowledge-unblocker), 2026-12

**Summary**
1. It unblocks nothing: it finds legal open-access copies via OpenAlex and shows a panel on 22 publisher hosts; the name "Unblocker" invites circumvention policy review.
2. It sends the DOI of every article viewed to api.openalex.org automatically, while PRIVACY.md says it transmits nothing, and falls back to scanning 5,000 chars of page text.
3. Dead shipped `lib/` and mascot, sub-AA contrast and no live-region.

Coverage note: manifest, content.js, panel.css, docs read; locales spot-checked.

## Facts
| Item | Value |
|---|---|
| Version | 1.0.26 (store name "Aaron - Public Knowledge Unblocker", 10 users) |
| Size | 223,319 B |
| Permissions | `[]`; host_permissions `https://api.openalex.org/*` |
| Content script | 22 match patterns, document_idle, all_frames unset; 26,773 B (content.js 20,534 + panel.css 6,239) |
| Hosts matched | sciencedirect, springer, springerlink, nature, wiley, onlinelibrary.wiley, tandfonline, jstor, ieee, acm, oup, sagepub, cell, thelancet, bmj, nejm, pnas, science.org, journals.uchicago, karger, degruyter, doi.org |
| Hosts contacted | api.openalex.org only (via `fetch` in content script, `content.js:112-124`) |
| Lib hashes | lib/ present but unused (9 files incl. tokens) |
| Name / description | "Aaron - Public Knowledge Unblocker" (34 chars) / 94 chars |
| Locales | 55 directories with identical English strings |
| gecko id | aaron@lovespark.suite |

## What it does
`const OPENALEX_API = 'https://api.openalex.org/works/doi:';` fetch with `Accept: application/json`; result links open pdf/landing URLs from the API. Triggered automatically on page load, no click.

## P0 (policy)
1. **Privacy disclosure mismatch.** `PRIVACY.md` says it "does not collect, store, or transmit any personal data. Period." while the DOI of each article viewed goes to OpenAlex (a browsing signal). Must be disclosed in the CWS privacy form. It also says it "requests one permission" while 22 content-script hosts grant host access; README claims "zero permissions beyond host_permissions". Fix: rewrite PRIVACY.md and form honestly; consider click-to-lookup instead of automatic.
2. **Naming risk.** "Unblocker" plus the Swartz framing can read as paywall circumvention. Fix: rename (e.g. "Open Access Finder") keeping the tribute in the description.

## P1
- `content.js:90-96` falls back to `document.body.innerText.substring(0,5000)` (own comment "EXPENSIVE") on every page of the 22 hosts lacking a DOI; can pick a cited DOI from search or reference pages (wrong paper, NEEDS-RUN).
- `content.js:584-594` body-subtree MutationObserver, no debounce, never disconnected, polls `location.href` for SPA navigation. Fix: `navigation` events/`popstate` + `pushState` hook, or throttled observer on title.
- Content-script fetch is subject to page CORS/CSP; a service-worker fetch is more robust (NEEDS-RUN on strict `connect-src` sites).
- Security: `link.href = r.url` and `meta.openAlexUrl` use API strings with no scheme validation (`javascript:` possible). Validate `https:`. sessionStorage cache (`aaron:` prefix) written to publisher origin and parsed without validation.
- A11y: panel `role="complementary"`, no aria-live for loading/result, no Escape, no focus management, 9-10px text; contrast on #0d0d0d: attribution #606060 = 3.09:1, `.aaron-sub`/footer #707070 = 3.92:1 (both fail 4.5:1). Reduced-motion handled. Dark-only panel, no Sparky.

## P2
- Dead `lib/` (9 files) and `mascot.png` (149,896 B) shipped; BUGS_AND_ITERATIONS says lib was removed twice and re-accumulated; `build.sh` does not exclude `lib/`. Add exclusion and a check.
- 55 locale dirs with identical English text: delete or translate.

## Top 3 upgrades
1. Honest privacy copy and a click-to-lookup mode (or disclosed auto lookup); rename.
2. Reliable DOI extraction (meta tags `citation_doi`, no body scan) and URL scheme validation.
3. Accessible panel (live region, Escape, AA contrast) and remove dead files.
