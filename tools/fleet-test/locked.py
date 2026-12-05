"""Run one fleet-test script under the machine-wide test lock.

Two kinds of run:
  measuring   (a benchmark, anything whose result is a time or a CPU share) runs
              ALONE: numbers taken while another browser is busy mean nothing.
  functional  (a probe that answers DEFECT / OK, or a sweep run for its counts) may
              run beside other functional runs, up to SLOTS at once, and never beside
              a measuring run.

A run is measuring when its command line mentions perf, bench or cost, or when
--exclusive is the first argument; otherwise it is functional. A measuring run that is
waiting stops new functional runs from starting, so it cannot be starved.

The sweep's counts (errors, overlaps, small targets, gate) are the same either way. Its
timing columns (load ms, idle %) are only measurements when the sweep is run with
--exclusive; the sweep that goes into a report is run that way.

Usage:  python locked.py probes.py popup-blocker
        python locked.py sweep.py privacy/lovespark-adblock --out out/adblock
        python locked.py --exclusive sweep.py --out out/report
"""
from __future__ import annotations

import fcntl
import os
import re
import subprocess
import sys
import tempfile

SLOTS = 3
MEASURING = re.compile(r"perf|bench|cost", re.I)


def is_measuring(argv: list[str]) -> bool:
    return any(MEASURING.search(os.path.basename(a)) for a in argv)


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
            sys.exit(subprocess.call([sys.executable, *argv]))
        fcntl.flock(lock, fcntl.LOCK_SH)
        fcntl.flock(gate, fcntl.LOCK_UN)
        slots = [open(os.path.join(tmp, f"lovespark-fleet-test.slot{i}"), "a") for i in range(SLOTS)]
        for slot in slots:                        # a free slot if there is one
            try:
                fcntl.flock(slot, fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            except OSError:
                continue
        else:                                     # all taken: wait for one of them
            fcntl.flock(slots[os.getpid() % SLOTS], fcntl.LOCK_EX)
        sys.exit(subprocess.call([sys.executable, *argv]))
