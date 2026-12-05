# fleet-test: headless tests for the store extensions

Everything here runs in headless Chromium (Playwright's bundled build). No window opens.

Setup, once:

```bash
python3 -m venv .venv && .venv/bin/pip install playwright && .venv/bin/playwright install chromium
```

| Script | What it answers |
|---|---|
| `make_fixtures.py` | writes the fixed test pages into `fixtures/` (small page, 7,500-element page with 20 iframes, article, probe pages) |
| `sweep.py [folder ...]` | does each extension load (Chromium's own verdict), do its pages have console errors, failed requests, overlaps, small touch targets, unlabelled controls, sideways scroll, a missing mascot, wrong-case file names, and what the repo's commit hook (`ls-check`, compared against this checkout's shared library) will say about the folder; what does it add to an ordinary page (heap, listeners, idle CPU). Default: every folder in `store-items.json` |
| `probes.py [name ...]` | one browser test per known defect. Prints `DEFECT`, `OK` or `SKIP`; exit code 1 while any defect is present. `--use PROBE=DIR` tests another build of the same extension |
| `cursor_perf.py --case ...` | CPU and memory of the cursor pack against no extension, at normal speed and with the CPU throttled; cases are interleaved inside each run |
| `shared_scope.cjs <folder>` | scripts that share one global scope (the worker and its `importScripts`, `background.scripts`, each `content_scripts` entry) loaded in order in Node: a top-level name declared twice stops the second script before it runs. Headless Chromium does not show that error on `chrome://extensions`, so the browser checks cannot see it (Sponsor Skip 2.0.39 never ran; found here on 2.0.39, none on 2.0.40 or any other folder). The sweep runs it for every folder (`scope_redeclared`) |
| `contrast.py [folder ...]` | text contrast of each extension page in each theme it offers, measured in the browser against the composited background (the static audit cannot see colours written into a page's own CSS). Opacity on the text or any ancestor is painted the way the browser paints it. An upper bound on gradients: the worst colour stop is used. Exit code 1 while any text is below 4.5:1 (3:1 for large text) |
| `probe_<name>.py` | the probes of one extension or group (`probe_cursor.py`, `probe_focus.py`, `probe_games.py`, `probe_brainrot.py`, `probe_cookies.py`, `probe_adblock.py`, `probe_cozy.py`, `probe_oct_b.py`, `probe_oct_c.py`, `probe_sharedlib.py`); same DEFECT / OK / SKIP convention and `--use` as `probes.py` |
| `summarize.py <sweep.json>` | a readable table and notes from a sweep's JSON |
| `package_parity.py <zip> <folder>` | does the folder reproduce a store package byte for byte (lists DIFF and MISSING files) |
| `locked.py <script> ...` | runs a script under the machine-wide test lock. Measuring runs (a benchmark, any command line that mentions perf, bench or cost, or `--exclusive` as first argument) run alone; functional probes and sweeps run for their counts go up to three at once and never beside a measuring run. A sweep whose timing columns will be reported is run with `--exclusive` |
| `store-items.json` | the store items: name, id, folder, live version, users |

Rules for adding to it:

- A check counts only once it has failed on a real defect. Say in the probe's docstring which finding it reproduces.
- Headless Chromium draws no mouse cursor and CPU throttling slows the main thread only. Say so next to any number that depends on either.
- Screenshots and JSON go to `out/` (ignored by git). Evidence worth keeping is copied into the audit's `evidence/` folder by hand.
