"""Build a Chrome Web Store zip that holds only what an extension needs.

    python tools/build/package.py <extension folder> --out <dir>
    python tools/build/package.py <extension folder> --report
    python tools/build/package.py <extension folder> --out <dir> --include 'css/*.css'

This is the one definition of "what is in the package": tools/ship (the release gate
and `ship.py release`) imports it, so the zip uploaded to the store is byte for byte
the zip this script writes for the same folder and the same include globs.

The package is an allow-list, not a copy of the folder. A file goes in only when
something reaches it:

  * manifest.json and every path it names: icons, action/options/override/side
    panel/devtools/sandbox pages, background service worker (or scripts/page),
    content-script JS and CSS, web_accessible_resources (globs expanded),
    declarative_net_request rule files, the managed-storage schema, and _locales;
  * every file a shipped HTML page names (scripts, styles, images, media, frames,
    local links), every file a shipped CSS file names (@import, url() including
    @font-face fonts), and in shipped JS the literal paths of importScripts(),
    static import/import(), chrome.runtime.getURL() and scripting
    executeScript/insertCSS `files: [...]`;
  * the globs listed in `package-include.txt` in the extension folder (one per line,
    `#` comments), for files only loaded through computed paths, plus any `--include`
    glob (tools/ship passes the registry's `ship_include` here). Calls whose path is
    not a literal are reported, never guessed;
  * root legal files (LICENSE, LICENCE, NOTICE, ATTRIBUTION, COPYING, with any suffix).

Never shipped, even when matched: tests, docs, Markdown other than LICENSE, source
assets, screenshots, cws-shots, zips, dotfiles, node_modules, _metadata.

Output is deterministic: entries sorted, fixed timestamps and permissions, fixed
compression level, so the same files always give the same bytes (SHA-256 printed).

A build (not --report) also refuses when computed paths were found and the folder
has no `package-include.txt`, so a page or stylesheet loaded by a computed path is
never left out silently; an include file with only a comment acknowledges them.

Exit code 1 when a file named by a shipped manifest, HTML or CSS file (or a JS
literal) is missing, exists only under another letter case, or has a path part
starting with "_" other than _locales (Chrome reserves those names and refuses to
load the extension) (macOS and Windows
open "Mascot.png" for "mascot.png"; Linux and ChromeOS do not). In that case no zip
is written. Nothing in the extension folder is ever changed.

Python 3.11+, standard library only.
"""
from __future__ import annotations

import argparse
import fnmatch
import hashlib
import io
import json
import re
import sys
import zipfile
from dataclasses import dataclass, field
from html.parser import HTMLParser
from pathlib import Path, PurePosixPath

INCLUDE_FILE = "package-include.txt"
FIXED_TIME = (1980, 1, 1, 0, 0, 0)
FONT_EXT = {".woff", ".woff2", ".ttf", ".otf", ".eot"}
NEVER_DIRS = {"tests", "test", "__tests__", "docs", "doc", "screenshots", "cws-shots", "node_modules",
              "store-assets", "store", "assets-src", "src-assets", "promo", "marketing", "_metadata", "__pycache__"}
NEVER_EXT = {".md", ".zip", ".crx", ".xpi", ".psd", ".ai", ".sketch", ".xcf", ".kra", ".blend", ".fig",
             ".afdesign", ".afphoto", ".py", ".pyc", ".sh", ".map", ".log"}
NEVER_NAMES = {"package-include.txt", "package.json", "package-lock.json", "Thumbs.db"}
LEGAL = re.compile(r"^(LICEN[CS]E|NOTICE|ATTRIBUTION|COPYING)([.\-_].*)?$", re.I)
EXTERNAL = re.compile(r"^(?:[a-z][a-z0-9+.-]*:|//|#)", re.I)


def never_ship(rel: str) -> str | None:
    """Why a path is never shipped, or None."""
    p = PurePosixPath(rel)
    if any(part.startswith(".") for part in p.parts):
        return "dotfile"
    for part in p.parts[:-1]:
        if part.lower() in NEVER_DIRS:
            return f"{part}/ folder"
    if len(p.parts) == 1 and LEGAL.match(p.name):
        return None
    if p.name in NEVER_NAMES:
        return "build/tool file"
    if p.suffix.lower() in NEVER_EXT:
        return f"{p.suffix} file"
    return None


@dataclass
class Ref:
    target: str   # posix path relative to the extension root
    source: str   # who names it
    strict: bool  # True for manifest/HTML/CSS: missing or case mismatch fails the report


@dataclass
class Scan:
    ext: Path
    manifest: dict
    included: dict[str, str] = field(default_factory=dict)   # rel -> first reason
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    dynamic: list[str] = field(default_factory=list)
    font_faces: dict[str, set[str]] = field(default_factory=dict)  # family -> font files
    families_used: set[str] = field(default_factory=set)


# ── path helpers ────────────────────────────────────────────────────────────

def all_files(ext: Path) -> list[str]:
    return sorted(p.relative_to(ext).as_posix() for p in ext.rglob("*") if p.is_file())


def resolve_case(ext: Path, rel: str) -> tuple[str, str | None]:
    """('ok'|'case'|'missing', name on disk) walking each path part with exact case."""
    cur = ext
    for i, part in enumerate(PurePosixPath(rel).parts):
        try:
            names = {c.name for c in cur.iterdir()}
        except (NotADirectoryError, FileNotFoundError):
            return "missing", None
        if part not in names:
            twin = next((n for n in names if n.lower() == part.lower()), None)
            if twin is None:
                return "missing", None
            fixed = "/".join([*PurePosixPath(rel).parts[:i], twin, *PurePosixPath(rel).parts[i + 1:]])
            return "case", fixed
        cur = cur / part
    return ("ok", rel) if cur.is_file() else ("missing", None)


def join_ref(base_rel: str, ref: str) -> str | None:
    """Resolve a reference written in file base_rel; None when it leaves the extension."""
    ref = ref.split("#", 1)[0].split("?", 1)[0].strip()
    if not ref:
        return None
    if ref.startswith("/"):
        parts = []
        raw = ref.lstrip("/").split("/")
    else:
        parts = list(PurePosixPath(base_rel).parent.parts)
        raw = ref.split("/")
    for seg in raw:
        if seg in ("", "."):
            continue
        if seg == "..":
            if not parts:
                return None
            parts.pop()
        else:
            parts.append(seg)
    return "/".join(parts) if parts else None


def usable(ref: str) -> bool:
    ref = ref.strip()
    return bool(ref) and not EXTERNAL.match(ref) and not ref.startswith(("{", "$", "<", "data:")) and "${" not in ref


# ── parsers ─────────────────────────────────────────────────────────────────

class _HTMLRefs(HTMLParser):
    ATTRS = {"src", "href", "poster", "data"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.refs: list[str] = []
        self.css: list[str] = []
        self._in_style = False

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        for k, v in attrs:
            if v is None:
                continue
            if k in self.ATTRS:
                if tag == "a" and not v.split("?")[0].split("#")[0].lower().endswith((".html", ".htm")):
                    continue  # ordinary links: only local pages are files we ship
                if tag == "link" and (a.get("rel") or "").lower() in ("preconnect", "dns-prefetch", "canonical"):
                    continue
                self.refs.append(v)
            elif k in ("srcset", "imagesrcset"):
                self.refs += [c.strip().split()[0] for c in v.split(",") if c.strip()]
            elif k == "style":
                self.css.append(v)
        if tag == "style":
            self._in_style = True

    def handle_endtag(self, tag):
        if tag == "style":
            self._in_style = False

    def handle_data(self, data):
        if self._in_style:
            self.css.append(data)


CSS_COMMENT = re.compile(r"/\*.*?\*/", re.S)
CSS_IMPORT = re.compile(r"""@import\s+(?:url\(\s*)?["']?([^"')\s;]+)""", re.I)
CSS_URL = re.compile(r"""url\(\s*(["']?)([^"')]+)\1\s*\)""", re.I)
FONT_FACE = re.compile(r"@font-face\s*\{([^}]*)\}", re.I)
FONT_FAMILY_DECL = re.compile(r"font-family\s*:\s*([^;}{]+)", re.I)
FONT_SHORTHAND = re.compile(r"(?<![-\w])font\s*:\s*([^;}{]+)", re.I)
GENERIC = {"serif", "sans-serif", "monospace", "cursive", "fantasy", "system-ui", "ui-sans-serif", "ui-serif",
           "ui-monospace", "ui-rounded", "emoji", "math", "fangsong", "inherit", "initial", "unset", "revert",
           "-apple-system", "blinkmacsystemfont"}


def families(value: str) -> set[str]:
    out = set()
    for part in value.split(","):
        name = part.strip().strip("'\"").strip()
        if name and not name.startswith("var(") and name.lower() not in GENERIC:
            out.add(name.lower())
    return out


def css_refs(text: str) -> tuple[list[str], list[tuple[str, list[str]]], set[str]]:
    """(urls, [(font family, urls)], families named outside @font-face)."""
    text = CSS_COMMENT.sub("", text)
    refs = [m.group(1) for m in CSS_IMPORT.finditer(text)]
    refs += [m.group(2).strip() for m in CSS_URL.finditer(text)]
    faces = []
    for m in FONT_FACE.finditer(text):
        body = m.group(1)
        fam = FONT_FAMILY_DECL.search(body)
        if fam:
            faces.append((fam.group(1).strip().strip("'\"").lower(), [u.group(2).strip() for u in CSS_URL.finditer(body)]))
    rest = FONT_FACE.sub("", text)
    used = set()
    for m in FONT_FAMILY_DECL.finditer(rest):
        used |= families(m.group(1))
    for m in FONT_SHORTHAND.finditer(rest):  # "font: 700 12px 'Lexend', sans-serif"
        used |= families(m.group(1).split(")")[-1])
    for m in re.finditer(r"--[\w-]*font[\w-]*\s*:\s*([^;}{]+)", rest, re.I):  # --ls-font-body: 'DM Mono', ...
        used |= families(m.group(1))
    return refs, faces, used


JS_COMMENT = re.compile(r"/\*.*?\*/|(?<![:\"'`\\])//[^\n]*", re.S)
STR = r"""(?:'([^'\\\n]*)'|"([^"\\\n]*)"|`([^`$\\]*)`)"""
JS_IMPORTSCRIPTS = re.compile(r"importScripts\s*\(([^)]*)\)")
JS_STATIC_IMPORT = re.compile(r"""(?:^|[;\s])import\s+(?:[\w*{}\s,]+from\s+)?["']([^"']+)["']""", re.M)
JS_DYN_IMPORT = re.compile(r"""import\s*\(\s*["']([^"']+)["']\s*\)""")
JS_GETURL = re.compile(r"getURL\s*\(\s*([^)]*)\)")
JS_FILES = re.compile(r"\bfiles\s*:\s*\[([^\]]*)\]")
JS_LITERAL = re.compile(STR)
# Any string (or the fixed head of a template literal) that looks like a file path,
# e.g. tabs.create({url: `warning.html?${q}`}) or redirect.extensionPath '/blocked.html'.
JS_PATHLIKE = re.compile(
    r"""['"`]/?([A-Za-z0-9_\-][A-Za-z0-9_\-./]*\.(?:html?|m?js|css|json|png|jpe?g|gif|svg|webp|ico|woff2?|ttf|otf|"""
    r"""mp3|ogg|wav|webm|mp4|txt|wasm|onnx|bin))(?:[?#][^'"`]*)?(?=['"`]|\$\{)""")


def literals(arglist: str) -> tuple[list[str], bool]:
    """String literals in an argument list, and whether anything else was there."""
    found = [next(g for g in m.groups() if g is not None) for m in JS_LITERAL.finditer(arglist)]
    rest = JS_LITERAL.sub("", arglist).replace(",", "").strip()
    return found, bool(rest)


def js_refs(text: str) -> tuple[list[tuple[str, bool]], list[str], list[str]]:
    """([(literal path, from_root)], other path-like strings, calls whose path is computed).

    importScripts() and import resolve against the script's own URL; getURL() and
    scripting `files` against the extension root. The path-like strings are only
    shipped when a file of exactly that name exists (they may be anything)."""
    text = JS_COMMENT.sub("", text)
    refs, dynamic = [], []
    for rx, what, from_root in ((JS_IMPORTSCRIPTS, "importScripts", False), (JS_GETURL, "getURL", True),
                                (JS_FILES, "files: [...]", True)):
        for m in rx.finditer(text):
            lits, other = literals(m.group(1))
            refs += [(lit, from_root) for lit in lits]
            if other or not lits:
                dynamic.append(f"{what}({m.group(1).strip()[:50]})")
    refs += [(r, False) for r in JS_STATIC_IMPORT.findall(text) + JS_DYN_IMPORT.findall(text)]
    soft = sorted(set(JS_PATHLIKE.findall(text)))
    return refs, soft, dynamic


# ── the scan ────────────────────────────────────────────────────────────────

def manifest_refs(m: dict) -> list[tuple[str, str]]:
    out: list[tuple[str, str]] = []

    def icon_set(v, src):
        if isinstance(v, str):
            out.append((v, src))
        elif isinstance(v, dict):
            out.extend((p, src) for p in v.values() if isinstance(p, str))

    icon_set(m.get("icons"), "manifest icons")
    for key in ("action", "browser_action", "page_action"):
        a = m.get(key) or {}
        icon_set(a.get("default_icon"), f"manifest {key}.default_icon")
        if a.get("default_popup"):
            out.append((a["default_popup"], f"manifest {key}.default_popup"))
    bg = m.get("background") or {}
    if bg.get("service_worker"):
        out.append((bg["service_worker"], "manifest background.service_worker"))
    out += [(s, "manifest background.scripts") for s in bg.get("scripts", [])]
    if bg.get("page"):
        out.append((bg["page"], "manifest background.page"))
    for i, cs in enumerate(m.get("content_scripts", [])):
        out += [(p, f"manifest content_scripts[{i}].js") for p in cs.get("js", [])]
        out += [(p, f"manifest content_scripts[{i}].css") for p in cs.get("css", [])]
    if m.get("options_page"):
        out.append((m["options_page"], "manifest options_page"))
    if (m.get("options_ui") or {}).get("page"):
        out.append((m["options_ui"]["page"], "manifest options_ui.page"))
    for k, v in (m.get("chrome_url_overrides") or {}).items():
        out.append((v, f"manifest chrome_url_overrides.{k}"))
    if m.get("devtools_page"):
        out.append((m["devtools_page"], "manifest devtools_page"))
    if (m.get("side_panel") or {}).get("default_path"):
        out.append((m["side_panel"]["default_path"], "manifest side_panel.default_path"))
    out += [(p, "manifest sandbox.pages") for p in (m.get("sandbox") or {}).get("pages", [])]
    for r in (m.get("declarative_net_request") or {}).get("rule_resources", []):
        if r.get("path"):
            out.append((r["path"], f"manifest declarative_net_request {r.get('id', '')}".strip()))
    if (m.get("storage") or {}).get("managed_schema"):
        out.append((m["storage"]["managed_schema"], "manifest storage.managed_schema"))
    for k, v in ((m.get("theme") or {}).get("images") or {}).items():
        if isinstance(v, str):
            out.append((v, f"manifest theme.images.{k}"))
    return out


def include_globs(ext: Path) -> list[str]:
    """The globs in the folder's package-include.txt (empty when there is none)."""
    inc = Path(ext) / INCLUDE_FILE
    if not inc.is_file():
        return []
    return [g for line in inc.read_text(encoding="utf-8").splitlines() if (g := line.split("#", 1)[0].strip())]


def war_globs(m: dict) -> list[str]:
    globs = []
    for entry in m.get("web_accessible_resources", []):
        if isinstance(entry, str):
            globs.append(entry)
        elif isinstance(entry, dict):
            globs += entry.get("resources", [])
    return globs


def glob_files(files: list[str], pattern: str) -> list[str]:
    """Match a manifest/include glob against the folder's files (* never crosses /, ** does)."""
    pattern = pattern.lstrip("/")
    if "**" not in pattern:
        n = pattern.count("/")
        return [f for f in files if f.count("/") == n and fnmatch.fnmatchcase(f, pattern)]
    rx = re.escape(pattern).replace(r"\*\*/", "(?:.*/)?").replace(r"\*\*", ".*").replace(r"\*", "[^/]*").replace(r"\?", "[^/]")
    return [f for f in files if re.fullmatch(rx, f)]


def scan(ext: Path, extra_include: list[str] | tuple[str, ...] = ()) -> Scan:
    """Walk everything the extension reaches. extra_include: globs added to the ones in
    package-include.txt (tools/ship passes the registry's ship_include)."""
    ext = ext.resolve()
    s = Scan(ext=ext, manifest=json.loads((ext / "manifest.json").read_text(encoding="utf-8-sig")))
    files = all_files(ext)
    queue: list[Ref] = [Ref("manifest.json", "the manifest", True)]
    queue += [Ref(p.lstrip("/"), src, True) for p, src in manifest_refs(s.manifest)]

    for g in war_globs(s.manifest):
        hits = glob_files(files, g)
        if not hits and not any(c in g for c in "*?["):
            queue.append(Ref(g.lstrip("/"), "manifest web_accessible_resources", True))
        elif not hits:
            s.warnings.append(f"web_accessible_resources glob {g!r} matches no file")
        queue += [Ref(h, f"manifest web_accessible_resources {g}", True) for h in hits]

    if (ext / "_locales").is_dir():
        queue += [Ref(f, "_locales", True) for f in files if f.startswith("_locales/") and f.endswith("/messages.json")]
    elif s.manifest.get("default_locale"):
        s.errors.append("manifest default_locale is set but there is no _locales folder")

    globs = [(g, INCLUDE_FILE) for g in include_globs(ext)] + [(g, "--include") for g in extra_include]
    for g, origin in globs:
        hits = glob_files(files, g)
        if not hits:
            s.warnings.append(f"{origin}: {g!r} matches no file")
        queue += [Ref(h, f"{origin} {g}", True) for h in hits]

    queue += [Ref(f, "legal file", True) for f in files if "/" not in f and LEGAL.match(f)]

    while queue:
        ref = queue.pop(0)
        state, actual = resolve_case(ext, ref.target)
        if state == "missing":
            (s.errors if ref.strict else s.warnings).append(f"{ref.source}: {ref.target} (missing)")
            continue
        if state == "case":
            s.errors.append(f"{ref.source}: {ref.target} (file on disk is {actual!r}; breaks on Linux and ChromeOS)")
            continue
        why = never_ship(actual)
        if why:
            s.warnings.append(f"{ref.source}: {actual} is referenced but never shipped ({why})")
            continue
        if actual in s.included:
            continue
        if any(part.startswith("_") and part != "_locales" for part in PurePosixPath(actual).parts):
            s.errors.append(f"{ref.source}: {actual} (names starting with '_' are reserved by Chrome)")
            continue
        s.included[actual] = ref.source
        suffix = PurePosixPath(actual).suffix.lower()
        path = ext / actual
        if suffix in (".html", ".htm"):
            p = _HTMLRefs()
            p.feed(path.read_text(encoding="utf-8", errors="replace"))
            for r in p.refs:
                if usable(r) and (t := join_ref(actual, r)):
                    queue.append(Ref(t, actual, True))
                elif usable(r):
                    s.errors.append(f"{actual}: {r} (points outside the extension)")
            for block in p.css:
                urls, faces, used = css_refs(block)
                s.families_used |= used
                queue += [Ref(t, actual, True) for u in urls if usable(u) and (t := join_ref(actual, u))]
        elif suffix == ".css":
            urls, faces, used = css_refs(path.read_text(encoding="utf-8", errors="replace"))
            s.families_used |= used
            for fam, srcs in faces:
                s.font_faces.setdefault(fam, set()).update(t for u in srcs if usable(u) and (t := join_ref(actual, u)))
            for u in urls:
                if usable(u) and (t := join_ref(actual, u)):
                    queue.append(Ref(t, actual, True))
        elif suffix in (".js", ".mjs"):
            refs, soft, dyn = js_refs(path.read_text(encoding="utf-8", errors="replace"))
            for r in soft:
                for t in dict.fromkeys(filter(None, (join_ref("manifest.json", r), join_ref(actual, r)))):
                    state, real = resolve_case(ext, t)
                    if state == "ok":
                        queue.append(Ref(t, f"{actual} (path in a JS string)", False))
                        break
                    if state == "case":
                        s.warnings.append(f"{actual}: string {r!r} matches only {real!r} (letter case differs)")
                        break
            s.dynamic += [f"{actual}: {d}" for d in dyn]
            for r, from_root in refs:
                if not usable(r):
                    continue
                t = join_ref("manifest.json" if from_root else actual, r)
                if t:
                    queue.append(Ref(t, f"{actual} (JS literal)", False))
    s.errors = sorted(set(s.errors))
    s.warnings = sorted(set(s.warnings))
    s.dynamic = sorted(set(s.dynamic))
    return s


def excluded(s: Scan) -> list[tuple[str, int, str]]:
    out = []
    for rel in all_files(s.ext):
        if rel in s.included:
            continue
        why = never_ship(rel) or "not reached"
        out.append((rel, (s.ext / rel).stat().st_size, why))
    return out


def unused_fonts(s: Scan) -> list[str]:
    """Font files in the folder that no shipped CSS file names."""
    named = {t for files in s.font_faces.values() for t in files} | {f for f in s.included if PurePosixPath(f).suffix.lower() in FONT_EXT}
    return [f for f in all_files(s.ext) if PurePosixPath(f).suffix.lower() in FONT_EXT and f not in named
            and not never_ship(f)]


def unnamed_families(s: Scan) -> list[tuple[str, int]]:
    """@font-face families that no shipped CSS/HTML names in a font-family. JS can still
    set a font at run time (theme or font pickers), so this is a lead, not a verdict."""
    out = []
    for fam, files in sorted(s.font_faces.items()):
        if fam not in s.families_used:
            out.append((fam, sum((s.ext / f).stat().st_size for f in files if (s.ext / f).is_file())))
    return out


def refusals(s: Scan, extra_include: list[str] | tuple[str, ...] = ()) -> list[str]:
    """Why no zip may be built from this scan (empty list: buildable). The errors, plus
    computed paths that nobody acknowledged: a package-include.txt (even one holding only
    a comment) or an explicit include glob says the files they load were looked at."""
    out = list(s.errors)
    if s.dynamic and not (s.ext / INCLUDE_FILE).is_file() and not extra_include:
        out.append(f"{len(s.dynamic)} path(s) are computed at run time and there is no {INCLUDE_FILE}. "
                   f"List the files they load in it (one glob per line), or, if every one is already "
                   f"reached, create it with a comment saying so.")
    return out


def zip_bytes(s: Scan) -> bytes:
    """The package: deterministic (sorted names, fixed time, mode and compression level)."""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        for rel in sorted(s.included):
            info = zipfile.ZipInfo(rel, date_time=FIXED_TIME)
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o100644 << 16
            info.create_system = 3
            z.writestr(info, (s.ext / rel).read_bytes(), compresslevel=9)
    return buf.getvalue()


def zip_name(s: Scan) -> str:
    return f"{s.ext.name}-{s.manifest.get('version', '0')}-chrome.zip"


def build_zip(s: Scan, dest: Path) -> str:
    data = zip_bytes(s)
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(data)
    return hashlib.sha256(data).hexdigest()


def kb(n: int) -> str:
    return f"{n / 1024:,.1f} KB"


def print_summary(s: Scan, show_files: bool) -> tuple[int, int]:
    inc_bytes = sum((s.ext / f).stat().st_size for f in s.included)
    exc = excluded(s)
    exc_bytes = sum(b for _, b, _ in exc)
    print(f"{s.ext.name} {s.manifest.get('version')}: include {len(s.included)} files ({kb(inc_bytes)}), "
          f"leave out {len(exc)} files ({kb(exc_bytes)})")
    if show_files:
        print("\nincluded:")
        for f in sorted(s.included):
            print(f"  {kb((s.ext / f).stat().st_size):>12}  {f}    <- {s.included[f]}")
    groups: dict[str, list[int]] = {}
    for rel, size, why in exc:
        top = rel.split("/")[0] + ("/" if "/" in rel else "")
        g = groups.setdefault(f"{top}\t{why}", [0, 0])
        g[0] += 1
        g[1] += size
    if groups:
        print("\nleft out:")
        print(f"  {'bytes':>12}  {'files':>5}  {'path':<40} why")
        for key, (n, size) in sorted(groups.items(), key=lambda kv: -kv[1][1]):
            top, why = key.split("\t")
            print(f"  {kb(size):>12}  {n:>5}  {top:<40} {why}")
    fonts = unused_fonts(s)
    if fonts:
        print(f"\nfont files no shipped CSS names ({len(fonts)}, {kb(sum((s.ext / f).stat().st_size for f in fonts))}):")
        for f in fonts:
            print(f"  {f}")
    fams = unnamed_families(s)
    if fams:
        print("\n@font-face families shipped but named in no shipped CSS/HTML font-family "
              "(check JS before cutting):")
        for fam, size in fams:
            print(f"  {kb(size):>12}  {fam}")
    if s.dynamic:
        print(f"\npaths computed at run time ({len(s.dynamic)}); list their files in {INCLUDE_FILE} if they are not reached already:")
        for d in s.dynamic:
            print(f"  {d}")
    if s.warnings:
        print(f"\nwarnings ({len(s.warnings)}):")
        for w in s.warnings:
            print(f"  {w}")
    if s.errors:
        print(f"\nERRORS ({len(s.errors)}):")
        for e in s.errors:
            print(f"  {e}")
    return inc_bytes, exc_bytes


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("folder", type=Path)
    ap.add_argument("--out", type=Path, help="folder for <slug>-<version>-chrome.zip")
    ap.add_argument("--report", action="store_true", help="build nothing; list what would go in and what not")
    ap.add_argument("--files", action="store_true", help="also list every included file and why")
    ap.add_argument("--include", action="append", default=[], metavar="GLOB",
                    help="also ship files matching GLOB (added to package-include.txt; repeatable)")
    a = ap.parse_args(argv)
    if not (a.folder / "manifest.json").is_file():
        print(f"no manifest.json in {a.folder}", file=sys.stderr)
        return 2
    if not a.report and not a.out:
        ap.error("give --out <dir> or --report")
    s = scan(a.folder, a.include)
    inc_bytes, exc_bytes = print_summary(s, a.files)
    if a.report:
        print(f"\nwould save {kb(exc_bytes)} against zipping the whole folder")
        return 1 if s.errors else 0
    if s.errors:
        print("\nno zip written: fix the errors above first", file=sys.stderr)
        return 1
    for why in refusals(s, a.include):
        print(f"\nno zip written: {why}", file=sys.stderr)
        return 1
    dest = a.out / zip_name(s)
    digest = build_zip(s, dest)
    print(f"\nwrote {dest} ({kb(dest.stat().st_size)})\nsha256 {digest}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
