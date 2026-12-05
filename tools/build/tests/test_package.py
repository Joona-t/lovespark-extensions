"""Tests for tools/build/package.py.  Run from the repo root:

    python -m unittest discover -s tools/build/tests -v
"""
from __future__ import annotations

import contextlib
import io
import json
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
REPO = HERE.parent.parent.parent

import package  # noqa: E402

PNG = b"\x89PNG\r\n\x1a\n" + b"\0" * 32


def write(root: Path, rel: str, data: str | bytes):
    p = root / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(data.encode() if isinstance(data, str) else data)


def fixture(root: Path) -> Path:
    """A tiny extension with something of every kind, shipped and not."""
    ext = root / "tiny-ext"
    write(ext, "manifest.json", json.dumps({
        "manifest_version": 3, "name": "__MSG_extName__", "version": "1.2.3", "default_locale": "en",
        "icons": {"16": "icons/icon16.png"},
        "action": {"default_popup": "popup.html", "default_icon": {"16": "icons/icon16.png"}},
        "background": {"service_worker": "background.js"},
        "content_scripts": [{"matches": ["<all_urls>"], "js": ["content.js"], "css": ["content.css"]}],
        "web_accessible_resources": [{"resources": ["img/*.png"], "matches": ["<all_urls>"]}],
        "declarative_net_request": {"rule_resources": [{"id": "r", "enabled": True, "path": "rules.json"}]},
    }))
    write(ext, "_locales/en/messages.json", '{"extName": {"message": "Tiny"}}')
    write(ext, "icons/icon16.png", PNG)
    write(ext, "popup.html", '<link rel="stylesheet" href="lib/base.css"><img src="mascot-32.png" alt="Sparky">'
                             '<a href="https://example.com">x</a><a href="help.html">help</a><script src="popup.js"></script>')
    write(ext, "help.html", "<p>help</p>")
    write(ext, "popup.js", "chrome.tabs.create({url: `blocked.html?${q}`}); const u = chrome.runtime.getURL(name);")
    write(ext, "blocked.html", "<p>blocked</p>")
    write(ext, "lib/base.css", "@import url('tokens.css'); @font-face { font-family: 'Used'; src: url(fonts/used.woff2); }"
                               "@font-face { font-family: 'Never'; src: url(fonts/never.woff2); } body { font-family: 'Used', serif; }")
    write(ext, "lib/tokens.css", ":root { --x: 1; }")
    write(ext, "lib/fonts/used.woff2", b"wOF2used")
    write(ext, "lib/fonts/never.woff2", b"wOF2never")
    write(ext, "lib/fonts/orphan.woff2", b"wOF2orphan")
    write(ext, "background.js", "importScripts('lib/stats.js');")
    write(ext, "lib/stats.js", "// stats")
    write(ext, "lib/unused.js", "// never loaded")
    write(ext, "content.js", "// content")
    write(ext, "content.css", "a { color: red; }")
    write(ext, "img/a.png", PNG)
    write(ext, "rules.json", "[]")
    write(ext, "mascot-32.png", PNG)
    write(ext, "LICENSE", "MIT")
    write(ext, "package-include.txt", "# getURL(name) in popup.js only opens pages listed above\n")
    # never shipped
    write(ext, "README.md", "# readme")
    write(ext, "tests/test_x.js", "// test")
    write(ext, "docs/notes.txt", "notes")
    write(ext, "screenshots/s.png", PNG)
    write(ext, "cws-shots/c.png", PNG)
    write(ext, "old.zip", b"PK")
    write(ext, ".DS_Store", b"\0")
    write(ext, "node_modules/x/index.js", "//")
    write(ext, "generate_icons.py", "print()")
    write(ext, "source.psd", b"8BPS")
    return ext


def run(argv: list[str]) -> tuple[int, str]:
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
        code = package.main(argv)
    return code, buf.getvalue()


class PackageTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.ext = fixture(self.root)

    def tearDown(self):
        self.tmp.cleanup()

    def test_build_refuses_unacknowledged_computed_paths(self):
        (self.ext / "package-include.txt").unlink()
        code, text = run([str(self.ext), "--out", str(self.root / "out")])
        self.assertEqual(code, 1)
        self.assertIn("computed at run time", text)
        self.assertFalse((self.root / "out").exists())
        code, _ = run([str(self.ext), "--report"])
        self.assertEqual(code, 0)  # a report still lists them without failing

    def build(self, out: str = "out") -> Path:
        code, text = run([str(self.ext), "--out", str(self.root / out)])
        self.assertEqual(code, 0, text)
        return self.root / out / "tiny-ext-1.2.3-chrome.zip"

    def test_includes_everything_reached(self):
        names = set(zipfile.ZipFile(self.build()).namelist())
        want = {"manifest.json", "_locales/en/messages.json", "icons/icon16.png", "popup.html", "help.html",
                "popup.js", "blocked.html", "lib/base.css", "lib/tokens.css", "lib/fonts/used.woff2",
                "lib/fonts/never.woff2", "background.js", "lib/stats.js", "content.js", "content.css",
                "img/a.png", "rules.json", "mascot-32.png", "LICENSE"}
        self.assertEqual(names, want)

    def test_excluded_files_stay_out(self):
        names = set(zipfile.ZipFile(self.build()).namelist())
        for bad in ("README.md", "tests/test_x.js", "docs/notes.txt", "screenshots/s.png", "cws-shots/c.png",
                    "old.zip", ".DS_Store", "node_modules/x/index.js", "generate_icons.py", "source.psd",
                    "lib/unused.js", "lib/fonts/orphan.woff2"):
            self.assertNotIn(bad, names)

    def test_include_list_and_never_list(self):
        write(self.ext, "package-include.txt", "# loaded by a computed path\nlib/unused.js\n**/*.md\nnope/*.js\n")
        code, text = run([str(self.ext), "--out", str(self.root / "out")])
        self.assertEqual(code, 0, text)
        names = set(zipfile.ZipFile(self.root / "out" / "tiny-ext-1.2.3-chrome.zip").namelist())
        self.assertIn("lib/unused.js", names)
        self.assertNotIn("README.md", names)          # never shipped, even when listed
        self.assertNotIn("package-include.txt", names)
        self.assertIn("'nope/*.js' matches no file", text)

    def test_deterministic_bytes(self):
        a = self.build("a").read_bytes()
        (self.ext / "popup.js").touch()  # a newer mtime must not change the zip
        b = self.build("b").read_bytes()
        self.assertEqual(a, b)
        info = zipfile.ZipFile(self.root / "a" / "tiny-ext-1.2.3-chrome.zip").infolist()
        self.assertEqual([i.filename for i in info], sorted(i.filename for i in info))
        self.assertTrue(all(i.date_time == (1980, 1, 1, 0, 0, 0) for i in info))

    def test_reports_dynamic_paths_and_unused_fonts(self):
        code, text = run([str(self.ext), "--report"])
        self.assertEqual(code, 0, text)
        self.assertIn("getURL(name)", text)
        self.assertIn("lib/fonts/orphan.woff2", text)  # no shipped CSS names it
        self.assertRegex(text, r"@font-face families[^\n]*\n\s+[\d.,]+ KB\s+never\n")  # declared, never used
        self.assertFalse((self.root / "out").exists())  # --report builds nothing

    def test_case_mismatch_fails(self):
        (self.ext / "mascot-32.png").rename(self.ext / "Mascot-32.png")
        code, text = run([str(self.ext), "--report"])
        self.assertEqual(code, 1)
        self.assertIn("popup.html: mascot-32.png (file on disk is 'Mascot-32.png'", text)
        code, _ = run([str(self.ext), "--out", str(self.root / "out")])
        self.assertEqual(code, 1)
        self.assertFalse((self.root / "out").exists())  # no zip from a broken folder

    def test_missing_file_fails(self):
        (self.ext / "lib" / "tokens.css").unlink()
        code, text = run([str(self.ext), "--report"])
        self.assertEqual(code, 1)
        self.assertIn("lib/base.css: lib/tokens.css (missing)", text)

    def test_missing_manifest_file_fails(self):
        (self.ext / "rules.json").unlink()
        code, text = run([str(self.ext), "--report"])
        self.assertEqual(code, 1)
        self.assertIn("rules.json (missing)", text)

    def test_are_you_cooked_fails_on_mascot_case(self):
        """The real past defect: popup.html asks for mascot.png, the file is Mascot.png."""
        ext = REPO / "productivity" / "are-you-cooked"
        if not ext.is_dir():
            self.skipTest("productivity/are-you-cooked not in this checkout")
        if "mascot.png" in {p.name for p in ext.iterdir()}:
            self.skipTest("are-you-cooked has been fixed: mascot.png now exists with that case")
        code, text = run([str(ext), "--report"])
        self.assertEqual(code, 1)
        self.assertIn("popup.html: mascot.png (file on disk is 'Mascot.png'", text)

    def test_include_flag_adds_to_include_file(self):
        """--include is how tools/ship passes the registry's ship_include."""
        code, text = run([str(self.ext), "--out", str(self.root / "out"), "--include", "lib/unused.js"])
        self.assertEqual(code, 0, text)
        names = set(zipfile.ZipFile(self.root / "out" / "tiny-ext-1.2.3-chrome.zip").namelist())
        self.assertIn("lib/unused.js", names)

    def test_include_flag_acknowledges_computed_paths(self):
        (self.ext / "package-include.txt").unlink()
        s = package.scan(self.ext, ["blocked.html"])
        self.assertEqual(package.refusals(s, ["blocked.html"]), [])
        self.assertEqual(len(package.refusals(package.scan(self.ext))), 1)

    def test_zip_bytes_equal_written_zip(self):
        s = package.scan(self.ext)
        self.assertEqual(package.zip_bytes(s), self.build().read_bytes())

    def test_reserved_underscore_names_fail(self):
        """Chrome refuses to load an extension with a file or folder starting with '_'
        (only _locales is allowed); the release gate used to check this on its own."""
        write(self.ext, "_gen/x.js", "//")
        write(self.ext, "background.js", "importScripts('lib/stats.js', '_gen/x.js');")
        code, text = run([str(self.ext), "--report"])
        self.assertEqual(code, 1)
        self.assertIn("_gen/x.js (names starting with '_' are reserved by Chrome)", text)

    def test_legal_files_ship(self):
        write(self.ext, "NOTICE", "third-party notices")
        write(self.ext, "LICENSE-fonts.txt", "OFL")
        write(self.ext, "docs/LICENSE", "not at the root")
        names = set(zipfile.ZipFile(self.build()).namelist())
        self.assertTrue({"LICENSE", "NOTICE", "LICENSE-fonts.txt"} <= names)
        self.assertNotIn("docs/LICENSE", names)

    def test_theme_images_are_reached(self):
        m = json.loads((self.ext / "manifest.json").read_text())
        m["theme"] = {"images": {"theme_frame": "theme/frame.png"}}
        write(self.ext, "manifest.json", json.dumps(m))
        write(self.ext, "theme/frame.png", PNG)
        s = package.scan(self.ext)
        self.assertEqual(s.included["theme/frame.png"], "manifest theme.images.theme_frame")


if __name__ == "__main__":
    unittest.main()
