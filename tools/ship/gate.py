"""The ship gate: every check that must pass before a package is uploaded.

Each check returns (ok, reason). A failed check HOLDS the release for Joona;
nothing here ever changes a store item. Reads tools/fleet-test/store-items.json
(read-only) and the extension folder. State lives in tools/ship/state/
(git-ignored): releases.jsonl, submissions.jsonl, rejected.json, skips.jsonl,
evidence/<folder>.json. The package itself is built by tools/build/package.py.
"""

from __future__ import annotations

import fnmatch
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import zipfile
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path, PurePosixPath

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "build"))
import package as builder  # noqa: E402  tools/build/package.py: the one package definition

Result = tuple[bool, str]

WEEKLY_CAP = 3
WINDOW = timedelta(days=7)


# ----------------------------------------------------------------- registry

def load_registry(path: Path) -> list[dict]:
    return json.loads(Path(path).read_text())["items"]


def item_key(item: dict) -> str:
    return item.get("store_id") or f"folder:{item.get('folder')}"


def find_item(items: list[dict], ref: str) -> dict | None:
    """Look an item up by store id, repo-relative folder or store name."""
    ref_n = ref.strip().rstrip("/")
    for it in items:
        if ref_n and ref_n in (it.get("store_id"), it.get("folder"), it.get("store_name")):
            return it
    return None


def approved_name(item: dict) -> str:
    return item.get("approved_name") or item.get("store_name") or ""


def check_shippable(item: dict | None) -> Result:
    if item is None:
        return False, "folder is not in the registry (store-items.json)"
    if not item.get("store_id"):
        return False, f"{item.get('store_name')!r} has store_id null: not shippable yet"
    return True, f"registry item {item['store_id']}"


# ------------------------------------------------------------------ versions

def parse_version(v: str) -> tuple[int, ...]:
    """Chrome manifest version: 1 to 4 dot-separated integers, 0..65535."""
    parts = str(v).strip().split(".")
    if not 1 <= len(parts) <= 4 or not all(p.isdigit() for p in parts):
        raise ValueError(f"not a Chrome version: {v!r}")
    nums = tuple(int(p) for p in parts)
    if any(n > 65535 for n in nums):
        raise ValueError(f"version part over 65535: {v!r}")
    return nums + (0,) * (4 - len(nums))


def version_gt(a: str, b: str) -> bool:
    return parse_version(a) > parse_version(b)


def max_version(versions: list[str]) -> str | None:
    vs = [v for v in versions if v]
    return max(vs, key=parse_version) if vs else None


def bump_version(v: str) -> str:
    """1.1.41 -> 1.1.42; used for rollback's newVersion."""
    parts = str(v).split(".")
    parts[-1] = str(int(parts[-1]) + 1)
    return ".".join(parts)


def live_version(item: dict, status: dict | None) -> tuple[str | None, str]:
    """Highest version the store knows (published or submitted), from
    fetchStatus when given, else the registry's store_version."""
    if status:
        vs = []
        for key in ("publishedItemRevisionStatus", "submittedItemRevisionStatus"):
            for ch in (status.get(key) or {}).get("distributionChannels") or []:
                if ch.get("crxVersion"):
                    vs.append(ch["crxVersion"])
        if vs:
            return max_version(vs), "fetchStatus"
    return item.get("store_version"), "registry"


def check_version(manifest: dict, item: dict, status: dict | None) -> Result:
    new = manifest.get("version")
    live, source = live_version(item, status)
    try:
        parse_version(new)
    except (ValueError, TypeError) as e:
        return False, f"manifest version invalid: {e}"
    if not live:
        return False, "no live version known (fetchStatus and registry both empty)"
    if not version_gt(new, live):
        return False, f"version {new} is not higher than live {live} ({source})"
    return True, f"version {new} > live {live} ({source})"


def check_store_state(status: dict | None) -> Result:
    """No upload over a pending review, a takedown or a warning."""
    if status is None:
        return True, "fetchStatus not read (offline)"
    sub = (status.get("submittedItemRevisionStatus") or {}).get("state")
    if sub == "PENDING_REVIEW":
        return False, "a submission is already PENDING_REVIEW"
    if status.get("takenDown"):
        return False, "item is taken down: dashboard first"
    if status.get("warned"):
        return False, "item has a policy warning: dashboard first"
    return True, f"store state ok (submitted={sub}, published="\
                 f"{(status.get('publishedItemRevisionStatus') or {}).get('state')})"


# ---------------------------------------------------------------------- name

def resolve_name(folder: Path, manifest: dict) -> str:
    """Manifest name, resolved through _locales when it is __MSG_x__.
    Chrome looks message names up case-insensitively."""
    name = manifest.get("name", "")
    m = re.fullmatch(r"__MSG_(\w+)__", name)
    if not m:
        return name
    key = m.group(1).lower()
    for loc in dict.fromkeys([manifest.get("default_locale"), "en"]):
        if not loc:
            continue
        f = folder / "_locales" / loc / "messages.json"
        if f.is_file():
            msgs = json.loads(f.read_text(encoding="utf-8"))
            for k, v in msgs.items():
                if k.lower() == key and isinstance(v, dict):
                    return v.get("message", "")
    return name


def check_name(folder: Path, manifest: dict, item: dict) -> Result:
    got = resolve_name(folder, manifest)
    want = approved_name(item)
    if got != want:
        return False, f"name {got!r} is not the approved name {want!r}"
    return True, f"name {got!r} approved"


# --------------------------------------------------------------- permissions

def _split_pattern(p: str):
    m = re.fullmatch(r"(\*|https?|wss?|file|ftp|urn|chrome-extension)://([^/]*)(/.*)?", p)
    if not m:
        return None
    return m.group(1), m.group(2), m.group(3) or "/"


def pattern_covers(old: str, new: str) -> bool:
    """True when every URL matched by `new` is also matched by `old`.
    Conservative: when unsure, answers False (which holds the release)."""
    if old == new or old == "<all_urls>":
        return True
    if new == "<all_urls>":
        return False
    o, n = _split_pattern(old), _split_pattern(new)
    if not o or not n:
        return False
    (os_, oh, op), (ns, nh, np_) = o, n
    if os_ != ns and not (os_ == "*" and ns in ("http", "https", "ws", "wss")):
        return False
    if oh != nh:
        if oh == "*":
            pass
        elif oh.startswith("*."):
            base = oh[2:]
            nb = nh[2:] if nh.startswith("*.") else nh
            if not (nb == base or nb.endswith("." + base)):
                return False
        else:
            return False
    # Path: old's glob must match new's path literally (new's own * treated as text).
    return fnmatch.fnmatchcase(np_, op) if "*" in op else op == np_


def _perm_sets(manifest: dict) -> dict[str, list[str]]:
    hosts = list(manifest.get("host_permissions") or [])
    api = []
    for p in manifest.get("permissions") or []:
        (hosts if ("://" in p or p == "<all_urls>") else api).append(p)
    opt_hosts = list(manifest.get("optional_host_permissions") or [])
    opt_api = []
    for p in manifest.get("optional_permissions") or []:
        (opt_hosts if ("://" in p or p == "<all_urls>") else opt_api).append(p)
    matches = []
    for cs in manifest.get("content_scripts") or []:
        matches += cs.get("matches") or []
    war = []
    for w in manifest.get("web_accessible_resources") or []:
        if isinstance(w, dict):
            war += w.get("matches") or []
    return {"permissions": api, "host_permissions": hosts,
            "optional_permissions": opt_api, "optional_host_permissions": opt_hosts,
            "content_scripts.matches": matches,
            "web_accessible_resources.matches": war}


# Keys that decide the install warnings Chrome shows; the warnings evidence is keyed on them.
WARNING_KEYS = ("permissions", "optional_permissions", "host_permissions",
                "optional_host_permissions", "content_scripts", "web_accessible_resources",
                "externally_connectable", "chrome_url_overrides", "devtools_page")


def warning_manifest(m: dict) -> dict:
    """The part of a manifest that decides its install warnings (what
    tools/fleet-test/perm_warnings.py hands to Chromium)."""
    out = {"manifest_version": m.get("manifest_version", 3), "name": "x", "version": m.get("version", "1")}
    for k in WARNING_KEYS:
        if k in m:
            out[k] = m[k]
    return out


def warning_digest(new: dict, previous: dict) -> str:
    w = lambda m: {k: v for k, v in warning_manifest(m).items() if k not in ("name", "version")}
    return sha256(json.dumps([w(new), w(previous)], sort_keys=True).encode())


def warnings_evidence_path(state: Path, folder_rel: str) -> Path:
    return Path(state) / "evidence" / (folder_rel.strip("/").replace("/", "__") + ".warnings.json")


def check_warnings_evidence(state: Path, folder_rel: str, new: dict, previous: dict) -> Result:
    """A manifest wider than the previous package key by key can still add no install
    warning (a host already reached by a content script; alarms, contextMenus or
    unlimitedStorage, which show none). Only a warning users have not accepted disables
    the extension on update, and only Chromium computes warnings: passes when
    perm_warnings.py recorded, for exactly these two manifests, that none is added."""
    f = warnings_evidence_path(state, folder_rel)
    if not f.is_file():
        return False, f"no recorded warning comparison ({f.name}; run tools/fleet-test/perm_warnings.py)"
    rec = json.loads(f.read_text())
    if rec.get("digest") != warning_digest(new, previous):
        return False, "the recorded warning comparison was for other manifests: run perm_warnings.py again"
    if rec.get("added"):
        return False, f"Chromium shows new install warnings: {rec['added']} (users would be disabled until they accept)"
    return True, f"no new install warning per Chromium (live {rec.get('live_warnings')})"


def check_permissions(new: dict, previous: dict | None) -> Result:
    if previous is None:
        return False, "no previous package to compare permissions against"
    a, b = _perm_sets(new), _perm_sets(previous)
    wider = []
    for key in a:
        for p in a[key]:
            if key.endswith("permissions") and not key.endswith("host_permissions"):
                if p not in b[key]:
                    wider.append(f"{key}: +{p}")
            elif not any(pattern_covers(o, p) for o in b[key]):
                wider.append(f"{key}: +{p}")
    if wider:
        return False, "wider than the previous package (HOLD for Joona): " + "; ".join(wider)
    return True, "permissions not wider than the previous package"


def check_justified(new: dict, previous: dict | None, item: dict) -> Result:
    """Every API permission the store item has not had before needs a written
    justification on the dashboard's Privacy tab. The API cannot set it, and without it
    publish fails with INVALID_ITEM_METADATA after the upload (Notes 1.0.48,
    2026-12-06: +alarms, +contextMenus, +unlimitedStorage). Passes when each new one is
    listed in the registry item's `justified_permissions`, which is written once the
    justification is saved on the dashboard."""
    if previous is None:
        return True, "no previous package (first upload: the dashboard asks for every justification)"
    old = set(previous.get("permissions", []))
    done = set(item.get("justified_permissions", []))
    need = [p for p in new.get("permissions", []) if p not in old and p not in done]
    if need:
        return False, ("the dashboard Privacy tab needs a justification for "
                       + ", ".join(need) + " (the API cannot set it; publish would fail with "
                       "INVALID_ITEM_METADATA). Save it there, then add it to `justified_permissions` "
                       "in tools/fleet-test/store-items.json")
    return True, "no new API permission without a dashboard justification"


def read_previous_manifest(path: Path) -> dict:
    """Previous package given as a .zip, a folder, or a manifest.json."""
    path = Path(path)
    if path.is_dir():
        path = path / "manifest.json"
    if path.suffix == ".zip":
        with zipfile.ZipFile(path) as z:
            return json.loads(z.read("manifest.json"))
    return json.loads(path.read_text(encoding="utf-8"))


# ------------------------------------------------------------ package files
#
# What goes into the package is decided in ONE place: tools/build/package.py.
# One rule, in order:
#   1. a file ships when the manifest, a shipped page/stylesheet/script, the
#      folder's package-include.txt, or an include glob (registry `ship_include`,
#      `--include`) reaches it, unless it is a never-shipped dev file (tests,
#      docs, *.md, dotfiles, zips, _metadata, ...);
#   2. every other file must be acknowledged by an exclude glob (registry
#      `ship_exclude`, `--exclude`) or the release is held: extensions build
#      paths at run time (the cursor pack loads `css/${pack}.css`), so "not
#      reached" does not prove "not needed".
# The gate adds safety scans the builder does not do (secret files and tokens,
# absolute home paths) over the builder's own file list.

SECRET_NAMES = re.compile(
    r"(^\.env(\..*)?$|\.pem$|\.key$|\.p12$|\.pfx$|\.keystore$|^id_(rsa|dsa|ecdsa|ed25519)$|"
    r"^credentials(\..*)?\.json$|service[-_]?account.*\.json$|^\.npmrc$|^\.netrc$|\.crx$)", re.I)
SECRET_CONTENT = [
    (re.compile(rb"-----BEGIN [A-Z ]*PRIVATE KEY-----"), "private key"),
    (re.compile(rb'"private_key"\s*:'), "service-account key"),
    (re.compile(rb"AIza[0-9A-Za-z_\-]{35}"), "Google API key"),
    (re.compile(rb"ya29\.[0-9A-Za-z_\-]{20,}"), "Google access token"),
    (re.compile(rb"gh[pousr]_[0-9A-Za-z]{30,}"), "GitHub token"),
    (re.compile(rb"\bsk-(ant-)?[0-9A-Za-z_\-]{20,}"), "API secret key"),
    (re.compile(rb"xox[abpr]-[0-9A-Za-z\-]{10,}"), "Slack token"),
    (re.compile(rb"AKIA[0-9A-Z]{16}"), "AWS key"),
]
# A home folder at the start of a path (or after file://), not a URL path that
# merely contains a "home" segment (a real ad-block rule has one).
HOME_PATH = re.compile(rb"(?:(?<![A-Za-z0-9._\-/])|(?<=file://))(/U[s]ers/[A-Za-z0-9._\-]+/|/h[o]me/[A-Za-z0-9._\-]+/)"
                       rb"|(?<![A-Za-z0-9])[A-Za-z]:\\\\?Users\\\\?[A-Za-z0-9._\-]+")
TEXT_EXT = {".js", ".mjs", ".html", ".htm", ".css", ".json", ".txt", ".md", ".svg", ".xml"}


def _matches(f: str, globs) -> bool:
    return any(builder.glob_files([f], g) for g in globs)


def _short(names: list[str], n: int = 30) -> str:
    return ", ".join(names[:n]) + (f", ... (+{len(names) - n})" if len(names) > n else "")


@dataclass
class Package:
    """The builder's verdict on a folder. `data` is empty when it may not be built."""
    scan: "builder.Scan"
    files: list[str]                       # shipped, sorted
    left_out: list[tuple[str, str]]        # (file, why) acknowledged or never shipped
    unsettled: list[str]                   # not reached, not acknowledged: holds
    refusals: list[str]                    # builder errors: holds, no zip
    data: bytes = b""
    sha256: str = ""


def build_package(folder: Path, include=(), exclude=()) -> Package:
    """Run tools/build/package.py's scan with the registry/CLI include globs."""
    include, exclude = list(include), list(exclude)
    s = builder.scan(Path(folder), include)
    refusals = builder.refusals(s, include)
    left_out, unsettled = [], []
    for rel, _size, why in builder.excluded(s):
        if why != "not reached":
            left_out.append((rel, why))
        elif _matches(rel, exclude):
            left_out.append((rel, "ship_exclude"))
        else:
            unsettled.append(rel)
    pkg = Package(s, sorted(s.included), left_out, unsettled, refusals)
    if not refusals:
        pkg.data = builder.zip_bytes(s)
        pkg.sha256 = sha256(pkg.data)
    return pkg


def check_package(pkg: Package) -> Result:
    problems = []
    if pkg.refusals:
        problems.append("tools/build/package.py refuses: " + "; ".join(pkg.refusals))
    if pkg.unsettled:
        problems.append(f"{len(pkg.unsettled)} files are not reached from the manifest (loaded at "
                        "run time? settle each with package-include.txt / ship_include, or "
                        "ship_exclude): " + _short(pkg.unsettled))
    if problems:
        return False, "; ".join(problems)
    note = f"{len(pkg.files)} files to ship (tools/build/package.py)"
    if pkg.left_out:
        note += f"; {len(pkg.left_out)} left out: " + _short([f for f, _ in pkg.left_out], 40)
    return True, note


def check_secrets(folder: Path, pkg: Package) -> Result:
    """No secret-like file anywhere in the folder (shipped or not), no key or
    token inside a shipped file."""
    folder = Path(folder)
    problems = []
    named = [f for f in builder.all_files(folder.resolve()) if SECRET_NAMES.search(PurePosixPath(f).name)]
    if named:
        problems.append("secret-like files in the folder: " + ", ".join(named))
    for f in pkg.files:
        data = (pkg.scan.ext / f).read_bytes()
        for rx, label in SECRET_CONTENT:
            if rx.search(data):
                problems.append(f"{f}: contains a {label}")
    if problems:
        return False, "; ".join(problems)
    return True, f"no secret files in the folder, no keys or tokens in {len(pkg.files)} shipped files"


def check_home_paths(pkg: Package) -> Result:
    hits = [f for f in pkg.files if PurePosixPath(f).suffix.lower() in TEXT_EXT
            and HOME_PATH.search((pkg.scan.ext / f).read_bytes())]
    if hits:
        return False, "; ".join(f"{f}: contains an absolute home path" for f in hits)
    return True, "no absolute home paths in shipped text files"


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


# ------------------------------------------------------------ quality: ls-check

LS_CHECK = "ls-check"
LS_CHECK_TIMEOUT = 600


def check_ls_check(folder: Path, shared_lib: Path) -> Result:
    """`ls-check <folder> --strict` (the repo's rules, against this checkout's
    shared library) must report 0 failures and 0 warnings: the rule before a store
    submission is the strict check, where a warning is a failure. The tool's JSON
    output keeps warnings as warnings (also with --strict), so they are counted
    here."""
    exe = shutil.which(LS_CHECK)
    if not exe:
        return False, ("ls-check is not installed (it comes from Apps & Tools/lovespark-a11y-toolkit); "
                       "install it, or pass --skip-quality to release without it (recorded)")
    env = dict(os.environ, LOVESPARK_SHARED_LIB=str(Path(shared_lib).resolve()))
    try:
        r = subprocess.run([exe, str(folder), "--strict", "--json"], capture_output=True, text=True, env=env,
                timeout=LS_CHECK_TIMEOUT)
    except subprocess.TimeoutExpired:
        return False, f"ls-check did not finish in {LS_CHECK_TIMEOUT} s"
    out = r.stdout or ""
    try:
        data = json.loads(out[out.index("{"):])
        fails = int(data["summary"]["total_fail"])
    except (ValueError, KeyError, TypeError):
        return False, f"ls-check printed no JSON summary (exit {r.returncode}): {(r.stderr or out)[-300:]}"
    not_passed = [c for checks in (data.get("categories") or {}).values() for c in checks if not c.get("passed")]
    failed = [c.get("id", "?") for c in not_passed if c.get("severity") == "fail"]
    warned = [c.get("id", "?") for c in not_passed if c.get("severity") != "fail"]
    if fails or r.returncode != 0:
        return False, f"ls-check: {fails} failure(s) (exit {r.returncode}): {', '.join(failed) or 'see ls-check'}"
    if warned:
        return False, (f"ls-check --strict: {len(warned)} failure(s) (warnings count before a store "
                       f"submission): {', '.join(warned)}")
    s = data["summary"]
    return True, f"ls-check: 0 failures, 0 warnings ({s.get('total_pass')} pass)"


# ------------------------------------------------ quality: open pull requests

GH = "gh"
GH_TIMEOUT = 120


def _current_branch(root: Path) -> str | None:
    try:
        r = subprocess.run(["git", "-C", str(root), "rev-parse", "--abbrev-ref", "HEAD"],
                           capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return r.stdout.strip() or None if r.returncode == 0 else None


def check_open_prs(root: Path, folder_rel: str, acknowledged=()) -> tuple[bool, str, list[int]]:
    """No open pull request may touch the folder being released, unless it is named
    with --ack-pr. Unmerged work on the same folder is either a fix the release would
    ship without, or a change that will conflict with it. The pull request of the
    branch that is checked out does not count (that is the release itself).
    Returns (ok, why, pull requests acknowledged)."""
    exe = shutil.which(GH)
    if not exe:
        return False, "could not be listed (gh is not installed)", []
    try:
        r = subprocess.run([exe, "pr", "list", "--state", "open", "--limit", "200",
                            "--json", "number,title,headRefName"],
                           capture_output=True, text=True, cwd=root, timeout=GH_TIMEOUT)
        if r.returncode != 0:
            return False, f"could not be listed (gh exit {r.returncode}): {(r.stderr or '').strip()[-200:]}", []
        prs = json.loads(r.stdout or "[]")
        here = _current_branch(root)
        prefix = folder_rel.rstrip("/") + "/"
        touching = []
        for pr in prs:
            if here and pr.get("headRefName") == here:
                continue
            d = subprocess.run([exe, "pr", "diff", str(pr["number"]), "--name-only"],
                               capture_output=True, text=True, cwd=root, timeout=GH_TIMEOUT)
            if d.returncode != 0:
                return False, (f"could not be listed (gh pr diff {pr['number']} exit {d.returncode}): "
                               f"{(d.stderr or '').strip()[-200:]}"), []
            if any(line.strip().startswith(prefix) for line in d.stdout.splitlines()):
                touching.append(pr)
    except (OSError, subprocess.TimeoutExpired, ValueError, KeyError, TypeError) as e:
        return False, f"could not be listed ({type(e).__name__}: {e})", []
    ack = {int(n) for n in acknowledged}
    held = [pr for pr in touching if int(pr["number"]) not in ack]
    acked = sorted(int(pr["number"]) for pr in touching if int(pr["number"]) in ack)
    if held:
        names = "; ".join(f"{pr['number']} ({str(pr.get('title', ''))[:60]})" for pr in held)
        return False, (f"{len(held)} open pull request(s) touch {folder_rel}: {names}. Merge, port or close "
                       f"them first, or pass --ack-pr <number> for each (recorded)"), acked
    if acked:
        return True, (f"{', '.join(map(str, acked))} acknowledged with --ack-pr; no other open pull request "
                      f"touches {folder_rel}"), acked
    return True, f"none of {len(prs)} open pull request(s) touches {folder_rel}", []


# ------------------------------------------------- quality: recorded probe runs

EVIDENCE_MAX_AGE = timedelta(days=3)
VERDICT_LINE = re.compile(r"^(DEFECT|OK|SKIP)\b", re.M)


def covering_probes(fleet_test: Path, folder_rel: str) -> list[str]:
    """tools/fleet-test probe scripts (probe_*.py, probes.py) that name this folder,
    as "privacy/x" or as "privacy" / "x"."""
    fleet_test = Path(fleet_test)
    if not fleet_test.is_dir() or "/" not in folder_rel:
        return []
    cat, name = folder_rel.rsplit("/", 1)
    rx = re.compile(r"""["']%s["']|["']%s["']\s*/\s*["']%s["']"""
                    % (re.escape(folder_rel), re.escape(cat), re.escape(name)))
    scripts = sorted(fleet_test.glob("probe_*.py")) + [fleet_test / "probes.py"]
    return [p.name for p in scripts if p.is_file() and rx.search(p.read_text(encoding="utf-8", errors="replace"))]


def evidence_path(state: Path, folder_rel: str) -> Path:
    return Path(state) / "evidence" / (folder_rel.strip("/").replace("/", "__") + ".json")


def read_evidence(state: Path, folder_rel: str) -> dict:
    f = evidence_path(state, folder_rel)
    return json.loads(f.read_text()) if f.is_file() else {"folder": folder_rel, "runs": {}}


def verdict_counts(output: str) -> dict[str, int]:
    counts = {"DEFECT": 0, "OK": 0, "SKIP": 0}
    for m in VERDICT_LINE.finditer(output):
        counts[m.group(1)] += 1
    return counts


def run_passed(run: dict) -> bool:
    """A run counts as a pass only with exit code 0, no DEFECT line and at least
    one OK line (a run that skipped everything proves nothing)."""
    c = run.get("counts") or {}
    return run.get("exit_code") == 0 and c.get("DEFECT", 1) == 0 and c.get("OK", 0) >= 1


def record_evidence(state: Path, folder_rel: str, script: str, run: dict) -> Path:
    """The latest run of a script replaces the earlier one, pass or fail: a
    failing run after a passing one withdraws the pass."""
    data = read_evidence(state, folder_rel)
    data["runs"][script] = dict(run, passed=run_passed(run))
    f = evidence_path(state, folder_rel)
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(json.dumps(data, indent=1, sort_keys=True) + "\n")
    return f


def check_evidence(state: Path, folder_rel: str, probes: list[str], digest: str,
                   now: datetime | None = None) -> Result:
    if not probes:
        return True, "no tools/fleet-test probe covers this folder"
    if not digest:
        return False, "no package hash to match recorded probe runs against"
    now = now or datetime.now(timezone.utc)
    runs = read_evidence(state, folder_rel).get("runs") or {}
    problems = []
    for script in probes:
        r = runs.get(script)
        cmd = f"ship.py evidence {folder_rel} -- python locked.py {script} ..."
        if not r:
            problems.append(f"{script}: no recorded run (record one: {cmd})")
        elif not run_passed(r):
            problems.append(f"{script}: last run did not pass (exit {r.get('exit_code')}, {r.get('counts')})")
        elif r.get("package_sha256") != digest:
            problems.append(f"{script}: last pass was for package {str(r.get('package_sha256'))[:12]}, "
                            f"not this one {digest[:12]} (the folder changed since: run it again)")
        elif now - _parse_ts(r["ts"]) > EVIDENCE_MAX_AGE:
            problems.append(f"{script}: last pass is older than {EVIDENCE_MAX_AGE.days} days ({r['ts']})")
    if problems:
        return False, "; ".join(problems)
    return True, f"recorded passing runs for this package: {', '.join(probes)}"


# --------------------------------------------------------------------- state

def _read_jsonl(path: Path) -> list[dict]:
    if not path.is_file():
        return []
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]


def append_jsonl(path: Path, record: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a", encoding="utf-8") as f:
        f.write(json.dumps(record, sort_keys=True) + "\n")


def rejected_hashes(state: Path) -> dict[str, list[str]]:
    f = Path(state) / "rejected.json"
    return json.loads(f.read_text()) if f.is_file() else {}


def record_rejection(state: Path, store_id: str, digest: str) -> None:
    data = rejected_hashes(state)
    if digest not in data.setdefault(store_id, []):
        data[store_id].append(digest)
        Path(state).mkdir(parents=True, exist_ok=True)
        (Path(state) / "rejected.json").write_text(json.dumps(data, indent=1, sort_keys=True) + "\n")


def sync_rejections(state: Path, store_id: str, status: dict | None) -> str | None:
    """If fetchStatus shows our submitted revision REJECTED, remember the
    SHA-256 of the package we released under that version. Returns the hash."""
    if not status:
        return None
    rev = status.get("submittedItemRevisionStatus") or {}
    if rev.get("state") != "REJECTED":
        return None
    versions = {c.get("crxVersion") for c in rev.get("distributionChannels") or []}
    for rec in reversed(_read_jsonl(Path(state) / "releases.jsonl")):
        if rec.get("store_id") == store_id and rec.get("version") in versions and rec.get("sha256"):
            record_rejection(state, store_id, rec["sha256"])
            return rec["sha256"]
    return None


def check_not_rejected(state: Path, store_id: str, digest: str) -> Result:
    if digest in rejected_hashes(state).get(store_id, []):
        return False, f"package {digest[:12]} was rejected before: never resubmitted unchanged"
    return True, "package hash not previously rejected"


def _parse_ts(s: str) -> datetime:
    return datetime.fromisoformat(s.replace("Z", "+00:00"))


def two_largest(items: list[dict]) -> list[str]:
    ranked = sorted(items, key=lambda it: it.get("users") or -1, reverse=True)
    return [item_key(it) for it in ranked[:2]]


def check_weekly_cap(state: Path, item: dict, items: list[dict],
                     now: datetime | None = None) -> Result:
    now = now or datetime.now(timezone.utc)
    recent = [s for s in _read_jsonl(Path(state) / "submissions.jsonl")
              if now - _parse_ts(s["ts"]) < WINDOW]
    if len(recent) >= WEEKLY_CAP:
        return False, f"{len(recent)} submissions in the last 7 days (cap {WEEKLY_CAP})"
    big = two_largest(items)
    me = item_key(item)
    if me in big:
        other = [k for k in big if k != me]
        if other and any(s.get("item_key") == other[0] for s in recent):
            return False, (f"the other of the two largest items ({other[0]}) was submitted "
                           "in the last 7 days")
    return True, f"{len(recent)} of {WEEKLY_CAP} submissions used in the last 7 days"
