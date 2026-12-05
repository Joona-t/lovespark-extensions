"""The ship gate: every check that must pass before a package is uploaded.

Each check returns (ok, reason). A failed check HOLDS the release for Joona;
nothing here ever changes a store item. Reads tools/fleet-test/store-items.json
(read-only) and the extension folder. State lives in tools/ship/state/
(git-ignored): releases.jsonl, submissions.jsonl, rejected.json.
"""

from __future__ import annotations

import fnmatch
import hashlib
import io
import json
import re
import zipfile
from datetime import datetime, timedelta, timezone
from pathlib import Path, PurePosixPath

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

LEGAL_FILES = re.compile(r"^(LICEN[CS]E|NOTICE|ATTRIBUTION|COPYING)([.\-_].*)?$", re.I)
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
REF_EXT = r"(?:js|mjs|css|html?|json|png|jpe?g|gif|svg|webp|ico|woff2?|ttf|otf|mp3|ogg|wav|mp4|webm|txt|wasm)"


def _norm(folder: Path, base: PurePosixPath, ref: str) -> str | None:
    ref = ref.split("#")[0].split("?")[0].strip()
    if not ref or re.match(r"^[a-z][a-z0-9+.\-]*:", ref, re.I) or ref.startswith("//"):
        return None
    p = PurePosixPath(ref.lstrip("/")) if ref.startswith("/") else base / ref
    parts: list[str] = []
    for part in p.parts:
        if part in ("", "."):
            continue
        if part == "..":
            if not parts:
                return None
            parts.pop()
        else:
            parts.append(part)
    rel = "/".join(parts)
    return rel if rel and (folder / rel).is_file() else None


def _manifest_refs(m: dict) -> list[str]:
    refs: list[str] = []

    def add(v):
        if isinstance(v, str):
            refs.append(v)
        elif isinstance(v, dict):
            for x in v.values():
                add(x)
        elif isinstance(v, list):
            for x in v:
                add(x)

    add(m.get("icons"))
    for k in ("action", "browser_action", "page_action"):
        a = m.get(k) or {}
        add(a.get("default_icon"))
        add(a.get("default_popup"))
    bg = m.get("background") or {}
    add(bg.get("service_worker"))
    add(bg.get("scripts"))
    add(bg.get("page"))
    for cs in m.get("content_scripts") or []:
        add(cs.get("js"))
        add(cs.get("css"))
    add(m.get("options_page"))
    add((m.get("options_ui") or {}).get("page"))
    add((m.get("side_panel") or {}).get("default_path"))
    add(m.get("devtools_page"))
    add(m.get("chrome_url_overrides"))
    add((m.get("sandbox") or {}).get("pages"))
    for r in (m.get("declarative_net_request") or {}).get("rule_resources") or []:
        add(r.get("path"))
    add((m.get("theme") or {}).get("images"))
    return refs


def allowed_files(folder: Path, manifest: dict) -> tuple[set[str], list[str]]:
    """Files the package may contain, and manifest references that are missing.
    = manifest.json + _locales + legal files + everything reachable from the
    manifest, following references in shipped HTML, CSS and JS."""
    folder = Path(folder)
    all_files = {p.relative_to(folder).as_posix() for p in folder.rglob("*") if p.is_file()}
    allowed = {"manifest.json"}
    allowed |= {f for f in all_files if f.startswith("_locales/") and f.endswith("messages.json")}
    allowed |= {f for f in all_files if "/" not in f and LEGAL_FILES.match(f)}
    missing = []
    queue = []
    for r in _manifest_refs(manifest):
        n = _norm(folder, PurePosixPath("."), r)
        if n:
            queue.append(n)
        else:
            missing.append(r)
    for w in manifest.get("web_accessible_resources") or []:
        res = w.get("resources") if isinstance(w, dict) else [w]
        for pat in res or []:
            hits = [f for f in all_files if fnmatch.fnmatchcase(f, pat.lstrip("/"))]
            if not hits:
                missing.append(pat)
            queue += hits
    ref_re = {
        ".html": [rb'(?:src|href)\s*=\s*["\']([^"\']+)["\']'],
        ".htm": [rb'(?:src|href)\s*=\s*["\']([^"\']+)["\']'],
        ".css": [rb'url\(\s*["\']?([^"\')]+)["\']?\s*\)', rb'@import\s+["\']([^"\']+)["\']'],
        ".js": [rb'["\'`]([^"\'`\s]+\.' + REF_EXT.encode() + rb')["\'`]'],
        ".mjs": [rb'["\'`]([^"\'`\s]+\.' + REF_EXT.encode() + rb')["\'`]'],
        ".json": [rb'"([^"\s]+\.' + REF_EXT.encode() + rb')"'],
    }
    while queue:
        f = queue.pop()
        if f in allowed:
            continue
        allowed.add(f)
        pats = ref_re.get(PurePosixPath(f).suffix.lower())
        if not pats:
            continue
        data = (folder / f).read_bytes()
        base = PurePosixPath(f).parent
        for pat in pats:
            for m in re.finditer(pat, data):
                ref = m.group(1).decode("utf-8", "replace")
                # JS/JSON strings may be relative to the file or to the root.
                for cand in (_norm(folder, base, ref), _norm(folder, PurePosixPath("."), ref)):
                    if cand and cand not in allowed:
                        queue.append(cand)
    # Names starting with "_" are reserved by Chrome (only _locales may ship).
    allowed = {f for f in allowed if not any(p.startswith("_") and p != "_locales"
                                            for p in f.split("/"))}
    return allowed, missing


# Files that are never part of an extension and are left out without asking.
# Anything else the manifest does not reach is HELD, never silently dropped:
# extensions build paths at run time (the cursor pack loads `css/${pack}.css`),
# so "not referenced" does not prove "not needed".
DEV_ONLY = ("*.md", ".*", "*/.*", "*.py", "*.pyc", "__pycache__/*", "*/__pycache__/*",
            "package.json", "package-lock.json", "node_modules/*", "tests/*", "test/*",
            "cws-shots/*", "screenshots/*", "_metadata/*", "*.zip", "*.sh")


def _matches(f: str, globs) -> bool:
    return any(fnmatch.fnmatchcase(f, g) for g in globs)


def check_package(folder: Path, manifest: dict, include=(), exclude=()
                  ) -> tuple[Result, set[str], list[str]]:
    """Returns ((ok, reason), files to ship, files left out).
    include / exclude: globs (registry `ship_include` / `ship_exclude`, or
    --include / --exclude) that settle files the manifest does not reach."""
    folder = Path(folder)
    allowed, missing = allowed_files(folder, manifest)
    all_files = sorted(p.relative_to(folder).as_posix() for p in folder.rglob("*") if p.is_file())
    problems = []
    secret_named = [f for f in all_files if SECRET_NAMES.search(PurePosixPath(f).name)]
    if secret_named:
        problems.append("secret-like files in the folder: " + ", ".join(secret_named))
    left_out, unknown = [], []
    for f in all_files:
        if f in allowed:
            continue
        if _matches(f, include) and not f.startswith("_metadata/"):
            allowed.add(f)
        elif _matches(f, exclude) or _matches(f, DEV_ONLY):
            left_out.append(f)
        else:
            unknown.append(f)
    if missing:
        problems.append("manifest references missing files: " + ", ".join(missing))
    if unknown:
        shown = ", ".join(unknown[:30]) + (f", ... (+{len(unknown) - 30})" if len(unknown) > 30 else "")
        problems.append(f"{len(unknown)} files are not reached from the manifest (loaded at "
                        "run time? settle each with ship_include or ship_exclude): " + shown)
    for f in sorted(allowed):
        data = (folder / f).read_bytes()
        for rx, label in SECRET_CONTENT:
            if rx.search(data):
                problems.append(f"{f}: contains a {label}")
        if PurePosixPath(f).suffix.lower() in TEXT_EXT and HOME_PATH.search(data):
            problems.append(f"{f}: contains an absolute home path")
    if problems:
        return (False, "; ".join(problems)), allowed, left_out
    note = f"{len(allowed)} files to ship"
    if left_out:
        note += f"; {len(left_out)} dev/excluded files left out: " + ", ".join(left_out[:40])
        if len(left_out) > 40:
            note += f", ... (+{len(left_out) - 40})"
    return (True, note), allowed, left_out


def build_zip(folder: Path, files: set[str]) -> bytes:
    """Deterministic zip (sorted names, fixed timestamps and modes), so the
    same content always has the same SHA-256."""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for f in sorted(files):
            info = zipfile.ZipInfo(f, date_time=(1980, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o644 << 16
            info.create_system = 3
            z.writestr(info, (Path(folder) / f).read_bytes())
    return buf.getvalue()


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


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
