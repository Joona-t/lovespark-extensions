"""Tests for tools/ship against a local fake Chrome Web Store.

Run from the repo root:  python3 -m unittest discover -s tools/ship/tests -v
Nothing here talks to Google: every URL is http://127.0.0.1:<port>, and the
Keychain reader is replaced by a function that fails the test if called.
Each guard has a test that fails when the guard is removed.
"""

from __future__ import annotations

import contextlib
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
import urllib.request
import zipfile
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE))

import cws  # noqa: E402
import gate  # noqa: E402
import package as builder  # noqa: E402  tools/build/package.py, put on sys.path by gate
import ship  # noqa: E402
from fake_cws import FakeCWS, Item  # noqa: E402

PUB = "fake-publisher-0001"
EMAIL = "ship-test@fake-project.iam.gserviceaccount.com"
BIG1, BIG2, SMALL, SMALL2 = "a" * 32, "b" * 32, "c" * 32, "d" * 32


def _keychain_forbidden(service):
    raise AssertionError("tests must never read the Keychain")


# A stand-in for the real ls-check (no browser, no contrast audit): prints the
# same JSON shape, fails the rule ids listed in FAKE_LS_FAIL, and records the
# folder and LOVESPARK_SHARED_LIB it was called with.
FAKE_LS_CHECK = """#!{python}
import json, os, sys
fails = [x for x in os.environ.get("FAKE_LS_FAIL", "").split(",") if x]
with open(os.environ["FAKE_LS_LOG"], "a") as f:
    f.write(json.dumps({{"argv": sys.argv[1:], "lib": os.environ.get("LOVESPARK_SHARED_LIB")}}) + "\\n")
warns = [x for x in os.environ.get("FAKE_LS_WARN", "").split(",") if x]
checks = [{{"id": i, "passed": False, "severity": "fail"}} for i in fails]
checks += [{{"id": i, "passed": False, "severity": "warn"}} for i in warns]
checks.append({{"id": "OK-1", "passed": True, "severity": "fail"}})
# Like the real tool in --json mode: warnings are reported as warnings and do
# not change the exit code, with or without --strict.
print(json.dumps({{"tool": "ls-check", "categories": {{"a11y": checks}},
                  "summary": {{"total_pass": 1, "total_fail": len(fails), "total_warn": len(warns)}}}}, indent=2))
sys.exit(1 if fails else 0)
"""


# A stand-in for the GitHub CLI: `gh pr list ... --json` prints the pull requests in
# FAKE_GH_PRS (a JSON list of {number, title, headRefName, files}) without their
# files, and `gh pr diff N --name-only` prints that pull request's files.
FAKE_GH = """#!{python}
import json, os, sys
if os.environ.get("FAKE_GH_FAIL"):
    sys.stderr.write("gh: could not connect\\n"); sys.exit(1)
prs = json.loads(os.environ.get("FAKE_GH_PRS") or "[]")
a = sys.argv[1:]
if a[:2] == ["pr", "list"]:
    print(json.dumps([{{k: v for k, v in p.items() if k != "files"}} for p in prs]))
elif a[:2] == ["pr", "diff"]:
    [pr] = [p for p in prs if str(p["number"]) == a[2]]
    print("\\n".join(pr["files"]))
else:
    sys.exit(2)
"""


class Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.keydir = tempfile.mkdtemp(prefix="ship-key-")
        key = os.path.join(cls.keydir, "k.pem")
        subprocess.run(["openssl", "genpkey", "-algorithm", "RSA", "-pkeyopt",
                        "rsa_keygen_bits:2048", "-out", key], check=True, capture_output=True)
        cls.private_pem = Path(key).read_text()
        cls.public_pem = subprocess.run(["openssl", "pkey", "-in", key, "-pubout"],
                                        check=True, capture_output=True, text=True).stdout
        shutil.rmtree(cls.keydir)
        cls.sa = {"type": "service_account", "project_id": "fake",
                  "private_key_id": "0123456789abcdef0123456789abcdef01234567",
                  "private_key": cls.private_pem, "client_email": EMAIL,
                  "token_uri": "https://oauth2.googleapis.com/token"}
        cls.sa_json = json.dumps(cls.sa)

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="ship-test-"))
        self.state = self.tmp / "state"
        self.fake = FakeCWS(PUB, self.public_pem, EMAIL).start()
        self.fake.items = {BIG1: Item("1.1.41"), BIG2: Item("1.1.2"),
                           SMALL: Item("1.0.5"), SMALL2: Item("2.0.0")}
        self.registry = self.tmp / "store-items.json"
        self.registry.write_text(json.dumps({"items": [
            {"store_name": "Big One", "store_id": BIG1, "folder": "ext/big1",
             "store_version": "1.1.41", "users": 1906},
            {"store_name": "Big Two", "store_id": BIG2, "folder": "ext/big2",
             "store_version": "1.1.2", "users": 312},
            {"store_name": "Not Yet", "store_id": None, "folder": "ext/nullid",
             "store_version": "1.0.0", "users": 100},
            {"store_name": "Small Thing", "approved_name": "Small Thing - LoveSpark",
             "store_id": SMALL, "folder": "ext/small", "store_version": "1.0.5", "users": 9},
            {"store_name": "Small Two", "store_id": SMALL2, "folder": "ext/small2",
             "store_version": "2.0.0", "users": 5},
        ]}))
        bindir = self.tmp / "bin"
        bindir.mkdir()
        (bindir / "ls-check").write_text(FAKE_LS_CHECK.format(python=sys.executable))
        (bindir / "ls-check").chmod(0o755)
        (bindir / "gh").write_text(FAKE_GH.format(python=sys.executable))
        (bindir / "gh").chmod(0o755)
        self.ls_log = self.tmp / "ls-check-calls.jsonl"
        self.fleet = self.tmp / "fleet-test"
        self.fleet.mkdir()
        self.patches = [
            mock.patch.dict(os.environ, {cws.ENV_SA: self.sa_json,
                                         ship.ENV_PUBLISHER: PUB,
                                         "PATH": f"{bindir}{os.pathsep}{os.environ.get('PATH', '')}",
                                         "FAKE_LS_LOG": str(self.ls_log), "FAKE_LS_FAIL": "", "FAKE_LS_WARN": "",
                                         "FAKE_GH_PRS": "[]", "FAKE_GH_FAIL": ""}),
            mock.patch.object(cws, "_keychain_read", _keychain_forbidden),
            mock.patch.object(ship, "_SLEEP", lambda s: None),
        ]
        for p in self.patches:
            p.start()
        self.prev = self.make_ext("ext/small", version="1.0.5", name="Small Thing - LoveSpark")
        self.prev_manifest = self.tmp / "prev-small.json"
        shutil.copy(self.prev / "manifest.json", self.prev_manifest)

    def tearDown(self):
        for p in reversed(self.patches):
            p.stop()
        self.fake.stop()
        shutil.rmtree(self.tmp)

    # ----------------------------------------------------------- helpers

    def make_ext(self, rel, *, version, name, perms=("storage",), hosts=(),
                 matches=("https://www.example.com/*",), msg_name=True):
        d = self.tmp / rel
        if d.exists():
            shutil.rmtree(d)
        (d / "icons").mkdir(parents=True)
        (d / "_locales" / "en").mkdir(parents=True)
        (d / "lib").mkdir()
        m = {"manifest_version": 3, "name": "__MSG_extName__" if msg_name else name,
             "version": version, "default_locale": "en",
             "icons": {"16": "icons/icon16.png"},
             "permissions": list(perms), "host_permissions": list(hosts),
             "background": {"service_worker": "background.js"},
             "action": {"default_popup": "popup.html"},
             "content_scripts": [{"matches": list(matches), "js": ["content.js"]}]}
        (d / "manifest.json").write_text(json.dumps(m, indent=1))
        (d / "_locales/en/messages.json").write_text(json.dumps(
            {"extName": {"message": name}}))
        (d / "icons/icon16.png").write_bytes(b"\x89PNG fake")
        (d / "background.js").write_text("importScripts('lib/helper.js');\n")
        (d / "lib/helper.js").write_text("// helper\n")
        (d / "content.js").write_text("console.log('hi');\n")
        (d / "popup.html").write_text('<link rel="stylesheet" href="popup.css">'
                                      '<script src="popup.js"></script>'
                                      '<img src="mascot.png" alt="Sparky">')
        (d / "popup.css").write_text("body{background:url('icons/icon16.png')}")
        (d / "popup.js").write_text("const x = 1;\n")
        (d / "mascot.png").write_bytes(b"\x89PNG mascot")
        (d / "README.md").write_text("dev notes, not shipped\n")
        (d / "LICENSE").write_text("MIT\n")
        return d

    def run_cli(self, *argv):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = ship.main(["--registry", str(self.registry), "--state-dir", str(self.state),
                              "--root", str(self.tmp), "--base-url", self.fake.base_url,
                              "--token-url", self.fake.token_url,
                              "--fleet-test", str(self.fleet), *argv])
        return code, out.getvalue(), err.getvalue()

    def client(self, **kw):
        return cws.Client(publisher_id=PUB, base_url=self.fake.base_url,
                          token_url=self.fake.token_url, sleep=lambda s: None, **kw)

    def release_small(self, version="1.0.6", *extra):
        self.make_ext("ext/small", version=version, name="Small Thing - LoveSpark")
        return self.run_cli("release", str(self.tmp / "ext/small"),
                            "--previous", str(self.prev_manifest), *extra)

    def add_submissions(self, *entries):
        for key, days_ago in entries:
            gate.append_jsonl(self.state / "submissions.jsonl", {
                "ts": (datetime.now(timezone.utc) - timedelta(days=days_ago)).isoformat(),
                "store_id": key, "item_key": key, "version": "0", "sha256": "0"})


# ======================================================================= API

class TestPublishType(Base):
    def test_fake_rejects_wrong_publish_type_as_google_documents(self):
        """The fake itself refuses PUBLIC (not in the PublishType enum) with
        HTTP 400 INVALID_ARGUMENT, the AIP-193 error shape."""
        tok = self.client().access_token()
        self.fake.items[SMALL].uploaded = "1.0.6"
        req = urllib.request.Request(
            f"{self.fake.base_url}/v2/publishers/{PUB}/items/{SMALL}:publish",
            data=json.dumps({"publishType": "PUBLIC"}).encode(), method="POST",
            headers={"Authorization": f"Bearer {tok}", "Content-Type": "application/json"})
        with self.assertRaises(urllib.error.HTTPError) as cm:
            urllib.request.urlopen(req)
        self.assertEqual(cm.exception.code, 400)
        err = json.loads(cm.exception.read())["error"]
        cm.exception.close()
        self.assertEqual(err["status"], "INVALID_ARGUMENT")
        self.assertIn("PUBLIC", err["message"])

    def test_client_refuses_invalid_publish_type_before_sending(self):
        for bad in ("PUBLIC", "TRUSTED_TESTERS", "", "default_publish"):
            with self.assertRaises(ValueError):
                self.client().publish(SMALL, bad)
        self.assertEqual(self.fake.calls("publish"), [])

    def test_release_sends_default_publish_and_block_on_warnings(self):
        code, out, err = self.release_small("1.0.6", "--yes-publish")
        self.assertEqual(code, 0, out + err)
        [pub] = self.fake.calls("publish")
        self.assertEqual(pub["json"], {"publishType": "DEFAULT_PUBLISH", "blockOnWarnings": True})
        self.assertIn("RELEASED", out)

    def test_staged_flag_sends_staged_publish(self):
        code, out, err = self.release_small("1.0.6", "--yes-publish", "--staged")
        self.assertEqual(code, 0, out + err)
        self.assertEqual(self.fake.calls("publish")[0]["json"]["publishType"], "STAGED_PUBLISH")


class TestUploadState(Base):
    def test_upload_polled_until_succeeded_before_publish(self):
        self.fake.upload_polls = 3
        code, out, err = self.release_small("1.0.6", "--yes-publish")
        self.assertEqual(code, 0, out + err)
        verbs = [r["verb"] for r in self.fake.requests]
        up, pub = verbs.index("upload"), verbs.index("publish")
        self.assertEqual(verbs[up + 1:pub], ["fetchStatus"] * 3)

    def test_failed_upload_is_not_published(self):
        self.fake.upload_final = "FAILED"
        code, out, err = self.release_small("1.0.6", "--yes-publish")
        self.assertEqual(code, 3)
        self.assertEqual(self.fake.calls("publish"), [])
        self.assertIn("FAILED", err)

    def test_failed_after_polling_is_not_published(self):
        self.fake.upload_polls, self.fake.upload_final = 2, "FAILED"
        code, out, err = self.release_small("1.0.6", "--yes-publish")
        self.assertEqual(code, 3)
        self.assertEqual(self.fake.calls("publish"), [])

    def test_upload_poll_timeout(self):
        self.fake.upload_polls = 50
        code, out, err = self.release_small("1.0.6", "--yes-publish", "--poll-interval", "1",
                                            "--upload-timeout", "3")
        self.assertEqual(code, 3)
        self.assertIn("still IN_PROGRESS", err)
        self.assertEqual(len(self.fake.calls("fetchStatus")), 1 + 3)  # gate read + 3 polls
        self.assertEqual(self.fake.calls("publish"), [])


class TestRetries(Base):
    def test_429_then_success(self):
        self.fake.inject.append(("GET", ":fetchStatus", 429))
        st = self.client().fetch_status(SMALL)
        self.assertEqual(st["itemId"], SMALL)
        self.assertEqual(len(self.fake.calls("fetchStatus")), 2)

    def test_500_then_success(self):
        self.fake.inject.append(("GET", ":fetchStatus", 500))
        self.client().fetch_status(SMALL)
        self.assertEqual(len(self.fake.calls("fetchStatus")), 2)

    def test_400_not_retried(self):
        self.fake.inject.append(("GET", ":fetchStatus", 400))
        with self.assertRaises(cws.CWSError) as cm:
            self.client().fetch_status(SMALL)
        self.assertEqual(cm.exception.status, 400)
        self.assertEqual(len(self.fake.calls("fetchStatus")), 1)

    def test_retries_give_up_after_max_tries(self):
        self.fake.inject += [("GET", ":fetchStatus", 503)] * 5
        with self.assertRaises(cws.CWSError) as cm:
            self.client(max_tries=3).fetch_status(SMALL)
        self.assertEqual(cm.exception.status, 503)
        self.assertEqual(len(self.fake.calls("fetchStatus")), 3)

    def test_429_on_upload_then_success(self):
        self.fake.inject.append(("POST", ":upload", 429))
        code, out, err = self.release_small("1.0.6", "--yes-publish")
        self.assertEqual(code, 0, out + err)
        self.assertEqual(len(self.fake.calls("upload")), 2)


class TestAuth(Base):
    def test_jwt_is_signed_and_claims_match_google_doc(self):
        self.client().fetch_status(SMALL)
        [t] = self.fake.token_requests
        self.assertEqual(t["form"]["grant_type"], ["urn:ietf:params:oauth:grant-type:jwt-bearer"])
        # the fake verified the RS256 signature and claims, or no token would exist
        self.assertEqual(len(self.fake.tokens), 1)

    def test_non_https_url_refused(self):
        with self.assertRaises(ValueError):
            cws.Client(publisher_id=PUB, base_url="http://example.com")
        with self.assertRaises(ValueError):
            cws.Client(publisher_id=PUB, token_url="http://oauth.example.com/token")

    def test_missing_key_is_api_error(self):
        with mock.patch.dict(os.environ, {cws.ENV_SA: ""}), \
                mock.patch.object(cws, "_keychain_read", lambda s: None):
            code, out, err = self.run_cli("status", SMALL)
        self.assertEqual(code, 3)
        self.assertIn("no service-account key", err)


# ======================================================================= gate

class TestKeychainHex(unittest.TestCase):
    """`security find-generic-password -w` prints the value as hex when it holds a
    newline, and the JSON key Google downloads is multi-line. Found 2026-12-06 on
    the first real Keychain item: the reader returned hex, so the key was "not valid JSON"."""

    def _run(self, stdout):
        done = subprocess.CompletedProcess(args=[], returncode=0, stdout=stdout, stderr="")
        with mock.patch.object(cws.subprocess, "run", return_value=done):
            return cws._keychain_read("lovespark-cws-sa")

    def test_multiline_value_comes_back_decoded(self):
        key = '{\n  "type": "service_account",\n  "client_email": "x@y"\n}\n'
        self.assertEqual(json.loads(self._run(key.encode().hex() + "\n"))["type"], "service_account")

    def test_one_line_value_unchanged(self):
        key = '{"type": "service_account"}'
        self.assertEqual(self._run(key + "\n"), key)

    def test_hex_that_is_not_json_left_alone(self):
        self.assertEqual(self._run("deadbeef\n"), "deadbeef")


class TestTlsAndPublisher(Base):
    def test_system_ca_added_when_python_has_none(self):
        # 2026-12-06: python.org Python on macOS, no CA certificates -> CERTIFICATE_VERIFY_FAILED
        fake_ctx = mock.Mock()
        fake_ctx.get_ca_certs.return_value = []
        with mock.patch.object(cws.ssl, "create_default_context", return_value=fake_ctx), \
                mock.patch.dict(os.environ, {"SSL_CERT_FILE": ""}), \
                mock.patch.object(cws.os.path, "exists", return_value=True):
            cws._tls_context()
        fake_ctx.load_verify_locations.assert_called_once_with(cafile=cws.SYSTEM_CA_FILE)

    def test_loaded_ca_left_alone(self):
        fake_ctx = mock.Mock()
        fake_ctx.get_ca_certs.return_value = [{"subject": "x"}]
        with mock.patch.object(cws.ssl, "create_default_context", return_value=fake_ctx):
            cws._tls_context()
        fake_ctx.load_verify_locations.assert_not_called()

    def test_publisher_from_keychain_when_nothing_else_set(self):
        seen = []
        def kc(service):
            seen.append(service)
            return PUB if service == cws.KEYCHAIN_PUBLISHER else None
        with mock.patch.dict(os.environ, {ship.ENV_PUBLISHER: ""}), \
                mock.patch.object(cws, "_keychain_read", kc):
            code, out, err = self.run_cli("status", SMALL)
        self.assertEqual(code, 0, err)
        self.assertIn(cws.KEYCHAIN_PUBLISHER, seen)


class TestJustified(unittest.TestCase):
    LIVE = {"permissions": ["storage"]}
    NEW = {"permissions": ["storage", "unlimitedStorage", "alarms", "contextMenus"]}

    def test_holds_notes_1_0_48_as_submitted(self):
        # the real refusal: publish failed with INVALID_ITEM_METADATA
        ok, why = gate.check_justified(self.NEW, self.LIVE, {})
        self.assertFalse(ok)
        for p in ("unlimitedStorage", "alarms", "contextMenus"):
            self.assertIn(p, why)

    def test_passes_once_listed(self):
        it = {"justified_permissions": ["unlimitedStorage", "alarms", "contextMenus"]}
        self.assertTrue(gate.check_justified(self.NEW, self.LIVE, it)[0])

    def test_removed_or_kept_permissions_need_nothing(self):
        # Cozy / Dyslexia Reader 1.0.37 dropped tabs: published fine
        self.assertTrue(gate.check_justified({"permissions": ["storage"]},
                                             {"permissions": ["storage", "tabs"]}, {})[0])

    def test_host_permissions_not_counted(self):
        # cursor pack 1.1.46 added host_permissions <all_urls> and published fine
        self.assertTrue(gate.check_justified({"permissions": ["storage"], "host_permissions": ["<all_urls>"]},
                                             {"permissions": ["storage"]}, {})[0])


class TestWarningsEvidence(unittest.TestCase):
    """A manifest wider key by key passes only when Chromium's warning comparison was
    recorded for exactly these manifests and adds nothing (2026-12-06: cursor pack
    host_permissions <all_urls> under a live <all_urls> content script adds no warning;
    the Dyslexia Reader's tabs adds "Read your browsing history")."""
    NEW = {"manifest_version": 3, "version": "1.0.1", "permissions": ["storage", "tabs"]}
    OLD = {"manifest_version": 3, "version": "1.0.0", "permissions": ["storage"]}

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp)

    def _rec(self, **kw):
        rec = {"digest": gate.warning_digest(self.NEW, self.OLD), "added": [], "live_warnings": []}
        rec.update(kw)
        f = gate.warnings_evidence_path(self.tmp, "cat/ext")
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(json.dumps(rec))

    def test_structural_widening_still_detected(self):
        self.assertFalse(gate.check_permissions(self.NEW, self.OLD)[0])

    def test_no_evidence_holds(self):
        self.assertFalse(gate.check_warnings_evidence(self.tmp, "cat/ext", self.NEW, self.OLD)[0])

    def test_added_warning_holds(self):
        self._rec(added=["Read your browsing history"])
        ok, why = gate.check_warnings_evidence(self.tmp, "cat/ext", self.NEW, self.OLD)
        self.assertFalse(ok)
        self.assertIn("Read your browsing history", why)

    def test_evidence_for_other_manifests_holds(self):
        self._rec()
        other = dict(self.NEW, permissions=["storage", "tabs", "history"])
        self.assertFalse(gate.check_warnings_evidence(self.tmp, "cat/ext", other, self.OLD)[0])

    def test_matching_evidence_with_nothing_added_passes(self):
        self._rec()
        self.assertTrue(gate.check_warnings_evidence(self.tmp, "cat/ext", self.NEW, self.OLD)[0])

    def test_version_alone_does_not_invalidate(self):
        self._rec()
        self.assertTrue(gate.check_warnings_evidence(self.tmp, "cat/ext", dict(self.NEW, version="1.0.2"), self.OLD)[0])


class TestLiftCap(Base):
    def test_cap_holds_then_lift_passes_and_is_recorded(self):
        self.add_submissions(("x1", 1), ("x2", 1), ("x3", 1))
        args = ("check", str(self.tmp / "ext/small"), "--previous", str(self.prev_manifest))
        code, out, err = self.run_cli(*args)
        self.assertIn("HOLD  weekly cap", out, out + err)
        code, out, err = self.run_cli(*args, "--lift-cap", "Joona: All 12 now")
        self.assertIn("PASS  weekly cap: lifted", out, out + err)
        self.assertIn("Joona: All 12 now", (self.state / "skips.jsonl").read_text())


class TestStatusMissingIds(Base):
    def test_public_listing_without_store_id_is_named(self):
        d = json.loads(self.registry.read_text())
        d["items"][2]["status"] = "public"   # "Not Yet": a live listing nobody recorded the id of
        self.registry.write_text(json.dumps(d))
        code, out, err = self.run_cli("status")
        self.assertIn("public listing with no store id, never uploaded: Not Yet", out + err)

    def test_draft_without_store_id_is_quiet(self):
        code, out, err = self.run_cli("status")
        self.assertNotIn("never uploaded", out + err)


class TestGate(Base):
    def check(self, *extra):
        return self.run_cli("check", str(self.tmp / "ext/small"), "--previous",
                            str(self.prev_manifest), *extra)

    def test_check_passes_and_uploads_nothing(self):
        self.make_ext("ext/small", version="1.0.6", name="Small Thing - LoveSpark")
        code, out, err = self.check()
        self.assertEqual(code, 0, out + err)
        self.assertIn("GATE: PASS", out)
        self.assertEqual(self.fake.writes(), [])

    def test_equal_version_held(self):
        self.make_ext("ext/small", version="1.0.5", name="Small Thing - LoveSpark")
        code, out, _ = self.check()
        self.assertEqual(code, 2)
        self.assertIn("HOLD  version", out)

    def test_lower_version_held(self):
        self.make_ext("ext/small", version="1.0.4", name="Small Thing - LoveSpark")
        code, out, _ = self.check()
        self.assertEqual(code, 2)
        self.assertIn("not higher than live 1.0.5", out)

    def test_version_compared_with_fetch_status_not_stale_registry(self):
        self.fake.items[SMALL].published = ["1.0.9"]  # registry still says 1.0.5
        self.make_ext("ext/small", version="1.0.6", name="Small Thing - LoveSpark")
        code, out, _ = self.check()
        self.assertEqual(code, 2)
        self.assertIn("not higher than live 1.0.9 (fetchStatus)", out)

    def test_version_compares_numerically(self):
        self.assertTrue(gate.version_gt("1.0.10", "1.0.9"))
        self.assertFalse(gate.version_gt("1.0", "1.0.0"))

    def test_name_mismatch_held(self):
        self.make_ext("ext/small", version="1.0.6", name="Small Thing")  # store_name, not approved_name
        code, out, _ = self.check()
        self.assertEqual(code, 2)
        self.assertIn("HOLD  name", out)

    def test_name_resolved_through_locales(self):
        d = self.make_ext("ext/small", version="1.0.6", name="Small Thing - LoveSpark")
        self.assertEqual(gate.resolve_name(d, json.loads((d / "manifest.json").read_text())),
                         "Small Thing - LoveSpark")

    def test_widened_api_permission_held(self):
        self.make_ext("ext/small", version="1.0.6", name="Small Thing - LoveSpark",
                      perms=("storage", "tabs"))
        code, out, _ = self.check()
        self.assertEqual(code, 2)
        self.assertIn("permissions: +tabs", out)

    def test_widened_host_permission_held(self):
        self.make_ext("ext/small", version="1.0.6", name="Small Thing - LoveSpark",
                      hosts=("<all_urls>",))
        code, out, _ = self.check()
        self.assertEqual(code, 2)
        self.assertIn("host_permissions: +<all_urls>", out)

    def test_widened_content_script_match_held(self):
        self.make_ext("ext/small", version="1.0.6", name="Small Thing - LoveSpark",
                      matches=("https://*.example.com/*",))
        code, out, _ = self.check()
        self.assertEqual(code, 2)
        self.assertIn("content_scripts.matches", out)

    def test_narrowed_match_passes(self):
        old = {"content_scripts": [{"matches": ["*://*.youtube.com/*"]}]}
        new = {"content_scripts": [{"matches": ["https://www.youtube.com/*",
                                                "https://m.youtube.com/*"]}]}
        self.assertTrue(gate.check_permissions(new, old)[0])
        self.assertFalse(gate.check_permissions(old, new)[0])

    def test_no_previous_package_held(self):
        self.make_ext("ext/small", version="1.0.6", name="Small Thing - LoveSpark")
        code, out, _ = self.run_cli("check", str(self.tmp / "ext/small"))
        self.assertEqual(code, 2)
        self.assertIn("no previous package", out)

    def test_secret_file_in_folder_held(self):
        d = self.make_ext("ext/small", version="1.0.6", name="Small Thing - LoveSpark")
        (d / ".env").write_text("TOKEN=abc\n")
        code, out, _ = self.check()
        self.assertEqual(code, 2)
        self.assertIn("secret-like files in the folder: .env", out)

    def test_private_key_in_shipped_file_held(self):
        d = self.make_ext("ext/small", version="1.0.6", name="Small Thing - LoveSpark")
        (d / "popup.js").write_text("const k = `-----BEGIN PRIVATE KEY-----\nabc`;\n")
        code, out, _ = self.check()
        self.assertEqual(code, 2)
        self.assertIn("popup.js: contains a private key", out)

    def test_home_path_in_shipped_file_held(self):
        d = self.make_ext("ext/small", version="1.0.6", name="Small Thing - LoveSpark")
        (d / "content.js").write_text("const p = '/" + "Users/someone/project/file';\n")
        code, out, _ = self.check()
        self.assertEqual(code, 2)
        self.assertIn("absolute home path", out)

    def test_home_path_check_ignores_url_paths(self):
        """Real false positive: a Pink Ad Blocker rule has an assets-home-js URL path."""
        self.assertIsNone(gate.HOME_PATH.search(b'"/ninja/assets/' + b'home/js/app.js"'))
        self.assertIsNotNone(gate.HOME_PATH.search(b'"file:///' + b'Users/bob/x"'))

    def test_allow_list_flags_dev_files_and_ships_referenced_ones(self):
        d = self.make_ext("ext/small", version="1.0.6", name="Small Thing - LoveSpark")
        (d / "_metadata").mkdir()
        (d / "_metadata/verified_contents.json").write_text("{}")
        pkg = gate.build_package(d)
        ok, why = gate.check_package(pkg)
        self.assertTrue(ok, why)
        self.assertEqual(pkg.files, sorted({"manifest.json", "_locales/en/messages.json", "LICENSE",
                                            "icons/icon16.png", "background.js", "lib/helper.js",
                                            "content.js", "popup.html", "popup.css", "popup.js",
                                            "mascot.png"}))
        self.assertEqual([f for f, _ in pkg.left_out], ["README.md", "_metadata/verified_contents.json"])
        self.assertIn("left out: README.md", why)

    def test_unreferenced_file_held_not_dropped(self):
        """Real case: the cursor pack loads css/<pack>.css by a built path."""
        d = self.make_ext("ext/small", version="1.0.6", name="Small Thing - LoveSpark")
        (d / "css").mkdir()
        (d / "css/pink.css").write_text("*{cursor:url(x.svg)}")
        (d / "css/x.svg").write_text("<svg/>")  # the builder follows url() in a shipped stylesheet
        code, out, _ = self.check()
        self.assertEqual(code, 2)
        self.assertIn("not reached from the manifest", out)
        self.assertIn("css/pink.css", out)
        code, out, _ = self.check("--include", "css/*.css")
        self.assertEqual(code, 0, out)
        code, out, _ = self.check("--exclude", "css/*")
        self.assertEqual(code, 0, out)

    def test_include_ships_the_file(self):
        d = self.make_ext("ext/small", version="1.0.6", name="Small Thing - LoveSpark")
        (d / "css").mkdir()
        (d / "css/pink.css").write_text("*{}")
        pkg = gate.build_package(d, include=["css/*.css"])
        self.assertTrue(gate.check_package(pkg)[0])
        self.assertIn("css/pink.css", pkg.files)
        with zipfile.ZipFile(io.BytesIO(pkg.data)) as z:
            self.assertIn("css/pink.css", z.namelist())

    def test_missing_manifest_reference_held(self):
        d = self.make_ext("ext/small", version="1.0.6", name="Small Thing - LoveSpark")
        (d / "content.js").unlink()
        code, out, _ = self.check()
        self.assertEqual(code, 2)
        self.assertIn("content.js (missing)", out)
        self.assertIn("tools/build/package.py refuses", out)

    def test_zip_is_deterministic(self):
        d = self.make_ext("ext/small", version="1.0.6", name="Small Thing - LoveSpark")
        a = gate.build_package(d).sha256
        os.utime(d / "popup.js", (1, 1))
        self.assertEqual(a, gate.build_package(d).sha256)

    def test_null_store_id_held(self):
        self.make_ext("ext/nullid", version="1.0.1", name="Not Yet")
        code, out, _ = self.run_cli("release", str(self.tmp / "ext/nullid"), "--yes-publish")
        self.assertEqual(code, 2)
        self.assertIn("store_id null", out)
        self.assertEqual(self.fake.requests, [])

    def test_pending_review_held(self):
        self.fake.items[SMALL].submitted_state = "PENDING_REVIEW"
        self.fake.items[SMALL].submitted = ["1.0.5"]
        self.make_ext("ext/small", version="1.0.6", name="Small Thing - LoveSpark")
        code, out, _ = self.check()
        self.assertEqual(code, 2)
        self.assertIn("PENDING_REVIEW", out)

    def test_taken_down_held(self):
        self.fake.items[SMALL].taken_down = True
        self.make_ext("ext/small", version="1.0.6", name="Small Thing - LoveSpark")
        code, out, _ = self.check()
        self.assertEqual(code, 2)
        self.assertIn("taken down", out)


class TestRejectedAndCaps(Base):
    def test_rejected_hash_not_resubmitted(self):
        self.make_ext("ext/small", version="1.0.6", name="Small Thing - LoveSpark")
        code, out, _ = self.run_cli("check", str(self.tmp / "ext/small"),
                                    "--previous", str(self.prev_manifest))
        digest = out.split("sha256 ")[1].split()[0]
        gate.record_rejection(self.state, SMALL, digest)
        code, out, _ = self.release_small("1.0.6", "--yes-publish")
        self.assertEqual(code, 2)
        self.assertIn("rejected before", out)
        self.assertEqual(self.fake.writes(), [])

    def test_rejection_seen_in_status_is_remembered(self):
        code, out, err = self.release_small("1.0.6", "--yes-publish")
        self.assertEqual(code, 0, out + err)
        digest = json.loads((self.state / "releases.jsonl").read_text().splitlines()[-1])["sha256"]
        self.fake.items[SMALL].submitted_state = "REJECTED"
        code, out, err = self.run_cli("status", SMALL)
        self.assertEqual(code, 0, err)
        self.assertEqual(gate.rejected_hashes(self.state)[SMALL], [digest])

    def test_weekly_cap(self):
        self.add_submissions((SMALL2, 1), (BIG2, 2), (SMALL2, 6))
        code, out, _ = self.release_small("1.0.6", "--yes-publish")
        self.assertEqual(code, 2)
        self.assertIn("3 submissions in the last 7 days", out)
        self.assertEqual(self.fake.writes(), [])

    def test_weekly_cap_window_is_seven_days(self):
        self.add_submissions((SMALL2, 1), (BIG2, 2), (SMALL2, 8))
        code, out, err = self.release_small("1.0.6", "--yes-publish")
        self.assertEqual(code, 0, out + err)

    def test_release_counts_toward_cap(self):
        self.add_submissions((SMALL2, 1), (BIG2, 2))
        self.assertEqual(self.release_small("1.0.6", "--yes-publish")[0], 0)
        self.fake.items[SMALL].submitted_state = "PUBLISHED"
        code, out, _ = self.release_small("1.0.7", "--yes-publish")
        self.assertEqual(code, 2)
        self.assertIn("3 submissions", out)

    def test_last_released_package_is_the_default_previous(self):
        self.assertEqual(self.release_small("1.0.6", "--yes-publish")[0], 0)
        self.assertTrue((self.state / "packages" / SMALL / "1.0.6.zip").is_file())
        self.fake.items[SMALL].submitted_state = "PUBLISHED"
        self.make_ext("ext/small", version="1.0.7", name="Small Thing - LoveSpark",
                      perms=("storage", "tabs"))
        code, out, _ = self.run_cli("check", str(self.tmp / "ext/small"))
        self.assertEqual(code, 2)
        self.assertIn("permissions: +tabs", out)
        self.assertIn("last released package 1.0.6.zip", out)

    def test_unconfirmed_publish_is_an_error(self):
        real = self.fake._publish

        def lose_it(h, method, it, *rest):
            r = real(h, method, it, *rest)
            it.submitted, it.submitted_state = [], None  # store shows nothing
            return r

        self.fake._publish = lose_it
        code, out, err = self.release_small("1.0.6", "--yes-publish")
        self.assertEqual(code, 3)
        self.assertIn("does not show 1.0.6", err)

    def test_two_largest_never_in_same_week(self):
        self.add_submissions((BIG1, 3))
        self.make_ext("ext/big2", version="1.1.3", name="Big Two")
        prev = self.tmp / "prev-big2.json"
        prev.write_text((self.tmp / "ext/big2/manifest.json").read_text().replace("1.1.3", "1.1.2"))
        code, out, _ = self.run_cli("release", str(self.tmp / "ext/big2"), "--previous",
                                    str(prev), "--yes-publish")
        self.assertEqual(code, 2)
        self.assertIn("other of the two largest", out)
        self.assertEqual(self.fake.writes(), [])
        # a small item is not affected by the big-item rule
        self.assertEqual(self.release_small("1.0.6", "--yes-publish")[0], 0)

    def test_two_largest_after_seven_days_ok(self):
        self.add_submissions((BIG1, 8))
        self.make_ext("ext/big2", version="1.1.3", name="Big Two")
        prev = self.tmp / "prev-big2.json"
        prev.write_text((self.tmp / "ext/big2/manifest.json").read_text().replace("1.1.3", "1.1.2"))
        code, out, err = self.run_cli("release", str(self.tmp / "ext/big2"), "--previous",
                                      str(prev), "--yes-publish")
        self.assertEqual(code, 0, out + err)


# ================================================================ dry runs

class TestDryRun(Base):
    def test_release_without_yes_publish_sends_nothing(self):
        code, out, err = self.release_small("1.0.6")
        self.assertEqual(code, 0, out + err)
        self.assertEqual(self.fake.writes(), [])
        self.assertIn("DRY RUN", out)
        self.assertIn(f"POST {self.fake.base_url}/upload/v2/publishers/{PUB}/items/{SMALL}:upload", out)
        self.assertIn('"publishType": "DEFAULT_PUBLISH"', out)
        self.assertTrue((self.state / "dry-run" / f"{SMALL}-1.0.6.zip").is_file())
        self.assertFalse((self.state / "submissions.jsonl").exists())

    def test_rollback_without_yes_publish_sends_nothing(self):
        code, out, err = self.run_cli("rollback", SMALL, "--to", "1.0.4", "--reason", "test")
        self.assertEqual(code, 0, out + err)
        self.assertEqual(self.fake.writes(), [])
        self.assertIn(":rollback", out)

    def test_rollback_live(self):
        self.fake.items[SMALL].published = ["1.0.5"]
        code, out, err = self.run_cli("rollback", SMALL, "--to", "1.0.4", "--reason",
                                      "uninstalls doubled", "--yes-publish")
        self.assertEqual(code, 0, out + err)
        [rb] = self.fake.calls("rollback")
        # newVersion above both live (1.0.5) and the folder's manifest (1.0.5)
        self.assertEqual(rb["json"], {"targetCrxVersion": "1.0.4", "newVersion": "1.0.6",
                                      "rollbackReason": "uninstalls doubled",
                                      "validateOnly": False})

    def test_rollback_to_not_lower_held(self):
        code, out, _ = self.run_cli("rollback", SMALL, "--to", "1.0.5", "--reason", "x",
                                    "--yes-publish")
        self.assertEqual(code, 2)
        self.assertEqual(self.fake.writes(), [])

    def test_usage_error_is_64_not_held(self):
        code, _, _ = self.run_cli("rollback", SMALL, "--to", "1.0.4")
        self.assertEqual(code, 64)


# ============================================================== status etc.

class TestReadCommands(Base):
    def test_status_all_items_with_ids(self):
        code, out, err = self.run_cli("status")
        self.assertEqual(code, 0, err)
        lines = [json.loads(x) for x in out.splitlines()]
        self.assertEqual({x["store_id"] for x in lines}, {BIG1, BIG2, SMALL, SMALL2})

    def test_status_api_error_exit_3(self):
        self.fake.inject.append(("GET", ":fetchStatus", 403))
        code, out, err = self.run_cli("status", SMALL)
        self.assertEqual(code, 3)

    def test_metrics_pages_appended(self):
        row = lambda d: {"date": {"year": 2026, "month": 12, "day": d},
                         "metricValues": [{"metric": "users-7d", "value": "9"}]}
        self.fake.metric_pages = [[row(1), row(2)], [row(3)]]
        out_file = self.tmp / "metrics.jsonl"
        code, out, err = self.run_cli("metrics", SMALL, "--days", "3", "--out", str(out_file))
        self.assertEqual(code, 0, err)
        lines = [json.loads(x) for x in out_file.read_text().splitlines()]
        self.assertEqual([x["date"] for x in lines], ["2026-12-01", "2026-12-02", "2026-12-03"])
        self.assertEqual(lines[0]["metrics"], {"users-7d": "9"})
        q = self.fake.calls("queryMetrics")[0]["query"]
        self.assertEqual(q["metrics"], list(cws.METRICS))
        self.assertIn("timeSpec.firstDate.year", q)


# ================================================================== secrets

class TestSecretsNeverLeak(Base):
    def secrets(self):
        lines = [l for l in self.private_pem.splitlines() if len(l) > 20]
        toks = list(self.fake.tokens)
        return lines + toks + [self.sa["private_key_id"]]

    def assert_clean(self, *texts):
        for t in texts:
            for s in self.secrets():
                self.assertNotIn(s, t)

    def test_key_and_token_never_in_output_or_errors(self):
        self.fake.echo_secrets_in_errors = True
        self.fake.inject += [("GET", ":fetchStatus", 500), ("POST", ":publish", 400)]
        code, out, err = self.release_small("1.0.6", "--yes-publish")
        self.assertEqual(code, 3)
        self.assertTrue(self.fake.tokens)
        self.assertIn("[redacted]", err)  # the fake echoed the bearer token; it was scrubbed
        state_text = "".join(p.read_text() for p in self.state.glob("*.jsonl"))
        self.assert_clean(out, err, state_text)

    def test_exception_text_is_scrubbed(self):
        self.fake.echo_secrets_in_errors = True
        self.fake.inject.append(("GET", ":fetchStatus", 400))
        c = self.client()
        with self.assertRaises(cws.CWSError) as cm:
            c.fetch_status(SMALL)
        self.assert_clean(str(cm.exception), cm.exception.body, repr(cm.exception))

    def test_bad_key_json_not_echoed(self):
        broken = self.sa_json[:-5]
        with mock.patch.dict(os.environ, {cws.ENV_SA: broken}):
            code, out, err = self.run_cli("status", SMALL)
        self.assertEqual(code, 3)
        self.assertIn("not valid JSON", err)
        self.assert_clean(out, err)

    def test_key_never_on_a_command_line(self):
        seen = []
        real = subprocess.run

        def spy(args, *a, **kw):
            seen.append(" ".join(map(str, args)))
            return real(args, *a, **kw)

        with mock.patch.object(cws.subprocess, "run", spy):
            self.client().fetch_status(SMALL)
        self.assertTrue(any("openssl" in s for s in seen))
        self.assert_clean(*seen)


# ========================================================= one package definition

class TestOnePackageDefinition(Base):
    """The package ship.py would upload is the package tools/build/package.py
    writes, byte for byte."""

    def builder_sha(self, folder, *extra):
        out_dir = self.tmp / "built"
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
            code = builder.main([str(folder), "--out", str(out_dir), *extra])
        self.assertEqual(code, 0, buf.getvalue())
        sha = buf.getvalue().split("sha256 ")[1].split()[0]
        return sha, next(out_dir.glob("*.zip")).read_bytes()

    def dry_run_sha(self, *extra):
        code, out, err = self.run_cli("release", str(self.tmp / "ext/small"),
                                      "--previous", str(self.prev_manifest), *extra)
        self.assertEqual(code, 0, out + err)
        self.assertIn("DRY RUN", out)
        sha = out.split("package sha256 ")[1].split()[0]
        return sha, (self.state / "dry-run" / f"{SMALL}-1.0.6.zip").read_bytes()

    def test_release_dry_run_sha_equals_package_py(self):
        d = self.make_ext("ext/small", version="1.0.6", name="Small Thing - LoveSpark")
        sha, data = self.dry_run_sha()
        bsha, bdata = self.builder_sha(d)
        self.assertEqual(sha, bsha)
        self.assertEqual(data, bdata)
        self.assertEqual(gate.sha256(data), sha)

    def test_package_include_txt_and_registry_ship_include_are_one_rule(self):
        d = self.make_ext("ext/small", version="1.0.6", name="Small Thing - LoveSpark")
        (d / "css").mkdir()
        (d / "css/pink.css").write_text("*{}")
        (d / "css/blue.css").write_text("*{}")
        (d / "package-include.txt").write_text("# loaded as css/${pack}.css\ncss/pink.css\n")
        reg = json.loads(self.registry.read_text())
        next(i for i in reg["items"] if i["store_id"] == SMALL)["ship_include"] = ["css/blue.css"]
        self.registry.write_text(json.dumps(reg))
        sha, data = self.dry_run_sha()
        names = zipfile.ZipFile(io.BytesIO(data)).namelist()
        self.assertIn("css/pink.css", names)   # from package-include.txt
        self.assertIn("css/blue.css", names)   # from the registry's ship_include
        self.assertNotIn("package-include.txt", names)
        bsha, _ = self.builder_sha(d, "--include", "css/blue.css")
        self.assertEqual(sha, bsha)

    def test_ship_exclude_acknowledges_but_does_not_ship(self):
        d = self.make_ext("ext/small", version="1.0.6", name="Small Thing - LoveSpark")
        (d / "art").mkdir()
        (d / "art/source.png").write_bytes(b"\x89PNG src")
        pkg = gate.build_package(d)
        self.assertFalse(gate.check_package(pkg)[0])
        self.assertEqual(pkg.unsettled, ["art/source.png"])
        pkg = gate.build_package(d, exclude=["art/*"])
        self.assertTrue(gate.check_package(pkg)[0])
        self.assertNotIn("art/source.png", pkg.files)

    def test_gate_has_no_package_logic_of_its_own(self):
        for gone in ("allowed_files", "build_zip", "_manifest_refs", "DEV_ONLY"):
            self.assertFalse(hasattr(gate, gone), gone)


# ======================================================= open pull requests

class TestOpenPullRequests(Base):
    """On 2026-12-05 Focus Blossom 1.0.50 and 1.0.51 were built while pull request 13
    (a fix for the same folder, open since 2026-11-03) sat unread: nothing listed open
    pull requests. A release is held while an open pull request touches its folder."""
    PRS = [{"number": 13, "title": "block sites in already-open tabs", "headRefName": "fix/tabs",
            "files": ["ext/small/background.js", "ext/small/manifest.json"]},
           {"number": 14, "title": "other folder", "headRefName": "fix/other",
            "files": ["ext/smaller/x.js", "ext/small2/y.js"]}]

    def check(self, *extra):
        self.make_ext("ext/small", version="1.0.6", name="Small Thing - LoveSpark")
        return self.run_cli("check", str(self.tmp / "ext/small"), "--previous",
                            str(self.prev_manifest), *extra)

    def test_open_pull_request_on_the_folder_holds(self):
        with mock.patch.dict(os.environ, {"FAKE_GH_PRS": json.dumps(self.PRS)}):
            code, out, _ = self.check()
        self.assertEqual(code, 2)
        self.assertIn("HOLD  open pull requests: 1 open pull request(s) touch ext/small: "
                      "13 (block sites in already-open tabs)", out)
        self.assertNotIn("14 (", out)

    def test_none_on_the_folder_passes(self):
        with mock.patch.dict(os.environ, {"FAKE_GH_PRS": json.dumps(self.PRS[1:])}):
            code, out, err = self.check()
        self.assertEqual(code, 0, out + err)
        self.assertIn("PASS  open pull requests: none of 1 open pull request(s) touches ext/small", out)

    def test_acknowledged_pull_request_passes_and_is_recorded(self):
        with mock.patch.dict(os.environ, {"FAKE_GH_PRS": json.dumps(self.PRS)}):
            code, out, err = self.check("--ack-pr", "13")
        self.assertEqual(code, 0, out + err)
        self.assertIn("PASS  open pull requests: 13 acknowledged with --ack-pr", out)
        [rec] = [json.loads(x) for x in (self.state / "skips.jsonl").read_text().splitlines()]
        self.assertEqual((rec["skipped"], rec["pull_requests"]), ("open pull requests", [13]))

    def test_list_that_cannot_be_read_holds(self):
        with mock.patch.dict(os.environ, {"FAKE_GH_FAIL": "1"}):
            code, out, _ = self.check()
        self.assertEqual(code, 2)
        self.assertIn("HOLD  open pull requests: could not be listed", out)

    def test_gh_not_installed_holds(self):
        with mock.patch.object(gate, "GH", "gh-not-installed-anywhere"):
            code, out, _ = self.check()
        self.assertEqual(code, 2)
        self.assertIn("HOLD  open pull requests: could not be listed (gh is not installed)", out)


# ================================================================ ls-check

class TestLsCheck(Base):
    def check(self, *extra):
        self.make_ext("ext/small", version="1.0.6", name="Small Thing - LoveSpark")
        return self.run_cli("check", str(self.tmp / "ext/small"), "--previous",
                            str(self.prev_manifest), *extra)

    def test_failures_hold_and_name_the_rules(self):
        with mock.patch.dict(os.environ, {"FAKE_LS_FAIL": "A11Y-NAME,UI-THEME"}):
            code, out, _ = self.check()
        self.assertEqual(code, 2)
        self.assertIn("HOLD  ls-check: ls-check: 2 failure(s) (exit 1): A11Y-NAME, UI-THEME", out)

    def test_warnings_hold_too_the_store_gate_is_strict(self):
        """The release rule is `ls-check --strict` (warnings are failures). On
        2026-12-05 the gate passed folders with warnings: 15 of the 20 store folders
        failed the strict check by hand while the gate said 0 failures."""
        with mock.patch.dict(os.environ, {"FAKE_LS_WARN": "A11Y-LIVE,QUAL-README"}):
            code, out, _ = self.check()
        self.assertEqual(code, 2)
        self.assertIn("HOLD  ls-check: ls-check --strict: 2 failure(s)", out)
        self.assertIn("A11Y-LIVE, QUAL-README", out)

    def test_runs_on_the_folder_with_the_repo_shared_lib(self):
        code, out, err = self.check()
        self.assertEqual(code, 0, out + err)
        self.assertIn("PASS  ls-check: ls-check: 0 failures", out)
        [call] = [json.loads(x) for x in self.ls_log.read_text().splitlines()]
        self.assertEqual(call["argv"], [str(self.tmp / "ext/small"), "--strict", "--json"])
        self.assertEqual(call["lib"], str((self.tmp / "infrastructure/lovespark-shared-lib").resolve()))

    def test_not_installed_refuses(self):
        with mock.patch.object(gate, "LS_CHECK", "ls-check-not-installed-anywhere"):
            code, out, _ = self.check()
        self.assertEqual(code, 2)
        self.assertIn("ls-check is not installed", out)
        self.assertIn("--skip-quality", out)

    def test_skip_quality_is_loud_and_recorded(self):
        with mock.patch.object(gate, "LS_CHECK", "ls-check-not-installed-anywhere"):
            code, out, err = self.check("--skip-quality")
        self.assertEqual(code, 0, out + err)
        self.assertIn("ls-check SKIPPED by --skip-quality", out)
        self.assertIn("!!!!", err)
        [rec] = [json.loads(x) for x in (self.state / "skips.jsonl").read_text().splitlines()]
        self.assertEqual((rec["skipped"], rec["folder"], rec["cmd"]), ("ls-check", "ext/small", "check"))

    def test_garbled_output_holds(self):
        (self.tmp / "bin/ls-check").write_text(f"#!{sys.executable}\nprint('crash')\n")
        code, out, _ = self.check()
        self.assertEqual(code, 2)
        self.assertIn("printed no JSON summary", out)


# ========================================================== probe evidence

FAKE_PROBE = """# covers FOLDER = "ext/small"
import sys
mode = sys.argv[1]
if mode == "ok":
    print("OK      thing works: fine")
elif mode == "defect":
    print("DEFECT  thing works: broken"); sys.exit(1)
elif mode == "skip":
    print("SKIP    thing works: no folder")
elif mode == "touch":
    open(sys.argv[2], "a").write("// changed during the run\\n"); print("OK      thing: fine")
"""


class TestEvidence(Base):
    def setUp(self):
        super().setUp()
        (self.fleet / "probe_fake.py").write_text(FAKE_PROBE)
        (self.fleet / "probe_other.py").write_text('EXT = "ext/big1"\n')
        self.d = self.make_ext("ext/small", version="1.0.6", name="Small Thing - LoveSpark")

    def evidence(self, *cmd):
        return self.run_cli("evidence", str(self.d), "--", sys.executable, "probe_fake.py", *cmd)

    def check(self):
        return self.run_cli("check", str(self.d), "--previous", str(self.prev_manifest))

    def test_covering_probes_found_by_folder_string(self):
        self.assertEqual(gate.covering_probes(self.fleet, "ext/small"), ["probe_fake.py"])
        (self.fleet / "probes.py").write_text('ext = REPO / "ext" / "small"\n')
        self.assertEqual(gate.covering_probes(self.fleet, "ext/small"), ["probe_fake.py", "probes.py"])
        self.assertEqual(gate.covering_probes(self.fleet, "ext/small2"), [])

    def test_covered_folder_without_evidence_held(self):
        code, out, _ = self.check()
        self.assertEqual(code, 2)
        self.assertIn("HOLD  probe evidence: probe_fake.py: no recorded run", out)

    def test_passing_run_recorded_against_package_and_accepted(self):
        code, out, err = self.evidence("ok")
        self.assertEqual(code, 0, out + err)
        self.assertIn("PASS recorded for probe_fake.py", out)
        ev = json.loads(gate.evidence_path(self.state, "ext/small").read_text())
        run = ev["runs"]["probe_fake.py"]
        self.assertEqual((run["exit_code"], run["passed"], run["counts"]),
                         (0, True, {"DEFECT": 0, "OK": 1, "SKIP": 0}))
        self.assertEqual(run["package_sha256"], gate.build_package(self.d).sha256)
        code, out, err = self.check()
        self.assertEqual(code, 0, out + err)
        self.assertIn("PASS  probe evidence: recorded passing runs for this package: probe_fake.py", out)

    def test_nonzero_exit_never_a_pass_and_withdraws_earlier_pass(self):
        self.assertEqual(self.evidence("ok")[0], 0)
        code, out, _ = self.evidence("defect")
        self.assertEqual(code, 2)
        self.assertIn("FAIL recorded", out)
        run = gate.read_evidence(self.state, "ext/small")["runs"]["probe_fake.py"]
        self.assertEqual((run["exit_code"], run["passed"]), (1, False))
        code, out, _ = self.check()
        self.assertEqual(code, 2)
        self.assertIn("last run did not pass (exit 1", out)

    def test_all_skipped_is_not_a_pass(self):
        code, out, _ = self.evidence("skip")
        self.assertEqual(code, 2)
        self.assertFalse(gate.read_evidence(self.state, "ext/small")["runs"]["probe_fake.py"]["passed"])

    def test_changed_folder_after_pass_held(self):
        self.assertEqual(self.evidence("ok")[0], 0)
        (self.d / "popup.js").write_text("const x = 2;\n")
        code, out, _ = self.check()
        self.assertEqual(code, 2)
        self.assertIn("the folder changed since", out)

    def test_folder_changed_during_run_not_a_pass(self):
        code, out, _ = self.evidence("touch", str(self.d / "popup.js"))
        self.assertEqual(code, 2)
        self.assertIn("changed during the run", out)

    def test_stale_pass_held(self):
        self.assertEqual(self.evidence("ok")[0], 0)
        later = datetime.now(timezone.utc) + gate.EVIDENCE_MAX_AGE + timedelta(hours=1)
        ok, why = gate.check_evidence(self.state, "ext/small", ["probe_fake.py"],
                                      gate.build_package(self.d).sha256, now=later)
        self.assertFalse(ok)
        self.assertIn("older than 3 days", why)

    def test_command_must_run_a_covering_probe(self):
        code, _, err = self.run_cli("evidence", str(self.d), "--", sys.executable, "-c", "print('OK x')")
        self.assertEqual(code, 64)
        self.assertIn("runs none of the probes that cover ext/small", err)
        self.assertFalse(gate.evidence_path(self.state, "ext/small").exists())

    def test_uncovered_folder_needs_no_evidence(self):
        self.assertEqual(gate.check_evidence(self.state, "ext/small2", [], ""),
                         (True, "no tools/fleet-test probe covers this folder"))


# ================================================================== cancel

class TestCancel(Base):
    def pending(self):
        self.fake.items[SMALL].submitted, self.fake.items[SMALL].submitted_state = ["1.0.6"], "PENDING_REVIEW"

    def test_dry_run_sends_nothing(self):
        self.pending()
        code, out, err = self.run_cli("cancel", SMALL)
        self.assertEqual(code, 0, out + err)
        self.assertIn("DRY RUN", out)
        self.assertIn(f"POST {self.fake.base_url}/v2/publishers/{PUB}/items/{SMALL}:cancelSubmission", out)
        self.assertEqual(self.fake.writes(), [])

    def test_yes_publish_cancels_and_confirms(self):
        self.pending()
        code, out, err = self.run_cli("cancel", "ext/small", "--yes-publish")
        self.assertEqual(code, 0, out + err)
        [c] = self.fake.calls("cancelSubmission")
        self.assertEqual(c["method"], "POST")
        self.assertIn("CANCELLED", out)
        self.assertEqual(self.fake.items[SMALL].submitted_state, "CANCELLED")
        [rec] = [json.loads(x) for x in (self.state / "cancellations.jsonl").read_text().splitlines()]
        self.assertEqual(rec["store_id"], SMALL)

    def test_nothing_pending_held(self):
        code, out, _ = self.run_cli("cancel", SMALL, "--yes-publish")
        self.assertEqual(code, 2)
        self.assertIn("nothing to cancel", out)
        self.assertEqual(self.fake.writes(), [])

    def test_still_pending_after_cancel_is_an_error(self):
        self.pending()
        self.fake._cancelSubmission = lambda h, *rest: self.fake._send(h, 200, {})  # store ignores it
        code, _, err = self.run_cli("cancel", SMALL, "--yes-publish")
        self.assertEqual(code, 3)
        self.assertIn("still shows the submission as PENDING_REVIEW", err)

    def test_null_store_id_held(self):
        code, out, _ = self.run_cli("cancel", "ext/nullid", "--yes-publish")
        self.assertEqual(code, 2)
        self.assertEqual(self.fake.requests, [])


class TestOffline(Base):
    def test_check_offline_makes_no_request(self):
        self.make_ext("ext/small", version="1.0.6", name="Small Thing - LoveSpark")
        code, out, err = self.run_cli("check", str(self.tmp / "ext/small"), "--previous",
                                      str(self.prev_manifest), "--offline")
        self.assertEqual(code, 0, out + err)
        self.assertEqual(self.fake.requests, [])
        self.assertEqual(self.fake.token_requests, [])
        self.assertIn("(registry)", out)


if __name__ == "__main__":
    unittest.main()
