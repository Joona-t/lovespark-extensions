"""Run one fleet-test script while holding a machine-wide lock, so that several
sessions testing at once take turns (headless Chromium runs are CPU-heavy and
timings from two at once mean nothing).

Usage:  python locked.py probes.py popup-blocker
        python locked.py sweep.py privacy/lovespark-adblock --out out/adblock
"""
from __future__ import annotations

import fcntl
import os
import subprocess
import sys
import tempfile

if __name__ == "__main__":
    lock_path = os.path.join(tempfile.gettempdir(), "lovespark-fleet-test.lock")
    with open(lock_path, "w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        sys.exit(subprocess.call([sys.executable, *sys.argv[1:]]))
