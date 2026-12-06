"""Notes: does an update from the store's New Tab edition keep the person's notes?

The store's Notes 1.0.42 is a New Tab page app (newtab.html). It keeps its list in
`note_index` and each note's text as a plain string in `note_<id>`. The repo's Notes
reads `ls_notes_index` and expects `note_<id>` to be {id, content}. Found 2026-12-06 by
comparing the live package with the repo before release.

  newtab-update
        The real update path, as in probe_cursor.py's update probes. The LIVE package
        (--previous, the zip of the crx from Google's update server) is unpacked in a
        temp folder, and two notes are written through its own New Tab page by typing
        into it. Then this build's files replace it in the same folder and the extension
        is reloaded as chrome://extensions does, so onInstalled fires with reason
        "update". After that, this build's notes page must list both titles, open each
        note with its text, and the New Tab page must still be Notes. DEFECT on 1.0.47.

Usage: python locked.py probe_notes_update.py --previous <live-1.0.42.zip> [--use <build>]
"""
from __future__ import annotations

import argparse
import shutil
import sys
import tempfile
import time
import zipfile
from pathlib import Path

from common import REPO, browser, display_name, extension_id
from sweep import chrome_verdict

EXT = REPO / "productivity" / "lovespark-notes"
NOTES = [("Groceries for Sunday", "oat milk, strawberries, rice"),
         ("Plot idea", "a lighthouse keeper who collects lost radio signals")]


def raced(fn: str) -> str:
    return "(arg) => Promise.race([Promise.resolve((" + fn + ")(arg)), new Promise(r => setTimeout(() => r('timeout'), 10000))])"


def report(name, verdict, detail):
    print(f"{verdict:7s} {name}: {detail}", flush=True)


def write_notes_live(ctx, ext_id):
    page = ctx.new_page()
    page.goto(f"chrome-extension://{ext_id}/newtab.html", wait_until="load")
    page.wait_for_timeout(800)
    for title, text in NOTES:
        page.click("#fabNew")
        page.wait_for_timeout(300)
        page.fill("#editorTitle", title)
        page.fill("#editorContent", text)
        page.wait_for_timeout(1200)  # the live page saves on a debounce
    page.close()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("names", nargs="*")
    ap.add_argument("--previous", required=True, type=Path)
    ap.add_argument("--use", type=Path)
    a = ap.parse_args()
    ext = (a.use or EXT).resolve()
    name = "newtab-update"
    with tempfile.TemporaryDirectory(prefix="ls-notes-upd-") as tmp:
        live = Path(tmp) / "live"
        with zipfile.ZipFile(a.previous) as z:
            z.extractall(live)
        shutil.rmtree(live / "_metadata", ignore_errors=True)  # store signature; unpacked loading refuses it
        with browser(live) as (ctx, _):
            # the New Tab edition has no service worker: take the id from chrome://extensions
            ext_id = extension_id(ctx, 3) or chrome_verdict(ctx, display_name(live)).get("id")
            old_sw = ctx.service_workers[0] if ctx.service_workers else None
            write_notes_live(ctx, ext_id)
            check = ctx.new_page()
            check.goto(f"chrome-extension://{ext_id}/newtab.html", wait_until="load")
            before = check.evaluate("() => chrome.storage.local.get(null).then(s => Object.keys(s).sort())")
            old_version = check.evaluate("() => chrome.runtime.getManifest().version")
            check.close()
            for child in live.iterdir():
                shutil.rmtree(child) if child.is_dir() else child.unlink()
            for child in ext.iterdir():
                if child.name in ("tests", "node_modules") or child.name.startswith("."):
                    continue
                (shutil.copytree if child.is_dir() else shutil.copy2)(child, live / child.name)
            old_workers = {id(w) for w in ctx.service_workers}
            mgr = ctx.new_page()
            mgr.goto("chrome://extensions", timeout=10000)
            mgr.evaluate(raced("() => new Promise(r => chrome.developerPrivate.updateProfileConfiguration({inDeveloperMode: true}, r))"))
            mgr.evaluate(raced("(id) => new Promise(r => chrome.developerPrivate.reload(id, {failQuietly: false}, r))"), ext_id)
            info, end = None, time.time() + 15
            while time.time() < end:
                info = mgr.evaluate(raced("(id) => new Promise(r => chrome.developerPrivate.getExtensionInfo(id, i => r(i && [i.version, i.state])))"), ext_id)
                if info and info[0] != old_version and any(id(w) not in old_workers for w in ctx.service_workers):
                    break
                time.sleep(0.3)
            mgr.close()
            if not info or info[0] == old_version:
                report(name, "SKIP", f"after the reload Chromium reports {info} (was {old_version})")
                return 3
            time.sleep(2.0)  # onInstalled
            page = ctx.new_page()
            page.goto(f"chrome-extension://{ext_id}/app/app.html", wait_until="load")
            page.wait_for_timeout(1500)
            body = page.inner_text("body")
            problems, seen = [], []
            for title, text in NOTES:
                if title not in body:
                    problems.append(f"'{title}' not listed")
                    continue
                page.get_by_text(title, exact=True).first.click()
                page.wait_for_timeout(600)
                got = page.input_value("#noteContent")
                seen.append(f"{title!r}: {got[:30]!r}")
                if got.strip() != text:
                    problems.append(f"'{title}' opens with {got[:40]!r}, not its text")
            page.close()
            # page-snapshot: store 1.0.49 has no `alarms`, so the open page must take the
            # 2-minute version snapshots (app.js startSnapshotTimer). Fake clock, one edit,
            # 2 min 5 s forward: a version with the edit must be saved.
            sp = ctx.new_page()
            sp.clock.install()
            sp.goto(f"chrome-extension://{ext_id}/app/app.html", wait_until="load")
            sp.wait_for_timeout(1500)
            sp.get_by_text(NOTES[0][0], exact=True).first.click()
            sp.wait_for_timeout(400)
            edit = NOTES[0][1] + ", and bread"
            sp.fill("#noteContent", edit)
            sp.clock.fast_forward("02:05")
            sp.wait_for_timeout(800)
            versions = sp.evaluate("""(t) => chrome.storage.local.get(null).then(s => Object.entries(s)
                .filter(([k]) => k.startsWith('versions_')).flatMap(([, v]) => v).map(x => x.content)
                .filter(c => c === t).length)""", edit)
            sp.close()
            if not versions:
                problems.append("no version snapshot saved 2 minutes after an edit (page timer)")
            seen.append(f"snapshots with the edit: {versions}")
            nt = ctx.new_page()
            newtab_url = ""
            try:
                nt.goto("chrome://newtab", wait_until="load", timeout=10000)
                nt.wait_for_timeout(800)
                newtab_url = nt.url
            except Exception as e:  # noqa: BLE001
                newtab_url = f"error {e}"[:80]
            nt.close()
            if ext_id not in newtab_url:
                problems.append(f"New Tab is no longer Notes ({newtab_url[:60]})")
    detail = f"{old_version} -> {info[0]}; live keys {before}; opened {seen}; new tab {newtab_url[:60]}"
    report(name, "DEFECT" if problems else "OK", ("; ".join(problems) + " | " if problems else "") + detail)
    return 0


if __name__ == "__main__":
    sys.exit(main())
