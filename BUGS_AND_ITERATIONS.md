# Bugs & Iterations — lovespark-extensions (monorepo root)

Per-extension logs live in each folder's own `BUGS_AND_ITERATIONS.md`. This file covers repo-wide changes.

## 2026-10-08: ITER-001 — 116 extensions merged into one monorepo (65 repos with history + 51 never in git)

**Problem:** 263 GitHub repos, dozens of them single extensions; 51 extensions had never been in git at all
(only on one Mac); most repos had work stranded on unmerged branches; store privacy links pointed at ~70
separate repos (several of which never existed).
**Fix:** Each repo's latest-work branch was snapshot-committed, pushed, then imported with full history via
`git filter-repo --to-subdirectory-filter` (home paths rewritten to `~`, author email mapped to the GitHub
noreply address). Local-only extensions were imported as first commits. Store/privacy links now point here.
Old repos are archived (read-only), not deleted. Scripts + gate reports: `docs/monorepo/`.
**Verified:** backup gate, snapshot gate, assembly gate (tree + history fidelity, build parity, public-exposure
audit), pre-publish gate — independent verifier agents at each step.

## 2026-12-05: ITER-002 — Store fleet audit, headless test harness and plan

**Problem:** 21 Chrome Web Store items had not been looked at for months. Nothing recorded which commit a live
version came from; a batch of eleven fixed packages from 2026-10-02 sat outside git (three of them live); the
cursor pack's CPU fix had been on main since November without being shipped; no tool could test an extension
without opening a browser window.
**Done:** `docs/store-audit-2026-12/` (research.md, plan.md, 20 per-extension findings, research notes on the
store API, reading voices and store names, measurement evidence) and `tools/fleet-test/` (headless sweep, defect
probes, cursor benchmark, package-parity check, store item registry). No extension code changed in this entry.
**Measured:** all 19 store folders load in Chromium 149 with 0 manifest errors, install warnings or runtime
errors. 5 of 6 defect probes fail on main (popup blocker x2, cursor pack migration, cookie pause, link cleaner).
Cursor pack, 5 alternating runs: store 1.1.41 with an animated pack keeps the main thread 22 to 36% busy with the
mouse still on a 7,500-element page (74 to 96% on a CPU four times slower); main's 1.1.44 measures 0.0%.
**Corrections made along the way (all caught before reporting):** the first benchmark run measured the wrong pack
in some runs (install defaults overwrote the pack under test; the harness now asserts the applied pack); the
first layout sweep counted closed-menu items as overlaps (visibility test now follows ancestors); an audit
agent's claim that Sponsor Skip never loads was refuted by a probe on live YouTube.
**Run record:** seven Sonnet agents for audits and web research (store API 175,635 tokens; focus and YouTube
audits 115,103 plus six sub-agents; voices 220,282; cursor and games 291,741; reading tools 111,047; blockers
360,671; names 257,911), two page-fetch checks (23,772 and 17,759). Their web quotations were not script-checked
against source text; research.md section 10 says what was read by whom.
**Not covered:** Windows, a real low-end PC, a visible cursor, Firefox and Edge, any voice model's speed, user
reviews, the Sponsor Skip rejection notice.
RSI: 1 h 20 min of session (04:36 to 05:55) and 1.57 M agent tokens, six sub-agents not counted -> top loss: two wrong first measurements (benchmark race,
overlap over-count) each cost a rerun -> fix: both checks now assert what they measure; next automation: the
weekly loop in plan.md Phase 6.
