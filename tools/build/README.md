# build: the one definition of what goes into a store package

`package.py` builds a Chrome Web Store zip that holds only what an extension needs. It is the only place that decides what is in a package: `tools/ship` (the release gate and `ship.py release`) imports it, so the zip uploaded to the store is byte for byte the zip this script writes for the same folder and include globs.

Python 3.11+, standard library only.

```bash
python3 tools/build/package.py <extension folder> --report            # what would go in, what not, and why
python3 tools/build/package.py <extension folder> --report --files    # also every shipped file and what reached it
python3 tools/build/package.py <extension folder> --out <dir>         # write <folder>-<version>-chrome.zip, print its SHA-256
python3 tools/build/package.py <extension folder> --out <dir> --include 'css/*.css'
```

## The rule

1. A file ships when something reaches it: the manifest (icons, pages, service worker, content scripts, web-accessible resources, rule files, theme images, `_locales`), a shipped HTML page, a shipped stylesheet (`@import`, `url()`), a literal path in shipped JS (`importScripts`, `import`, `getURL`, `files: [...]`, path-like strings that name an existing file), a glob in the folder's `package-include.txt`, or an `--include` glob (`tools/ship` passes the registry's `ship_include` here). Root legal files (LICENSE, LICENCE, NOTICE, ATTRIBUTION, COPYING) always ship.
2. Never shipped, even when reached: tests, docs, Markdown other than legal files, source art, screenshots, cws-shots, zips, dotfiles, `node_modules`, `_metadata`.
3. Everything else is left out and listed. The release gate is stricter: a left-out file that nothing acknowledges (`ship_exclude`) holds a release, because extensions build paths at run time. See `tools/ship/README.md`.

`*` in a glob stays inside one folder; `**` crosses folders.

## Refusals (exit 1, no zip written)

- a file named by a shipped manifest, HTML or CSS file (or a JS literal) is missing, or exists only under another letter case (macOS and Windows forgive that; Linux and ChromeOS do not);
- a shipped path has a part starting with `_` other than `_locales` (Chrome reserves those names);
- paths are computed at run time and the folder has no `package-include.txt` and no `--include` was given (an include file holding only a comment says they were looked at).

The zip is deterministic: sorted entries, fixed timestamp, mode and compression level.

## Library use

`scan(folder, extra_include)`, `refusals(scan, extra_include)`, `excluded(scan)`, `zip_bytes(scan)`, `build_zip(scan, dest)`.

## Tests

```bash
python3 -m unittest discover -s tools/build/tests -v
```

16 tests (2026-12-05; one skips once `productivity/are-you-cooked` has its mascot case fixed).
