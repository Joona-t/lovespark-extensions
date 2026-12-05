"""Does a folder in the repo reproduce a store package?

Compares a package zip with an extension folder:
  DIFF     file is in both, content differs
  MISSING  file is in the zip, not in the folder
  (files only in the folder are listed with --extra; tests, docs and source
   assets live in the folder and are not shipped, so they are not a failure)

Exit code 0 when every file of the zip is in the folder with identical bytes.

Usage:  python package_parity.py <package.zip> <extension folder> [--extra]
"""
from __future__ import annotations

import hashlib
import sys
import zipfile
from pathlib import Path


def main() -> int:
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if len(args) != 2:
        print(__doc__)
        return 2
    zpath, folder = Path(args[0]), Path(args[1])
    bad = 0
    with zipfile.ZipFile(zpath) as z:
        names = [n for n in z.namelist() if not n.endswith("/")]
        for n in sorted(names):
            f = folder / n
            if not f.is_file():
                print(f"MISSING  {n}")
                bad += 1
            elif hashlib.sha256(f.read_bytes()).digest() != hashlib.sha256(z.read(n)).digest():
                print(f"DIFF     {n}")
                bad += 1
        if "--extra" in sys.argv:
            shipped = set(names)
            for f in sorted(p for p in folder.rglob("*") if p.is_file()):
                rel = f.relative_to(folder).as_posix()
                if rel not in shipped and not rel.startswith("."):
                    print(f"EXTRA    {rel}")
    print(f"{len(names)} files in the package, {bad} not reproduced by {folder.name}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
