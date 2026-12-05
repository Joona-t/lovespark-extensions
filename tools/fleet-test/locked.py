"""Run one fleet-test script under the machine-wide test lock.

Two kinds of run:
  measuring   (a benchmark, anything whose result is a time or a CPU share) runs
              ALONE: numbers taken while another browser is busy mean nothing.
  functional  (a probe that answers DEFECT / OK, or a sweep run for its counts) may
              run beside other functional runs, up to SLOTS at once, and never beside
              a measuring run.

A run is measuring when its script's name mentions perf, bench or cost, or when
--exclusive is the first argument; otherwise it is functional. A measuring run that is
waiting stops new functional runs from starting, so it cannot be starved.

The sweep's counts (errors, overlaps, small targets, gate) are the same either way. Its
timing columns (load ms, idle %) are only measurements when the sweep is run with
--exclusive; the sweep that goes into a report is run that way.

A run that outlives LOVESPARK_TEST_TIMEOUT seconds (default 2700; 0 turns the limit off,
for a full-fleet sweep) is stopped with its browsers and exits 124.

Usage:  python locked.py probes.py popup-blocker
        python locked.py sweep.py privacy/lovespark-adblock --out out/adblock
        python locked.py --exclusive sweep.py --out out/report
"""
from __future__ import annotations

import fcntl
import os
import re
import signal
import subprocess
import sys
import tempfile
import time

SLOTS = 3
DEFAULT_TIMEOUT_S = 2700   # 45 minutes: longer than any probe or chunked sweep takes
MEASURING = re.compile(r"perf|bench|cost", re.I)


def is_measuring(argv: list[str]) -> bool:
    """By the script's name only. Until 2026-12-05 every argument was searched, so a
    sweep that named the folder lovespark-hyperfocus-guard ("perf") ran as a measuring
    run and held every probe behind it for a quarter of an hour.

    >>> is_measuring(["cursor_perf.py", "--runs", "5"])
    True
    >>> is_measuring(["sweep.py", "neurodivergent/lovespark-hyperfocus-guard"])
    False
    >>> is_measuring([])
    False
    """
    return bool(argv) and bool(MEASURING.search(os.path.basename(argv[0])))


def run(argv: list[str]) -> int:
    """Run the script in its own process group and stop the whole group (browsers
    included) if it outlives the time limit, so a hung run cannot hold the queue."""
    limit = float(os.environ.get("LOVESPARK_TEST_TIMEOUT", DEFAULT_TIMEOUT_S))
    proc = subprocess.Popen([sys.executable, *argv], start_new_session=True)
    try:
        return proc.wait(timeout=limit or None)
    except subprocess.TimeoutExpired:
        print(f"locked.py: stopped after {limit:.0f} s (LOVESPARK_TEST_TIMEOUT; 0 turns the limit off): "
              + " ".join(argv), file=sys.stderr, flush=True)
        try:
            os.killpg(proc.pid, signal.SIGTERM)
            proc.wait(timeout=10)
        except (ProcessLookupError, subprocess.TimeoutExpired):
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
        return 124
    except KeyboardInterrupt:
        try:
            os.killpg(proc.pid, signal.SIGTERM)
        except ProcessLookupError:
            pass
        return 130


if __name__ == "__main__":
    argv = sys.argv[1:]
    exclusive = bool(argv) and argv[0] == "--exclusive"
    if exclusive:
        argv = argv[1:]
    exclusive = exclusive or is_measuring(argv)
    tmp = tempfile.gettempdir()
    # Opened for append: an older copy of this script that is still waiting on the same
    # file keeps working (it takes the main lock exclusively, which is still correct).
    with open(os.path.join(tmp, "lovespark-fleet-test.gate"), "a") as gate, \
            open(os.path.join(tmp, "lovespark-fleet-test.lock"), "a") as lock:
        fcntl.flock(gate, fcntl.LOCK_EX)          # one at a time through the gate
        if exclusive:
            fcntl.flock(lock, fcntl.LOCK_EX)      # wait for every running test to end
            fcntl.flock(gate, fcntl.LOCK_UN)
            sys.exit(run(argv))
        fcntl.flock(lock, fcntl.LOCK_SH)
        fcntl.flock(gate, fcntl.LOCK_UN)
        slots = [open(os.path.join(tmp, f"lovespark-fleet-test.slot{i}"), "a") for i in range(SLOTS)]
        # Take whichever slot frees first. (Waiting on one fixed slot let six runs queue
        # for 10 minutes behind a single hung probe while the other two slots sat empty.)
        while True:
            for slot in slots:
                try:
                    fcntl.flock(slot, fcntl.LOCK_EX | fcntl.LOCK_NB)
                    break
                except OSError:
                    continue
            else:
                time.sleep(0.5)
                continue
            break
        sys.exit(run(argv))
