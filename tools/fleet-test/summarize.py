"""Print a readable table from a sweep.json (see sweep.py).

Usage:  python summarize.py out/sweep/sweep.json > sweep-summary.txt
"""
from __future__ import annotations

import json
import sys


def main(path: str) -> None:
    d = json.load(open(path))
    b = d["baseline"]["heavy.html"]
    print(f"baseline, heavy page, no extension: {b['dom']['nodes']} nodes, load {b['load_main_ms']} ms main thread, "
          f"heap {b['heap_mb']} MB, idle {b['idle_main_pct']}% main thread\n")
    cols = ["pages", "console", "failed", "exceptions", "overlaps", "small", "unnamed", "sideways", "clipped", "no_mascot", "case", "gate"]
    print(f"{'extension':34s} {'ver':8s} load " + " ".join(f"{c:>9s}" for c in cols) + "   heavy page: +heap MB  +listeners  idle %")
    notes = []
    for r in d["results"]:
        pages = r["pages"]
        n = lambda k: sum(len(p.get(k) or []) for p in pages.values())
        row = {
            "pages": len(pages),
            "console": n("console_errors"),
            "failed": n("failed_requests"),
            "exceptions": n("exceptions"),
            "overlaps": n("overlaps"),
            "small": n("small_targets"),
            "unnamed": n("unnamed_controls"),
            "sideways": sum(1 for p in pages.values() if p.get("sideways_scroll")),
            "clipped": n("clipped_text"),
            "no_mascot": sum(1 for p in pages.values() if p.get("mascot") is False),
            "case": len(r.get("asset_case_errors") or []),
            "gate": len((r.get("commit_gate") or {}).get("fail") or []),
        }
        c = r["chrome"]
        ok = "ok" if c.get("loaded") and not (c.get("manifest_errors") or c.get("install_warnings") or c.get("runtime_errors")) else "WARN"
        h = (r.get("content") or {}).get("heavy.html")
        tail = f"   {h['added_heap_mb']:+8.2f}  {h['added_listeners']:+10d}  {h['idle_main_pct']:6.2f}" if h else "   (no content script on ordinary pages)"
        print(f"{r['slug']:34s} {r['version']:8s} {ok:4s} " + " ".join(f"{row[k]:9d}" for k in cols) + tail)
        for k, p in pages.items():
            if p.get("open_error"):
                notes.append(f"{r['slug']} {k}: could not be opened as a tab ({p['open_error'].splitlines()[0][:70]})")
            for o in p.get("overlaps") or []:
                notes.append(f"{r['slug']} {k}: overlap {o}")
            if p.get("sideways_scroll"):
                notes.append(f"{r['slug']} {k}: scrolls sideways, content {p['size'][0]} px wide")
            if p.get("is_popup") and p.get("size") and (p["size"][0] > 360 or p["size"][1] > 600):
                notes.append(f"{r['slug']} {k}: popup content {p['size'][0]}x{p['size'][1]} px")
            if p.get("mascot") is False:
                notes.append(f"{r['slug']} {k}: no mascot image")
        for g in (r.get("commit_gate") or {}).get("fail") or []:
            notes.append(f"{r['slug']}: commit gate (ls-check) fails {g}")
        for a in r.get("asset_case_errors") or []:
            notes.append(f"{r['slug']}: file name case: {a}")
    print("\nnotes")
    for x in notes:
        print("  " + x)


if __name__ == "__main__":
    main(sys.argv[1])
