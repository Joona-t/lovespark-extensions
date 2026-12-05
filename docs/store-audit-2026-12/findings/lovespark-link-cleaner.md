# LoveSpark Link Cleaner audit (scratch clone) + comparison with privacy/lovespark-utm-stripper, 2026-12

**Summary**
1. A real bug rewrites link targets: relative hrefs are resolved against the origin, not the page base, so `href="next?utm_source=a"` on `/blog/post` becomes `/next` instead of `/blog/next`.
2. DNR rules also strip params from XHR and script requests, with generic names (`si`, `ref`-like, `pp`, `spm`) that can break sites, while the listing says "Does not break any websites".
3. UTM Stripper is the same idea twice; retire it and fold its unique params into Link Cleaner.

Coverage note: content.js, rules.json, popup read; the utm-stripper background.js read at lines 47-88.

## Facts
| Item | Link Cleaner | UTM Stripper |
|---|---|---|
| Version | repo 1.0.5 (store 1.0.0, 9 users) | 1.0.2 (not on store; SHIPPING-CHECKLIST blocker "CWS developer account submission") |
| Size | 2,321,055 B (lib/fonts 1,037,688 B in 51 files) | 1,301,776 B |
| Permissions | declarativeNetRequest, storage; host `<all_urls>` | storage, webNavigation (shows "Read your browsing history"); no hosts |
| Injected per page | content.js 5,951 + polyfill stub 473 = 6,424 B, document_end | none |
| Mechanism | static DNR redirect + content script link rewriting | `webNavigation.onBeforeNavigate` then `chrome.tabs.update` |
| Hosts contacted | none | none |
| Lib hashes | stale fork: base.css 4dc71abae768 (7,380 B), theme.js 86a819b9c3bd, footer.js 9c0e54b4d995, no tokens.css | match canonical |
| Name / description | "LoveSpark Link Cleaner" (22) / 97 chars | n/a |
| Locales | 54 translated dirs | n/a |
| Params list | 91 params (92 entries incl. one duplicate) | 42 |

## P0
None. The "Does not break any websites" claim in `store-listing.md` and README "Only two permissions" (while `<all_urls>` is also requested) are listing-accuracy issues to fix before the next submission.

## P1
1. **Relative link rewrite bug.** `content.js:105`: `absolute = new URL(href, window.location.origin).href` resolves against the origin, not `document.baseURI`; lines 113-121 then rewrite href as `cleaned.pathname + cleaned.search + cleaned.hash`. Verified in node: `new URL('next?utm_source=a','http://x.com/blog/post').href` = `http://x.com/blog/next?utm_source=a`, but against the origin it gives `http://x.com/next?utm_source=a`. So links to sibling pages break; `?utm_source=a&page=2` becomes `/?page=2`. Fix: resolve with `document.baseURI`, and only replace the search string in the original attribute (leave path untouched).
2. `content.js:89`: `history.replaceState(null, '', result.url)` wipes `history.state` for SPAs. Fix: pass `history.state`.
3. **DNR over-reach.** `rules.json`: 2 redirect rules with identical 91-param lists; rule 1 covers main_frame and sub_frame, rule 2 xmlhttprequest and script, both priority 1, no excludedInitiatorDomains, no allow-list. Stripping from XHR/script risks breakage for generic names: `partner_id`, `campaign_id`, `ad_id`, `si`, `pp`, `cpn`, `scm`, `spm`, `trk`, `icid`, `ictx`, `sharedid`, `ef_id`, `zanpid` (NEEDS-RUN on e.g. login, video and checkout flows). Fix: restrict rule 2 or drop it, add an allow-list rule and a per-site toggle.
4. Observer on `document.body` subtree with no debounce.
5. `browser.runtime.sendMessage` in a sync try/catch (lines 73-82) leaves an unhandled promise rejection.
6. Popup a11y: toggle checkbox has no label (`<label class="toggle-wrap"><input type="checkbox" id="main-toggle" checked>`); theme trigger has no `aria-expanded`; `setInterval(rotateCuteMsg, 3500)` with no reduced-motion check and no aria-live. Popup has its own theme code, loads no `lovespark-base.css`; Sparky alt "Sparky - LoveSpark mascot" is fine.

## P2
- `url.searchParams.delete` + `url.toString()` re-encodes remaining params (e.g. `%20` vs `+`). Fix: filter the raw query string.
- Stats: DNR redirects not counted (needs `declarativeNetRequestFeedback`); daily reset uses UTC.
- `BUGS_AND_ITERATIONS.md` is auto-generated junk; `lib/fonts` mostly unused; stale lib fork must be re-synced from the shared lib.
- Param duplicate in `rules.json` and the `content.js` Set.

## Comparison with privacy/lovespark-utm-stripper
- Same idea twice. Stripper's `background.js:47-88` uses `webNavigation.onBeforeNavigate` then `chrome.tabs.update(details.tabId, {url: cleanUrl})`: the original request may already go out (not a true pre-request strip), and `params.toString()` re-encodes the query. Its `TRACKING_PARAMS` (42) includes risky generics `'ref_'`, `'ref'`, `'si'`, `'feature'` that break GitHub/GitLab `?ref=`. It needs the "browsing history" warning permission. Popup a11y is better (role=dialog, aria-live status, labelled toggle); README is a 1-line stub.
- Recommendation: do not ship the Stripper. Keep Link Cleaner (DNR is the right mechanism), merge any unique params, adopt the Stripper's popup a11y.

## Top 3 upgrades
1. Fix link rewrite (baseURI, search-only) and `replaceState(history.state)`.
2. Narrow DNR: main_frame/sub_frame only, allow-list, per-site toggle; trim generic params; correct listing claims.
3. Re-sync the shared lib, fix popup labels, and retire UTM Stripper.
