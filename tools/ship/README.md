# ship: Chrome Web Store updates with no hands on the dashboard

`ship.py` uploads a new version of an existing Chrome Web Store item, submits it for review, confirms the store took it, and can roll a release back. It speaks the Chrome Web Store API **v2** only. A release goes out only after the gate below passes; a failed check holds the release for Joona and sends nothing.

Python 3.11+, standard library only, plus the `openssl` command (for the RSA signature of the service-account JWT: Python's standard library has no RSA signer). Built 2026-12-05. It has never been run against the store: every behaviour is proven against the local fake in `tests/`.

## One-time setup (Joona)

From `docs/store-audit-2026-12/research/store-api-notes.md`, section (d). Only Joona can do 1 to 7.

1. 2-Step Verification on the Google account that owns the publisher.
2. Developer Dashboard, Publisher > Settings: read the publisher id.
3. Google Cloud Console: create a project, search "Chrome Web Store API", Enable.
4. Same project: create a service account (no roles needed, per Google's page).
5. Create a JSON key for it (Keys tab).
6. Developer Dashboard, Account section: add the service account's email (one per publisher).
7. Put the key in the Keychain, then delete the downloaded file. Never paste it into chat, never put it in the repo:
   `security add-generic-password -s lovespark-cws-sa -a cws -w "$(cat ~/Downloads/<key>.json)"`
8. Make the publisher id known to the tool. Done 2026-12-06 as the Keychain item `lovespark-cws-publisher`, which keeps it out of the public repo: `security add-generic-password -s lovespark-cws-publisher -a cws -w <id>`. Also read, in this order: `--publisher`, `LOVESPARK_CWS_PUBLISHER_ID`, a top-level `"publisher_id"` in `tools/fleet-test/store-items.json`.
9. First real call, read-only: `python3 tools/ship/ship.py status <item>`. Done 2026-12-06: all 12 items with a store id answered. No billing account was needed, although the Cloud project's free trial had ended. On python.org's Python for macOS, which ships with no CA certificates, the tool adds the system bundle `/etc/ssl/cert.pem`; verification is never turned off.
10. Each item needs its `store_id` in the registry; items with `store_id: null` are refused.

The key is read at run time from `LOVESPARK_CWS_SA_JSON` (the JSON text itself) if set, else from the Keychain item `lovespark-cws-sa`. It is never written to disk, never on a command line (openssl gets it through an inherited pipe, `/dev/fd/N`), and every message the tool prints or records passes through a redactor that removes the key, its id, the JWT and the access token.

## Commands

Run from the repo root. Item = store id, registry folder, or store name.

| Command | What it does |
|---|---|
| `python3 tools/ship/ship.py status` | `fetchStatus` for every item with a store id; one JSON line each (published and submitted state and versions, takedown and warning flags, the raw response) |
| `python3 tools/ship/ship.py status privacy/lovespark-adblock` | the same for one item |
| `python3 tools/ship/ship.py metrics --days 90 --out fleet/metrics.jsonl` | `queryMetrics` (all seven metrics, per day) appended as JSON lines |
| `python3 tools/ship/ship.py check reading/public-knowledge-unblocker --previous ~/Downloads/UPDATED_CWS_ZIPS/<live>.zip` | runs the gate, builds the package, uploads nothing. `--offline` makes no store call at all (no credentials read; live version from the registry) |
| `python3 tools/ship/ship.py release reading/public-knowledge-unblocker --previous <live.zip>` | dry run: the gate, then prints every request it would send, the package SHA-256, and writes the package to `state/dry-run/` |
| `python3 tools/ship/ship.py evidence productivity/lovespark-notes -- python locked.py probe_oct_b.py notes` | runs the command in `tools/fleet-test/` (`--cwd` to change) and records its exit code, its `DEFECT`/`OK`/`SKIP` counts and the SHA-256 of the package the folder builds right now in `state/evidence/<folder>.json`. Exit 0 only for a pass; a non-zero exit is recorded as a fail and replaces an earlier pass. The command must run one of the probe scripts that cover the folder |
| `python3 tools/ship/ship.py cancel <item>` | dry run of `cancelSubmission`; add `--yes-publish` to send. Held when `fetchStatus` shows no submission `PENDING_REVIEW` or `STAGED`; after sending, `fetchStatus` must no longer show one (recorded in `state/cancellations.jsonl`) |
| `... release <folder> --yes-publish` | really sends: upload, poll until the upload finishes, publish (`DEFAULT_PUBLISH`, `blockOnWarnings: true`), `fetchStatus` to confirm the version is submitted or published, release record |
| `... release <folder> --staged --yes-publish` | the same with `STAGED_PUBLISH` (approved, then held until published by hand or API) |
| `python3 tools/ship/ship.py rollback themes/lovespark-retro-cursor --to 1.1.41 --reason "uninstalls doubled"` | dry run of a rollback; add `--yes-publish` to send. `newVersion` defaults to one above the highest of live, submitted and the folder's manifest; override with `--new-version` |

`release`, `cancel` and `rollback` never write without `--yes-publish`. A dry run may still make the read-only `fetchStatus` call when credentials exist (to judge the version honestly); without credentials it falls back to the registry's `store_version` and says so.

Exit codes: `0` done, `2` held by the gate (reasons printed), `3` API or configuration error, `64` usage error.

State (git-ignored, `tools/ship/state/`): `releases.jsonl`, `submissions.jsonl` (counts toward the weekly cap), `rollbacks.jsonl`, `cancellations.jsonl`, `skips.jsonl` (every `--skip-quality` and `--ack-pr`), `rejected.json` (SHA-256 per item), `evidence/<category>__<folder>.json` (recorded probe runs), `packages/<store_id>/<version>.zip` (each released package; the newest is the default `--previous`).

## The gate

Each check is a function in `gate.py` returning `(ok, reason)`. Any failure holds the release.

| Check | Rule |
|---|---|
| shippable | the folder is in the registry and has a `store_id` |
| store state | no upload while a submission is `PENDING_REVIEW`, or while the item is `takenDown` or `warned` |
| version | manifest version higher than the highest version the store reports (published or submitted, from `fetchStatus`), else than the registry's `store_version`; numeric comparison, `1.0.10 > 1.0.9` |
| name | the manifest name, resolved through `_locales/<default_locale or en>/messages.json` when it is `__MSG_x__`, equals the registry's `approved_name` (falls back to `store_name`) |
| permissions | `permissions`, `optional_permissions`, `host_permissions`, `optional_host_permissions`, content-script `matches` and web-accessible-resource `matches` not wider than the previous package's. Host patterns are compared by coverage, so narrowing (`*://*.youtube.com/*` to `https://www.youtube.com/*`) passes. No previous package means hold. Wider key by key still passes when `tools/fleet-test/perm_warnings.py` recorded, for exactly these two manifests, that Chromium shows no new install warning (`state/evidence/<folder>.warnings.json`, keyed on `gate.warning_digest`). Only a new warning disables the extension for existing users until they accept it. Previous packages: the live `.crx` from Google's update server, converted to a zip, in `state/packages/<store_id>/<version>.zip` |
| justifications | every API permission (`permissions`) the previous package did not have is listed in the registry item's `justified_permissions`. The dashboard's Privacy tab needs a written justification for each new one, the API cannot set it, and without it publish fails with `INVALID_ITEM_METADATA` after the upload (Notes 1.0.48, 2026-12-06). Write it on the dashboard, then list the permission. Host permissions are not counted (the cursor pack's `<all_urls>` published without a new one) |
| package files | the package is built by `tools/build/package.py` (imported, not copied), so it is byte for byte what `package.py --out` writes for the same folder and include globs (a test proves it). The rule is below. Held when the builder refuses (a referenced file missing or in the wrong letter case, a reserved `_` name, computed paths with no `package-include.txt`) or when a file is left unsettled |
| secrets | no secret-like file anywhere in the folder (`.env`, `*.pem`, `*.key`, service-account JSON, ...), no private key or token inside a shipped file |
| home paths | no absolute home-folder path in a shipped text file |
| ls-check | `ls-check <folder> --strict --json` with `LOVESPARK_SHARED_LIB=<repo>/infrastructure/lovespark-shared-lib` reports 0 failures and 0 warnings (the rule before a store submission is the strict check; the tool's JSON keeps warnings as warnings, so the gate counts them itself. Since 2026-12-05: before that a folder with warnings passed, and 15 of the 20 store folders failed the strict check by hand). Not installed: held, unless `--skip-quality`, which prints a banner and appends to `state/skips.jsonl` |
| open pull requests | `gh pr list --state open`, then `gh pr diff <n> --name-only` for each: no open pull request touches the folder (the pull request of the checked-out branch does not count). Held when one does, or when the list cannot be read; `--ack-pr <number>` lets a named one through and appends to `state/skips.jsonl`. `check --offline` does not read the list. Since 2026-12-05: Focus Blossom 1.0.50 and 1.0.51 were built while pull request 13, a fix for the same folder open for a month, sat unread |
| probe evidence | when a `tools/fleet-test/probe_*.py` or `probes.py` names the folder (as `"privacy/x"` or `"privacy" / "x"`), each of those scripts needs a recorded run (`ship.py evidence`) that passed (exit 0, no `DEFECT` line, at least one `OK` line), was made against the SHA-256 of the package about to ship, and is at most 3 days old. The gate never runs a browser itself |
| rejected hash | a package whose SHA-256 was rejected before is never resubmitted. The zip is deterministic (sorted names, fixed timestamps), so unchanged content gives the same hash. A rejection seen by `status` or `release` in `fetchStatus` is matched to the release record of that version and remembered |
| weekly cap | at most 3 submissions in any 7 days across all items; the two largest items by `users` in the registry never within 7 days of each other. `--lift-cap "<Joona's words>"` passes it and appends to `state/skips.jsonl` (first used 2026-12-06, Joona: "All 12 now") |

### What is in the package: one rule

1. A file ships when something reaches it: the manifest, a shipped page, stylesheet or script (literal paths), the folder's `package-include.txt`, a registry `ship_include` glob or `--include`. Never shipped even then: tests, docs, `*.md` (legal files excepted), dotfiles, zips, `_metadata/`, source art, `node_modules/`.
2. Every other file must be acknowledged by a registry `ship_exclude` glob or `--exclude`, or the release is held: extensions build paths at run time (the cursor pack loads `css/${pack}.css`; Cozy's live package carries `lib/fonts/` that no literal path reaches), so "not reached" is not proof of "not needed".

`package-include.txt` lives in the extension folder and travels with it (use it for files the extension itself needs); `ship_include` / `ship_exclude` live in the registry. Both use the builder's globs: `*` stays inside one folder, `**` crosses folders.

Registry fields read but not required: `approved_name` (the name check uses it, falling back to `store_name`), `ship_include`, `ship_exclude`, top-level `publisher_id`. The registry itself is not written by this tool.

What the gate does not do (the weekly loop must do these before calling `release`): run the probes and the sweep (it only checks that a passing run was recorded for this exact package); confirm the package rebuilds from a tagged commit; check whether a listing change is needed; wait for "that week's first release has passed review" before a big item; compare uninstalls with the 28-day baseline and roll back (the `rollback` command exists; the trigger does not).

## Confirmed against Google's reference, and unverified

Pages read on 2026-12-05: the REST index <https://developer.chrome.com/docs/webstore/api/reference/rest>, the method pages below, the discovery document <https://chromewebstore.googleapis.com/$discovery/rest?version=v2>, <https://developer.chrome.com/docs/webstore/using-api>, <https://developer.chrome.com/docs/webstore/service-accounts>, Google's service-account JWT page <https://developers.google.com/identity/protocols/oauth2/service-account>, and the error model AIP-193 <https://google.aip.dev/193>.

| Item | Status | Source |
|---|---|---|
| Base URL `https://chromewebstore.googleapis.com`, `name = publishers/{publisherId}/items/{itemId}` | confirmed | REST index |
| Upload: `POST /upload/v2/{name}:upload`, ZIP as the body, `Content-Type: application/zip` | confirmed (URI and "send the ZIP file as the body"); the content type is what the old script used and Google's curl example (`-T`) does not set one `[unverified that it matters]` | `.../rest/v2/media/upload`, using-api |
| Upload response `{name, itemId, crxVersion, uploadState}`; `uploadState` `SUCCEEDED`, `IN_PROGRESS`, `FAILED`, `NOT_FOUND`, `UPLOAD_STATE_UNSPECIFIED` | confirmed | `.../rest/v2/UploadState` |
| "If the response's `uploadState` is `IN_PROGRESS`, poll `fetchStatus`"; field `lastAsyncUploadState` | confirmed | using-api, `.../publishers.items/fetchStatus` |
| The upload page's prose says `UPLOAD_IN_PROGRESS`, the enum page `IN_PROGRESS` | conflict in Google's pages: both are treated as in progress `[unverified which is sent]` | media/upload vs UploadState |
| Publish: `POST /v2/{name}:publish`, body `publishType` (`DEFAULT_PUBLISH`, `STAGED_PUBLISH`, `PUBLISH_TYPE_UNSPECIFIED`), `deployInfos[]`, `skipReview`, `blockOnWarnings`; response `{name, itemId, state, warningInfo}` | confirmed | `.../publishers.items/publish` |
| `PUBLIC` and `TRUSTED_TESTERS` are not `PublishType` values | confirmed (not in the enum). The exact error Google returns for them is `[unverified]`; the fake answers 400 `INVALID_ARGUMENT` in the AIP-193 shape, and the client refuses them before sending | publish page, AIP-193 |
| `fetchStatus`: `GET /v2/{name}:fetchStatus`; `publishedItemRevisionStatus`, `submittedItemRevisionStatus` (`state`, `distributionChannels[{deployPercentage, crxVersion}]`), `lastAsyncUploadState`, `takenDown`, `warned` | confirmed | fetchStatus page |
| `ItemState`: `PENDING_REVIEW`, `STAGED`, `PUBLISHED`, `PUBLISHED_TO_TESTERS`, `REJECTED`, `CANCELLED`, `ITEM_STATE_UNSPECIFIED` | confirmed | `.../rest/v2/ItemState` |
| `cancelSubmission`: `POST`, empty body, empty response | confirmed (`ship.py cancel`). Which states it can cancel (`PENDING_REVIEW` surely; `STAGED` too?) is `[unverified]`: the CLI allows both and confirms with `fetchStatus` afterwards | cancelSubmission page |
| `rollback`: `POST /v2/{name}:rollback`, `{targetCrxVersion, newVersion, rollbackReason, validateOnly}`, empty response; `newVersion` must be above the published version | confirmed | rollback page |
| `queryMetrics`: `GET`, query `timeSpec.firstDate.year/month/day`, `timeSpec.lastDate...`, `metrics` (repeated), `dimensions` (at most one), `pageSize` (max 1000), `pageToken`; response `metricRows[{date, dimensionValues, metricValues[{metric, value, uniqueUserCount}]}]`, `nextPageToken` | confirmed (query names from the discovery document) | queryMetrics page, discovery document |
| Scope `https://www.googleapis.com/auth/chromewebstore` (write methods; read methods also take `.readonly`) | confirmed | using-api, method pages |
| Service-account JWT: header `{"alg":"RS256","typ":"JWT"}`, claims `iss`, `scope`, `aud = https://oauth2.googleapis.com/token`, `iat`, `exp` at most 1 hour later; form POST `grant_type=urn:ietf:params:oauth:grant-type:jwt-bearer&assertion=...`; response `access_token`, `expires_in` | confirmed | Google service-account page |
| Error body `{"error": {"code", "message", "status"}}`; 429 = `RESOURCE_EXHAUSTED` | confirmed shape | AIP-193 |
| Which statuses are safe to retry; Google's quota numbers | `[unverified]`: no CWS page states them. The client retries 429, 500, 502, 503, 504 (honouring `Retry-After`), 4 tries, backoff 2, 4, 8 s; never a 4xx | none |
| Whether a retried `upload` or `publish` after a 5xx can double-submit | `[unverified]`. A second upload of the same version is refused by the store (version must increase), and `fetchStatus` afterwards shows what happened | using-api ("this will fail") |
| One pending submission per item | `[unverified]`; the gate refuses to upload over `PENDING_REVIEW` anyway | store-api-notes (c) |
| A new manifest `name` changes the public title | `[unverified]` in Google's pages (the October uploads suggest it does) | research.md section 2 |
| Real error texts, real `warningInfo.warnings[].reason` values | `[unverified]`: logged raw, never parsed | none |

## Tests

```bash
python3 -m unittest discover -s tools/ship/tests -v
```

87 tests (2026-12-05). `tests/fake_cws.py` is a fake Chrome Web Store and token endpoint on `127.0.0.1` (port 0, in a thread). It verifies the JWT's claims and its RS256 signature with `openssl`, refuses invalid `publishType` values, refuses uploads that do not raise the version, can return `IN_PROGRESS` and then `SUCCEEDED` or `FAILED`, inject 429/5xx/4xx, and records every request. The tests generate a throwaway RSA key in a temporary folder, replace the Keychain reader with one that fails the test if called, and point every URL at the fake. Each guard and each past mistake of `scripts/cws-upload.py` (store-api-notes section c) has a test that fails when the guard is removed. `ls-check` is replaced by a small fake script on `PATH` (same JSON shape, records the folder and `LOVESPARK_SHARED_LIB` it got), and the probe-evidence tests use a fake probe script in a temporary `fleet-test` folder: no browser runs.
