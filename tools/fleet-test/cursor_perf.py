"""What does the cursor pack cost? CPU and memory, headless, against no extension.

For each case (extension build x cursor pack) and each page, the same script runs:
  load the page, settle, then  idle 8 s  and  mouse moving 8 s (60 moves a second,
  a fixed path over text, links and buttons).
Measured per phase:
  main_cpu   main-thread busy seconds per second of wall time (CDP TaskDuration);
             this is the number CPU throttling scales, so "x4" stands in for a PC
             whose single core is four times slower.
  style      seconds spent recalculating style, and how many recalcs
  all_cpu    CPU seconds across every Chromium process (ps), all threads
  rss_mb     resident memory of every Chromium process after the phase
  heap_mb    JS heap of the page's renderer

Limits, stated so nobody reads more into it: headless Chromium draws no real mouse
cursor, so the operating system's cost of swapping the cursor bitmap is not in these
numbers; and CPU throttling slows the main thread only, not the GPU.

Usage:
  python cursor_perf.py --case none --case "store-1.1.41=<dir>" \
      --case "store-1.1.41+bubble=<dir>::bubble-boba-emoji" --runs 3 --out result.json
"""
from __future__ import annotations

import argparse
import json
import math
import statistics
import time
from pathlib import Path

from common import browser, extension_id, fixture_server, process_table, service_worker

PHASE_S = 8.0
PAGES = ["small.html", "heavy.html"]  # --page narrows this


def metrics(cdp) -> dict:
    return {m["name"]: m["value"] for m in cdp.send("Performance.getMetrics")["metrics"]}


def procs(profile: str) -> dict:
    rows = process_table(profile)
    return {
        "cpu_s": sum(r["cpu_s"] for r in rows),
        "rss_mb": sum(r["rss_mb"] for r in rows),
        "n": len(rows),
        "ext_rss_mb": sum(r["rss_mb"] for r in rows if r["kind"] == "extension"),
    }


def move_mouse(page, seconds: float):
    """A fixed Lissajous path across the viewport at about 60 moves a second."""
    w, h = page.viewport_size["width"], page.viewport_size["height"]
    t0 = time.perf_counter()
    i = 0
    while True:
        t = time.perf_counter() - t0
        if t >= seconds:
            return i
        x = w / 2 + (w / 2 - 40) * math.sin(t * 1.7)
        y = h / 2 + (h / 2 - 40) * math.sin(t * 2.3)
        page.mouse.move(x, y)
        i += 1
        nxt = t0 + i / 60
        d = nxt - time.perf_counter()
        if d > 0:
            time.sleep(d)


def phase(page, cdp, profile, kind: str) -> dict:
    m0, p0, w0 = metrics(cdp), procs(profile), time.perf_counter()
    moves = 0
    if kind == "idle":
        page.wait_for_timeout(PHASE_S * 1000)
    else:
        moves = move_mouse(page, PHASE_S)
    wall = time.perf_counter() - w0
    m1, p1 = metrics(cdp), procs(profile)
    return {
        "wall_s": round(wall, 2),
        "moves": moves,
        "main_cpu": round((m1["TaskDuration"] - m0["TaskDuration"]) / wall, 4),
        "script": round((m1["ScriptDuration"] - m0["ScriptDuration"]) / wall, 4),
        "style": round((m1["RecalcStyleDuration"] - m0["RecalcStyleDuration"]) / wall, 4),
        "style_count": int(m1["RecalcStyleCount"] - m0["RecalcStyleCount"]),
        "layout": round((m1["LayoutDuration"] - m0["LayoutDuration"]) / wall, 4),
        "all_cpu": round((p1["cpu_s"] - p0["cpu_s"]) / wall, 4),
        "rss_mb": round(p1["rss_mb"], 1),
        "ext_rss_mb": round(p1["ext_rss_mb"], 1),
        "heap_mb": round(m1["JSHeapUsedSize"] / 1e6, 2),
        "nodes": int(m1["Nodes"]),
        "procs": p1["n"],
    }


def run_case(ext_dir: Path | None, pack: str | None, base: str, throttle: int) -> dict:
    out = {}
    with browser(ext_dir) as (ctx, profile):
        if ext_dir is not None:
            assert extension_id(ctx), "extension did not load"
            if pack:
                # The extension writes its default pack on install, a moment after start.
                # Wait for that write, or it lands after ours and puts the default back
                # (this race made 3 of 6 "animated" runs measure the static default pack).
                sw = service_worker(ctx)
                sw.evaluate(
                    """async p => {
                        for (let i = 0; i < 50; i++) {
                            const s = await chrome.storage.local.get('lovesparkCursorPack');
                            if (typeof s.lovesparkCursorPack === 'string') break;
                            await new Promise(r => setTimeout(r, 100));
                        }
                        await chrome.storage.local.set({lovesparkCursorEnabled: true, lovesparkCursorPack: p});
                    }""",
                    pack,
                )
        for name in PAGES:
            page = ctx.new_page()
            cdp = ctx.new_cdp_session(page)
            cdp.send("Performance.enable")
            t0 = time.perf_counter()
            page.goto(f"{base}/{name}", wait_until="load")
            load_ms = (time.perf_counter() - t0) * 1000
            if throttle > 1:
                cdp.send("Emulation.setCPUThrottlingRate", {"rate": throttle})
            page.mouse.move(200, 200)
            page.wait_for_timeout(2500)
            applied = page.evaluate(
                "() => (getComputedStyle(document.body).cursor.match(/cursors\\/[^\"]+/) || ['auto'])[0]"
            )
            if pack:
                assert pack in applied, f"asked for {pack}, page shows {applied}"
            out[name] = {
                "load_ms": round(load_ms),
                "body_cursor": applied,
                "idle": phase(page, cdp, profile, "idle"),
                "moving": phase(page, cdp, profile, "moving"),
            }
            page.close()
    return out


def parse_case(spec: str):
    if spec == "none":
        return "none", None, None
    label, rest = spec.split("=", 1)
    path, _, pack = rest.partition("::")
    return label, Path(path).resolve(), (pack or None)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--case", action="append", required=True)
    ap.add_argument("--runs", type=int, default=3)
    ap.add_argument("--throttle", type=int, action="append")
    ap.add_argument("--out", default="cursor-perf.json")
    ap.add_argument("--page", action="append", help="fixture page(s) to use; default both")
    a = ap.parse_args()
    if a.page:
        PAGES[:] = a.page
    throttles = a.throttle or [1, 4]
    results = []
    with fixture_server() as base:
        for run in range(a.runs):
            for spec in a.case:  # cases interleaved inside each run, so drift hits all alike
                label, path, pack = parse_case(spec)
                for th in throttles:
                    r = run_case(path, pack, base, th)
                    results.append({"case": label, "pack": pack, "throttle": th, "run": run, "pages": r})
                    print(f"run {run} {label:28s} x{th}  " + "  ".join(
                        f"{p.split('.')[0]}: idle {v['idle']['main_cpu']*100:5.1f}% moving {v['moving']['main_cpu']*100:5.1f}%"
                        for p, v in r.items()), flush=True)
    Path(a.out).write_text(json.dumps(results, indent=1))

    # summary: median and range across runs
    print("\ncase                         thr page   phase   main_cpu% (min-max)   style% recalcs  all_cpu%  rss_mb  heap_mb")
    keys = sorted({(r["case"], r["throttle"]) for r in results}, key=lambda k: (k[1], k[0]))
    for case, th in keys:
        rs = [r for r in results if r["case"] == case and r["throttle"] == th]
        for pg in PAGES:
            for ph in ("idle", "moving"):
                v = [r["pages"][pg][ph] for r in rs]
                med = lambda k: statistics.median(x[k] for x in v)
                mc = [x["main_cpu"] * 100 for x in v]
                print(f"{case:28s} x{th}  {pg.split('.')[0]:6s} {ph:7s} {statistics.median(mc):6.1f} ({min(mc):.1f}-{max(mc):.1f})"
                      f"      {med('style')*100:6.1f} {med('style_count'):7.0f}  {med('all_cpu')*100:7.1f}  {med('rss_mb'):6.0f}  {med('heap_mb'):6.2f}")


if __name__ == "__main__":
    main()
