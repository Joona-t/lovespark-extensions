# Store API notes: automating extension updates (re-verified 2026-12-05)

Scope: re-verify `CWS-AUTO-PUBLISH-RESEARCH.md` (May 2026) and `CWS-AUTOFILL-RESEARCH.md`, `scripts/cws-upload.py` and `scripts/ls-shipd/` (all in the LoveSpark tools folder) against official documentation as fetched on 2026-12-05. Nothing was executed; the scripts were only read. Quotes are short and verbatim from the fetched page. Anything not confirmed is marked `[unverified]`.

Headline: the Chrome Web Store (CWS) API v2 can upload a package to an existing item and submit it for review with no hand work. It cannot create items, change visibility, or touch listing text, screenshots, category or privacy forms. `scripts/cws-upload.py` has one fatal bug (invalid `publishType` values) and several smaller ones, listed in section (c).

---

## (a) What can be automated / what cannot, per store

### Chrome Web Store (API v2)

| Task | Via API? | Evidence |
|---|---|---|
| Upload new ZIP to an existing item | Yes | `media.upload`, section (b) |
| Submit that revision for review / publish | Yes | `publish` |
| Stage after approval, publish later | Yes (`STAGED_PUBLISH`; the later publish call itself is `[unverified]`) | publish reference, v2 blog |
| Read review status, published vs pending revision, takedown/warning flags | Yes | `fetchStatus` |
| Cancel a pending submission | Yes | `cancelSubmission` |
| Roll back to a previous package, no review | Yes | `rollback` |
| Percentage rollout | Yes, only items with over 10,000 seven-day active users | `setPublishedDeployPercentage` |
| Read installs, uninstalls, users, impressions, page views per item per day | Yes (new since the May research, which did not know it) | `queryMetrics` |
| Read reviews and rating summary | Yes | `fetchReviews`, `getRatingSummary` |
| List all items of a publisher | No method listed | reference lists none |
| Create a new item | No | "The API can not create new items." |
| Change visibility | No | v2 blog: "Changing item visibility through the API is no longer supported" (paraphrase of blog; see (e)) |
| Store listing text, screenshots, promo tiles, category, privacy-practices form | No documented method; set in the Dashboard | see section 3 note |
| Change manifest-derived name and summary | Yes, indirectly: by uploading a package whose manifest changed | see (e) section 3 |
| Appeal a rejection | No API; Dashboard Appeal button | troubleshooting page |

### Firefox (addons.mozilla.org, AMO API v5)

| Task | Via API? |
|---|---|
| Upload XPI | Yes, `POST /api/v5/addons/upload/` (async, poll `GET /api/v5/addons/upload/<uuid>/`) |
| Create new version on existing add-on, with source archive | Yes, `POST /api/v5/addons/addon/{id|slug|guid}/versions/` |
| Create a new add-on with metadata | Yes, `POST /api/v5/addons/addon/` (listed needs license, name, summary, categories) |
| Auth | JWT signed HS256 with API key + secret, `Authorization: JWT <token>`, exp at most 5 minutes after iat |
| Needs human | Generating the API key/secret in the AMO developer account once |

### Microsoft Edge Add-ons (Update REST API v1.1)

| Task | Via API? |
|---|---|
| Upload package to existing draft | Yes |
| Check upload status | Yes |
| Publish the draft submission | Yes |
| Check publish status | Yes |
| Create product or update metadata (description) | No: "There aren't REST API endpoints for: Creating a new product. Updating a product's metadata, such as the description." |
| Auth | `Authorization: ApiKey $ApiKey` plus `X-ClientID: $ClientID` (v1.1) |

---

## (b) Verified CWS v2 endpoint list

Service endpoint `https://chromewebstore.googleapis.com`. Discovery document `https://chromewebstore.googleapis.com/$discovery/rest?version=v2`. `{name}` is `publishers/{publisherId}/items/{itemId}`.

| Method | HTTP | Notes |
|---|---|---|
| upload | `POST /upload/v2/{name}:upload` (body = raw ZIP). A metadata-only `POST /v2/{name}:upload` also exists, body empty | Response `{name, itemId, crxVersion, uploadState}`. `uploadState` enum: `UPLOAD_STATE_UNSPECIFIED`, `SUCCEEDED`, `IN_PROGRESS`, `FAILED`, `NOT_FOUND` (last is only for `lastAsyncUploadState`). If `IN_PROGRESS`, poll `fetchStatus`. Fails if manifest version was not increased. Max package 2 GB. CRX upload needs headers `X-Goog-Upload-Protocol: raw` and `X-Goog-Upload-File-Name`. |
| publish | `POST /v2/{name}:publish` | Body JSON, all optional: `publishType` (`PUBLISH_TYPE_UNSPECIFIED`, `DEFAULT_PUBLISH`, `STAGED_PUBLISH`), `deployInfos[]` (`{deployPercentage}`), `skipReview` (bool, default false; validation error if the item needs review), `blockOnWarnings` (bool, default false). Response `{name, itemId, state, warningInfo}`. |
| fetchStatus | `GET /v2/{name}:fetchStatus` | Fields: `name`, `itemId`, `publicKey`, `publishedItemRevisionStatus`, `submittedItemRevisionStatus`, `lastAsyncUploadState`, `takenDown`, `warned`. Revision status `{state, distributionChannels[{deployPercentage, crxVersion}]}`. |
| cancelSubmission | `POST /v2/{name}:cancelSubmission` | Empty body, empty response. |
| setPublishedDeployPercentage | `POST /v2/{name}:setPublishedDeployPercentage` | Body `{"deployPercentage": int}`; "It must be larger than the existing target percentage."; only items over 10,000 seven-day active users. |
| rollback | `POST /v2/{name}:rollback` | Body `{targetCrxVersion, newVersion, rollbackReason, validateOnly}`; `newVersion` must be higher than current (1.1 -> 1.1.1 or 1.2, not 1.0). Empty response. |
| queryMetrics | `GET /v2/{name}:queryMetrics` | Query params `timeSpec` (firstDate/lastDate year-month-day), `metrics[]`, `dimensions[]` (at most one), `pageSize` (default 100, max 1000), `pageToken`. Metrics: `installs`, `installs-7d`, `uninstalls`, `users`, `users-7d`, `impressions`, `page-views`. Dimensions: os, app-version, country, install-source, install-type, language, enabled, utm-*. Response `metricRows[{date, dimensionValues, metricValues[{metric, value, uniqueUserCount}]}]`, `nextPageToken`. Retention period not stated. |
| fetchReviews | `GET /v2/{name}:fetchReviews` | Reference lists it; request/response shape not fetched `[unverified]`. |
| getRatingSummary | `GET /v2/publishers/*/items/*/ratingSummary` | Same: shape not fetched `[unverified]`. |

`ItemState` enum (from `fetchStatus` / `publish` responses): `ITEM_STATE_UNSPECIFIED`, `PENDING_REVIEW`, `STAGED` ("approved and is ready to be published"), `PUBLISHED`, `PUBLISHED_TO_TESTERS`, `REJECTED`, `CANCELLED`. There is no `IN_REVIEW`.

Scopes: `https://www.googleapis.com/auth/chromewebstore` for `upload`, `publish`, `cancelSubmission`, `rollback`, `setPublishedDeployPercentage`; read-only methods (`fetchStatus`, `fetchReviews`, `getRatingSummary`, `queryMetrics`) also accept `.../chromewebstore.readonly`.

Not found in any page fetched: documented values for the `itemError` field the May research cites, a documented error-code table, a documented quota. `[unverified]` for all three.

V1 status: the v2 blog (15 Oct 2025) says "We plan to support the old API until 15th October 2026". Today is after that date. No page I fetched states the shutdown happened or that v1 returns errors now; the using-api page only says "Prior to October 2025, the Chrome Web Store API (V1) was the latest version of the API." Treat v1 as gone; do not test it. `[unverified]` whether it is actually switched off.

Publisher id: "Your publisher ID is displayed in the Publisher > Settings section" of the Dashboard. Item id: 32 characters, on the Package tab or `chrome://extensions`.

---

## (c) Mismatches in `scripts/cws-upload.py` (and neighbours)

Line numbers are for `scripts/cws-upload.py` (375 lines) unless stated.

| # | Line | Problem | Fix |
|---|---|---|---|
| 1 | 71 | `PUBLISH_TARGETS = {"PUBLIC", "TRUSTED_TESTERS", "STAGED_PUBLISH"}`. Valid `publishType` values are `DEFAULT_PUBLISH` and `STAGED_PUBLISH` (and unspecified). `PUBLIC` and `TRUSTED_TESTERS` are not in the enum. The upstream library removed `TRUSTED_TESTERS` in v6.0.1 ("Remove `TRUSTED_TESTERS` publish type (#118)"). | Set to `{"DEFAULT_PUBLISH", "STAGED_PUBLISH"}`. |
| 2 | 191-194, 311 | Default target `"PUBLIC"` is sent as `{"publishType": "PUBLIC"}`. This is an invalid enum value, so every default `--publish` run is expected to fail with HTTP 400 `[unverified: I did not call the API]`. This is the bug that would have broken the first real run. | Default `DEFAULT_PUBLISH`, or omit the field. |
| 3 | 274-276 | Upload result is read from `uploadState` but never checked. `FAILED` prints as a green tick, and `IN_PROGRESS` goes straight to `publish`. The docs say: "If the response's `uploadState` is `IN_PROGRESS`, poll `fetchStatus` until the upload has finished." | Treat only `SUCCEEDED` as success; on `IN_PROGRESS` poll `fetchStatus.lastAsyncUploadState`; fail on `FAILED`. |
| 4 | 287-289 | `_in_review` searches the whole status JSON for `"IN_REVIEW"` or `"PENDING_REVIEW"`. `IN_REVIEW` is not a real state; the real one is `PENDING_REVIEW`. Matching the whole blob is also fragile. | Test `submittedItemRevisionStatus.state == "PENDING_REVIEW"` only. |
| 5 | 278-283 | After `publish`, the response `state` and `warningInfo` are ignored and success is just HTTP 200. | Read `state` (`PENDING_REVIEW`, `PUBLISHED`, `STAGED`) and log `warningInfo`. Consider `blockOnWarnings: true`. |
| 6 | 191-194 | `publish` cannot send `deployInfos`, `skipReview` or `blockOnWarnings`. Not wrong, but the May research named wrong fields (see below). | Add `blockOnWarnings` at least. |
| 7 | 170-182 | `_api` has no retry for 429 or 5xx and no backoff. | Add 3 tries with backoff for 429/5xx only. |
| 8 | 131-135 | Refresh-token exchange posts JSON. The official doc shows form encoding (`-d "client_secret=...&grant_type=refresh_token&..."`). Google's token endpoint may accept JSON too `[unverified]`. | Send `application/x-www-form-urlencoded`, as documented. |
| 9 | 213-232 | No pre-check that the manifest version is higher than the live version, although the docs say upload fails otherwise. `fetchStatus` returns `crxVersion` per revision, so this can be checked before uploading. | Compare `manifest.version` with `publishedItemRevisionStatus.distributionChannels[].crxVersion` and the submitted revision. |
| 10 | 60-61 | Hard-coded absolute home paths (`ZIPS_DIR`, `EXT_ROOT`) in a file that may go public. | Derive from the repo root or config. |
| 11 | n/a | Missing methods now in the API: `rollback`, `queryMetrics`, `fetchReviews`, `getRatingSummary`. | Add `--rollback` and `--metrics`. |
| 12 | 168-208 | Endpoint URLs, HTTP verbs, the `deployPercentage` body, `Content-Type: application/zip`, the upload URL and the scope all match the reference. No mismatch. | none |

Neighbouring files:

- `scripts/ls-shipd/adapters/cws.py` lines 43-54 `_CWS_STATE_MAP`: contains values that do not exist in the API (`IN_REVIEW`, `READY_TO_REVIEW`, `PUBLISH_IN_PROGRESS`, `TAKEN_DOWN`, `UPLOAD_SUCCESS`, `SUCCESS`) and omits real ones (`STAGED`, `CANCELLED`, `PUBLISHED_TO_TESTERS`). Lines 66-76 `_map_status_blob` matches substrings over the whole JSON in dict order, and `PUBLISHED` is first. A status blob with a live `publishedItemRevisionStatus.state == PUBLISHED` and a pending `submittedItemRevisionStatus.state == PENDING_REVIEW` would be mapped to `PUBLISHED` (my reading of the code; not executed). That would make the daemon report a pending update as done. Fix: read `submittedItemRevisionStatus.state` first, then `publishedItemRevisionStatus.state`, using the real enum.
- `scripts/ls-shipd/README.md` credential table says chrome needs `client_id, client_secret, refresh_token, publisher_id`, but `adapters/cws.py` lines 39 and 121 and `cws-upload.py` prefer the service-account file. Docs and code disagree about the primary route.
- `scripts/ls-shipd/adapters/cws.py` line 36 and line 37 hard-code absolute paths (same public-repo issue).
- `CWS-AUTO-PUBLISH-RESEARCH.md` corrections: (1) publish body field `reviewExemption` is really `skipReview`; (2) `publishedDeployPercentage` in the publish body is really `deployInfos[].deployPercentage`; (3) `publishType: PUBLIC|TRUSTED_TESTERS` is wrong, see above; (4) the "109 extensions" figure: Joona has about 26 on this publisher account; (5) `.readonly` scope is not "for fetchStatus only" any more, it covers four read methods; (6) "Median 24h, p90 3 days" review times have no source (official: "a few days ... up to a few weeks"); (7) "`:upload` while `IN_REVIEW` returns an `IN_REVIEW` error" is unsourced, there is no such enum; (8) it said no metrics API exists implicitly; `queryMetrics` exists now; (9) the V2 blog states the API "can not create new items" but also now exposes `rollback`, which the May research did not list.

---

## (d) One-time setup checklist (service-account route, recommended)

Who: **J** = only Joona in person; **C** = Claude can do it once Joona has granted access.

1. **J**: Confirm 2-Step Verification is on for the Google account that owns the publisher. Docs: "Developers are required to enable 2-step verification for their Google Account to publish or update an existing extension."
2. **J**: In the Developer Dashboard, open Publisher > Settings and read the publisher ID. (C can read it if Joona pastes it.)
3. **J** (browser, signed in): Google Cloud Console, create a project, search "Chrome Web Store API", Enable. No billing step appears in the official instructions. Whether any billing account is needed `[unverified]`: I found no page saying the API is billable; Google's general quota page says free services do not require a billing account.
4. **J**: In the same project create a service account. Docs: "You don't need to add any permissions to the service account at this stage."
5. **J**: Create a JSON key for the service account (Keys tab). Docs warn: "Managing key files introduces security risks if not handled properly."
6. **J**: In the Developer Dashboard, Account section, add the service-account email. Limit: "At this time, you can only add one service account to your publisher." Whether only the publisher owner can do this is not stated `[unverified]`; the owner account does it to be safe.
7. **J**: Hand the key to the machine. Do not paste it into chat. Move the file to an owner-only path, or store in macOS Keychain with `security add-generic-password -s <service> -a <account> -w "$(cat key.json)"`, then delete the downloaded file. `cws-upload.py` reads Keychain service `lovespark-cws-sa` (line 65).
8. **C**: `pip install google-auth`, then run only `--status` (read-only `fetchStatus`) on one item to prove auth works. This also reveals the real `itemError`/state shapes.
9. **J, once per item**: Make sure each item's Store listing and Privacy tabs are complete and that it has been published at least once with the visibility you want. Docs: "If you have manually changed the settings in the Developer Dashboard, you won't be able to publish using the API until you have manually published with the new visibility at least once."
10. **C**: Record the 26 item ids (32 characters) in the registry. None are recorded yet.

Alternative OAuth refresh-token route (more clicks, not recommended): enable API (3), configure OAuth consent screen as External with an app name, support email, developer contact and add yourself as test user, create a Web-application OAuth client with redirect `https://developers.google.com/oauthplayground`, then in the OAuth Playground use your own credentials, add the scope, click Authorize APIs, sign in, "Exchange authorization code for tokens". All of this is **J**. Google's general rule that refresh tokens from an app in "Testing" status expire after 7 days is from the May research and Google OAuth docs; I did not re-fetch that page `[unverified today]`. The service-account route avoids it.

Key storage: Keychain item over a plain file; revoke by deleting the key in Cloud Console and creating a new one (the registered email stays the same unless the service account itself is recreated, per the May research; not re-verified).

Roles: the Dashboard gained member roles on 30 April 2026 ("members can be assigned one of four roles, at no cost"). Which role may add a service account, and whether members' roles affect API calls, was not found `[unverified]`.

---

## (e) Per-source notes (fetched 2026-12-05)

1. **API overview** `https://developer.chrome.com/docs/webstore/api`. "The API does not support creating new items." "The Chrome Web Store API (V2) supports service accounts." "The API is primarily intended for personal use on the developer's own extension." "Unverified status won't block your ability to utilize this API."
2. **Use the Chrome Web Store API** `https://developer.chrome.com/docs/webstore/using-api`. Quotes: "The API can not create new items." "Upload the first version of your extension in the Developer Dashboard and fill out the Store listing and Privacy tabs." "After that, you can upload and publish new versions with the API." Scope split quoted in (b). Workflow: "Increase the version in your manifest and zip your extension files." / "Call `upload`..." / poll `fetchStatus` if `IN_PROGRESS` / "Call `publish` to submit the new version for review." / "Call `fetchStatus`...". "If you have not increased the version field in your extension's manifest file, this will fail." "The maximum package size is 2 GB." `publish`: "The item will be submitted for review and published when the item passes." "Items are always published with the existing visibility settings." `setPublishedDeployPercentage`: "If your item has over 10,000 seven-day active users...". `cancelSubmission`: "cancel an active submission which is under review." Token request must use the "Google developer Account which owns the Chrome Web Store items", which "can be different from the account you created the Google Cloud Console project with."
3. **Service accounts** `https://developer.chrome.com/docs/webstore/service-accounts` and `.md.txt`. Quotes in (d). Fetch tool paraphrased some of the page; the quoted fragments are those it returned as verbatim.
4. **V2 announcement** `https://developer.chrome.com/blog/cws-api-v2`, published 15 Oct 2025. Features: retrieve published and pending revision, cancel submissions, percentage rollout without a new review, service accounts, `STAGED_PUBLISH` ("holds an approved item so you can publish later via the API or the Dashboard", paraphrased by the fetch). "We plan to support the old API until 15th October 2026". Future client libraries (JavaScript, Node.js, Python, Java) promised; not confirmed released `[unverified]`.
5. **REST reference** `https://developer.chrome.com/docs/webstore/api/reference/rest.md.txt` and per-method pages (`.../rest/v2/publishers.items/{publish,fetchStatus,queryMetrics,rollback,cancelSubmission,setPublishedDeployPercentage}`, `.../rest/v2/media/upload`, `.../rest/v2/ItemState`, `.../rest/v2/UploadState`). Source of the tables in (b). Quotes: `skipReview`: "The API will validate if the item qualifies and return a validation error if the item requires review." `STAGED_PUBLISH`: "After approval the submission will be staged and can then be published by the developer." `rollback`: "Rolls back an item's published CRX package to a specified previously published CRX package and publishes it to all users." `queryMetrics`: "Dimensions to slice the metrics by. At most one dimension can be specified." `users-7d`: "Count of 7-day active users of the item." `fetchStatus.takenDown`: "If true, the item has been taken down for a policy violation. Check the developer dashboard for details." `warned`: "...will be taken down if not resolved."
6. **Name and description (question 3).**
   - `https://developer.chrome.com/docs/webstore/prepare`: "This name appears in the Chrome Web Store and the Chrome browser." and "After uploading your item, you won't be able to edit the metadata of your manifest in the developer dashboard." Also "Each new version that you upload to the Chrome Web Store must have a larger version number than the previous version." (This page was fetched twice; the second fetch gave these exact lines.)
   - `https://developer.chrome.com/docs/extensions/reference/manifest/name`: "The `"name"` key (required) is a short, plain text string (maximum of 75 characters)"; displayed in the install dialog, `chrome://extensions` and the Chrome Web Store; "You can specify a locale-specific string".
   - `https://developer.chrome.com/docs/extensions/reference/manifest/description`: "The description should be suitable for both the browser's Extensions page (chrome://extensions) and the Chrome Web Store." "no more than 132 characters"; locale-specific strings allowed.
   - `https://developer.chrome.com/docs/webstore/cws-dashboard-listing`: the Store listing tab holds information "that isn't included in the metadata of the manifest"; detailed description, category, screenshots (up to 5), promo tiles, URLs are Dashboard-only. "Each locale corresponds to one of the _locales/LOCALE_CODE directories included in the extension." Description, screenshots and video may be provided per locale; promo tiles cannot be localized.
   - `https://developer.chrome.com/docs/webstore/best-listing`: "Your summary is used to give an overview of your item in a concise phrase (132 characters or less)." It does not say whether the summary is read from the manifest.
   - **Answer.** The docs establish that the manifest `name` is shown in the store and that manifest metadata cannot be edited in the Dashboard after upload, so a title change has to ship in a new package with a higher version. That implies a rename ships through the API (`upload` then `publish`, subject to review). The docs do NOT contain a sentence saying "the public listing title is updated automatically from the manifest on publish" `[unverified]`. They also do not explicitly say the 132-character summary field is filled from manifest `description` (the best-listing page is silent; the `description` page says the string is shown in the store) `[unverified]`. Per-language names: `_locales` names are supported for the manifest `name` and the Dashboard accepts per-locale description, but whether the store shows the localized manifest `name` to each language is not stated `[unverified]`. Recommendation: test once on one low-risk item (change `name`, upload, publish, read the live listing) before relying on it for a fleet rename. If the title does not move, it is a Dashboard step, not API.
7. **Listing and privacy forms (question 3).** No API method exists for them in the reference (section (b) has the full method list). Docs sentences that confirm it indirectly: Dashboard-only fields above; `https://developer.chrome.com/docs/webstore/cws-dashboard-privacy`: "Fill out these fields to tell the reviewers why your extension needs to use each permission." and "Requesting broader permissions than necessary may cause your extension to be rejected." That page says nothing about an API. I found no single sentence of the form "the API cannot edit listing text"; the evidence is the closed method list plus "The API can not create new items" `[partly unverified]`. The earlier research quoting a sentence from `using-api` to that effect did not reproduce in today's fetch.
8. **Review process (question 4).**
   - `https://developer.chrome.com/docs/webstore/review-process`: "For most extensions, review is completed within a few days, but it can take up to a few weeks." Pending over three weeks: contact developer support. Slower review for "new developers," "new extensions," "dangerous permission requests," and "significant code changes." "Reviews may take longer for extensions that request broad host permissions or sensitive execution permissions." "Obfuscation is disallowed as it increases the complexity of the validation process." Rejection: "The publisher email address associated with the extension will be sent an email stating that the submission was rejected." Names the violated policy and how to appeal. "The extension's listing in the Chrome Web Store is not affected."
   - `https://developer.chrome.com/docs/webstore/update`: "When you submit an update for review, it doesn't yet affect your published item." Deferred publish: up to 30 days after review or it reverts to a draft. Cancelling review "letting you make changes to your draft." Percentage rollout only for "items with over 10,000 seven-day active users", new versions of an already-published item; if the last published version was taken down or warned, the next must go to 100%.
   - `https://developer.chrome.com/docs/webstore/check-review`: dashboard shows "Published, Pending, Rejected, or Taken Down"; rejection details are on the item's Status tab and by email ("If you haven't received one within a week, check the item's status directly").
   - `https://developer.chrome.com/blog/cws-review-updates-2026` (20 Aug 2026): review times grew from a submission surge and were "back to expected baselines"; automated checks "run as soon as you upload a package to your draft"; **new publication limits**: "a default of two extension slots" per publisher, with existing extensions kept and the limit "equal to at least the number of your published extensions at the time of this change"; increases via Dashboard request. This affects new items, not updates to the existing 26.
   - One pending submission per item: no official page I fetched states this `[unverified]`. The Dashboard flow (cancel review, then edit draft) and the existence of `cancelSubmission` are consistent with it. Keep the script's pre-check.
   - Rollback `https://developer.chrome.com/docs/webstore/rollback`: "A rollback requires a new version number under which the previous version of your extension will be re-published." "Once a rollback is initiated, the previous version becomes live on the Web Store within a minute." "This step does not require any reviews." "Any pending submissions will be discarded after a rollback". A reason is required. "A rollback has the potential to break your extension, or cause data loss."
   - Reporting rejections through the API: `fetchStatus` returns `submittedItemRevisionStatus.state` (`REJECTED`), `takenDown`, `warned`. The `itemError` field the May research mentions is not in the fetched reference `[unverified]`.
9. **Metrics (question 5).**
   - `https://developer.chrome.com/docs/webstore/metrics`: dashboard reports for installs, uninstalls, impressions and users; "You can also export all the reports described below as CSV files." "The Users stats only captures installations; it doesn't monitor whether users are active or not." Google Analytics is an opt-in: "Chrome Web Store grants you access only to non user-level data." No retention period stated. The metrics page does not mention an API; the REST reference does (`queryMetrics`).
   - Official programmatic answer: `queryMetrics` (service-account readable with `.readonly`), per item per day, with `users-7d` the closest to "weekly users". No BigQuery export was found `[unverified]`. When `queryMetrics` was added is unknown (not in the Oct 2025 blog list, present now) `[unverified]`.
   - Public page without sign-in: the public listing shows a user count and rating `[not re-fetched; unverified]`. `https://chromewebstore.google.com/robots.txt` (read via fetch tool summary): blocks `/detail/` subpages such as reviews, privacy, support, related, plus `/search` and tracking-parameter URLs; the main detail page is not listed as blocked, and a sitemap is published.
   - ToS `https://developer.chrome.com/docs/webstore/program-policies/terms`: section 4.4.2 "You agree not to access (or attempt to access) the Web Store by any means other than through the interface that is provided by Google, unless you have been specifically allowed to do so in a separate agreement with Google." No explicit scraping or robots clause was found in the text returned. Section 4.8: "You will be responsible for uploading your Products to the Web Store." Section 7.2: Google "may use automated means to conduct such review." No clause on automated submission via the official API. Recommendation: use `queryMetrics`; do not scrape listing pages.
10. **Policy and strikes (question 8).** `https://developer.chrome.com/docs/webstore/troubleshooting`: rejection reasons include "The extension is requesting a permission but not using it." and missing icon, title, screenshot or description. No strike counter is described. Enforcement circumvention "will result in the immediate termination of your developer account". `https://developer.chrome.com/docs/webstore/program-policies/policies`: "2-Step Verification is required for all developer accounts prior to publishing an extension or updating an existing extension." `https://developer.chrome.com/docs/webstore/program-policies/spam-faq`: "you cannot submit multiple extensions that provide the same experience", including ones that "differ only in localization"; the page does not address bulk or automated submissions. Appeals: Dashboard (`whats-new` entry of 8 April 2026, "a smarter, faster appeals process"). A numeric limit on repeated rejections before account action was not found `[unverified]`; do not invent one.
11. **Firefox AMO** `https://mozilla.github.io/addons-server/topics/api/addons.html` and `.../auth.html`. Endpoints in (a). "This endpoint is for uploading an addon file, to then be submitted to create a new addon or version." Source: "Version source files cannot be uploaded as JSON - the request must be sent as multipart form-data instead." Accepted formats `.zip`, `.tar.gz`, `.tgz`, `.tar.bz2`. Channels `unlisted`, `listed`, `enterprise`. JWT: header prefix `JWT`, claims `iss` (API key), `jti`, `iat`, `exp` ("must be no longer than five minutes past the issued at time"), HS256. Rate limits: not stated. Source-code rule `https://extensionworkshop.com/documentation/publish/source-code-submission/`: "You must upload your extension's source code when its code was created using" minifiers, bundlers, template engines or pre-processing; "matching source code must be attached to every extension version"; up to 200MB; build tools must be open source and run locally. `web-ext sign` (`https://extensionworkshop.com/documentation/develop/web-ext-command-reference/`, partly read, last 11,035 characters unread): `--api-key`, `--api-secret`, `--channel` (required), `--amo-metadata`, `--upload-source-code`; since v8 it uses the new submission API and "now creates a listing for an extension not previously listed"; updates require an extension ID in `manifest.json`. What changed vs `ls-shipd`: `ls-shipd` needs `jwt_issuer`, `jwt_secret` (matches); no change found that breaks it, but `ls-shipd` has no source-archive step, which AMO requires for any bundled build.
12. **Edge** `https://learn.microsoft.com/en-us/microsoft-edge/extensions/update/api/using-addons-api` (page updated 2026-09-02 per its header). v1.1: `Authorization: ApiKey $ApiKey`, `X-ClientID: $ClientID`; v1 access tokens: "Support for v1 will end on Dec. 31, 2024." Endpoint root `https://api.addons.microsoftedge.microsoft.com`; upload `POST /v1/products/$productID/submissions/draft/package` (`Content-Type: application/zip`), 202 with a `Location` header containing the operation id; upload status `GET .../submissions/draft/package/operations/$operationID`; publish `POST /v1/products/$productID/submissions` with notes JSON; publish status `GET .../submissions/operations/$operationID`. The API key has an expiry date shown in Partner Center, so renewal is a recurring human task `[inferred from "Expiry date for each API key"]`. Matches `ls-shipd` edge keys (`api_key`, `client_id`); the `edge-TODO.md` stub means the adapter is not built. The separate API reference page returned 404, so status value names are `[unverified]`.
13. **Tools (question 7).** From the GitHub API and npm registry, 2026-12-05:

| Tool | Version | Last release | Licence | v2 / service account |
|---|---|---|---|---|
| `chrome-webstore-upload` (lib) | 6.0.1 | 2026-10-04 | MIT | readme: "Chrome Web Store API v2"; `publish` accepts `DEFAULT_PUBLISH` / `STAGED_PUBLISH`; service accounts not mentioned |
| `chrome-webstore-upload-cli` | 4.0.2 | 2026-10-04 | MIT | needs `clientId`, `clientSecret`, `refreshToken`, `publisherId`; no service-account or v2 text in readme |
| `mnao305/chrome-extension-upload` (Action) | v7.0.0 | 2026-09-06 | MIT | wraps the lib (May research); service account `[unverified]` |
| `publish-browser-extension` (npm, `aklinker1`) | 6.2.0 | npm modified 2026-10-04 | MIT | covers Chrome, Edge, Firefox, Opera; v2 and service account not stated in README |
| `web-ext` (`sign`) | 10.9.0 | 2026-12-03 | MPL-2.0 | Firefox only, JWT |
| `PlasmoHQ/bpp` | v3.8.0 | 2025-02-09 | MIT | stale, pre-v2 |
| `browser-actions/release-chrome-extension` | v0.2.1 | 2024-07-25 | MIT | stale |
| `wext-shipit` | not found on npm or under `fregante` on GitHub | n/a | n/a | the name in the brief does not resolve `[unverified]` |

   Recommendation: **keep our script, fix it**. Reasons: (1) none of the maintained CWS tools documents service-account auth, which is the route that removes consent-screen and 7-day token problems; (2) our script already has the ZIP lookup, gates, run log and the registry; (3) the v2 surface we need is five JSON calls; (4) the mismatch list is short. Use `web-ext sign` or `publish-browser-extension` only for Firefox if the AMO adapter is not worth writing; `chrome-webstore-upload` is the reference to diff behaviour against, since its maintainer dropped `TRUSTED_TESTERS` for the same reason we found.

---

## Risks of full autonomy and guards (question 8)

| Risk | What the docs say | Guard |
|---|---|---|
| Bad build reaches about 1,900 people | Percentage rollout needs over 10,000 seven-day active users, so it is unavailable for almost every item `[user counts not re-checked]`. Rollback is allowed without review and goes live "within a minute". | Two-phase job: upload-only, run tests against the uploaded zip, then `publish` with `STAGED_PUBLISH` so approval does not equal release; release or `rollback` as a separate step. Keep `rollback` in the script. Designate one low-user canary item that always goes first and wait for `PUBLISHED` plus a clean `fetchStatus` before the rest. |
| Rejected update | Rejection email goes to the publisher email; "The extension's listing ... is not affected." | Poll `fetchStatus` daily; on `REJECTED` write the email-less reason to the ledger, stop retrying, and tell Joona. Never auto-resubmit a rejected build unchanged. |
| Strikes and account action from repeated rejections | No strike system documented. Termination language exists for enforcement circumvention; spam policy bans near-duplicate extensions. | Daily cap of submissions, one retry per item per release, never resubmit the same version, keep permissions unchanged unless a human approved. Do not publish near-duplicate items. |
| Permission or host-permission growth triggers slow or rejected review | Broad hosts and new permissions slow review; unused permissions cause rejection. | Gate: diff `permissions` and `host_permissions` of the new manifest against the live one; block auto-submit on any widening. |
| Automated submissions as a policy matter | No clause forbids API submission; ToS 4.8 makes the developer responsible for what is uploaded; the API is "primarily intended for personal use on the developer's own extension." | Stay on the official API only, no dashboard automation for submission; keep every submission logged. |
| Pending-submission collision | Not documented. | `fetchStatus` first; skip when `submittedItemRevisionStatus.state == PENDING_REVIEW`. |
| Manual Dashboard change breaks API publish | "you won't be able to publish using the API until you have manually published with the new visibility at least once." | `blockOnWarnings` plus alert on any HTTP error. |
| One service account, key leak | One per publisher. | Keychain, no file copies, key rotation by recreating the key. |
| New-item slot limit (default two slots as of 20 Aug 2026) | See review-updates-2026 | Not an update risk; plan the request if new items are added. |

---

## (f) Sources read in full, in part, not read

Read by Claude in this session through the fetch tool (note: the fetch tool returns a model-condensed extraction, not raw HTML, so "in full" means the whole page was passed through, not that I saw every character):

- Full pass: `docs/webstore/using-api`, `docs/webstore/service-accounts` (and `.md.txt`), `blog/cws-api-v2`, `docs/webstore/api` (overview), REST reference index, method pages `publish`, `fetchStatus` (enum sections absent on the page), `queryMetrics`, `rollback`, `cancelSubmission`, `setPublishedDeployPercentage`, `media/upload`, `ItemState`, `UploadState`, `review-process`, `check-review`, `update`, `rollback` guide, `metrics`, `troubleshooting`, `blog/cws-review-updates-2026`, `program-policies/terms` (only clauses 4.4, 4.8, 7.2 were returned), `spam-faq`, `program-policies/policies` (partial extraction), `prepare`, `manifest/name`, `manifest/description`, `cws-dashboard-listing`, `best-listing`, Edge `using-addons-api` (raw page text), AMO `addons.html` and `auth.html` (extractions), `source-code-submission`.
- Local files read in full: `scripts/CWS-AUTO-PUBLISH-RESEARCH.md` (332 lines), `scripts/CWS-AUTOFILL-RESEARCH.md`, `scripts/cws-upload.py` (375 lines), `scripts/ls-shipd/README.md` (136 lines), `scripts/ls-shipd/adapters/cws.py` (269 lines).
- Read in part: `docs/webstore/publish` (only deferred/staged sections returned), `docs/webstore/cws-dashboard-privacy` (extraction did not answer API question), `docs/extensions/whats-new` (2026 store entries only), `web-ext` command reference (first 100,000 of 111,035 characters), `chrome-webstore-upload` and `-cli` and `publish-browser-extension` readmes (extractions), GitHub and npm metadata for tools, chromewebstore robots.txt (summary only).
- Not read, or failed: `ls-shipd/adapters/amo.py`, `edge.py`, `_jwt.py`, `edge-TODO.md`, `PHASE1-VERIFIED.md`; `docs/webstore/analytics` (404); `docs/webstore/google-analytics` (found by search, not fetched); `docs/extensions/mv3/i18n` (404); `blog/cws-roles` (404); AMO and Edge reference pages (Edge `addons-api-reference` 404); Edge status value names; `fetchReviews` and `getRatingSummary` method pages; Google OAuth "Testing" token-lifetime page; any Google Cloud pricing or quota page for the Chrome Web Store API; CWS Developer Agreement beyond the clauses returned; the public listing page itself; whether `queryMetrics` data goes back any particular number of days.
- Conclusions that rest on unread or partly read sources are marked `[unverified]` above.
