"""Which install warnings would an update add? Asked of Chromium itself.

Why this exists: when an update adds a permission whose warning is new, Chrome disables
the extension for every existing user until they accept it ("When a new permission that
triggers a warning is added, the extension will be disabled until the user accepts the
new permission", developer.chrome.com/docs/extensions/develop/concepts/permission-warnings).
The release gate compares manifests key by key, so it holds changes that add no warning
(cursor pack 1.1.46: host_permissions <all_urls> while the live 1.1.41 already runs a
content script on <all_urls>; Notes: alarms, contextMenus, unlimitedStorage, which show
none). Whether a warning is new is Chrome's computation, so this asks Chrome:
chrome.management.getPermissionWarningsByManifest(manifest) for the live package's
manifest and the folder's, from a throwaway extension page in headless Chromium.

Usage (through the test queue):
  python locked.py perm_warnings.py <folder> --previous <live.zip> [<folder> --previous <zip> ...]
Prints the live and new warnings and the new ones per folder, and writes
../ship/state/evidence/<category>__<folder>.warnings.json, keyed on a digest of the
warning-relevant keys of both manifests (gate.warning_digest); the release gate reads it. Exit 1 when any update adds a warning.
"""
from __future__ import annotations

import argparse
import json
import sys
import tempfile
import zipfile
from pathlib import Path

from common import REPO, browser, extension_id

sys.path.insert(0, str(REPO / "tools" / "ship"))
import gate  # noqa: E402  one definition of the warning-relevant manifest and its digest

PROBE_MANIFEST = {"manifest_version": 3, "name": "warnings probe", "version": "1.0",
                  "background": {"service_worker": "sw.js"}}
STATE = REPO / "tools" / "ship" / "state"


def warnings_for(sw, manifest: dict) -> list[str]:
    return sw.evaluate("(m) => new Promise((ok, no) => chrome.management.getPermissionWarningsByManifest("
                       "JSON.stringify(m), w => chrome.runtime.lastError ? no(chrome.runtime.lastError.message) : ok(w)))",
                       manifest)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("pairs", nargs="+", help="<folder> --previous <zip>, repeated (use: folder=zip)")
    a = ap.parse_args()
    pairs = [p.split("=", 1) for p in a.pairs]
    bad = 0
    with tempfile.TemporaryDirectory(prefix="ls-warn-") as tmp:
        probe = Path(tmp)
        (probe / "manifest.json").write_text(json.dumps(PROBE_MANIFEST))
        (probe / "sw.js").write_text("")
        with browser(probe) as (ctx, _):
            extension_id(ctx, 8)
            sw = ctx.service_workers[0]
            for folder, prev in pairs:
                ext = REPO / folder
                new_full = json.loads((ext / "manifest.json").read_text())
                old_full = json.loads(zipfile.ZipFile(prev).read("manifest.json"))
                old_w = warnings_for(sw, gate.warning_manifest(old_full))
                new_w = warnings_for(sw, gate.warning_manifest(new_full))
                added = [w for w in new_w if w not in old_w]
                new_m, old_m = new_full, old_full
                rec = {"folder": folder, "digest": gate.warning_digest(new_full, old_full),
                       "version": new_full.get("version"), "previous": Path(prev).name,
                       "previous_version": old_full.get("version"),
                       "live_warnings": old_w, "new_warnings": new_w, "added": added,
                       "method": "chrome.management.getPermissionWarningsByManifest, headless Chromium"}
                out = gate.warnings_evidence_path(STATE, folder)
                out.parent.mkdir(parents=True, exist_ok=True)
                out.write_text(json.dumps(rec, indent=1))
                print(f"{'ADDED' if added else 'SAME '}  {folder} {old_m.get('version')} -> {new_m.get('version')}: "
                      f"live {old_w} | new {new_w}" + (f" | ADDED {added}" if added else ""), flush=True)
                bad += bool(added)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
