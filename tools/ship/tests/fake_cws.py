"""A fake Chrome Web Store API v2 and Google token endpoint for the tests.

Runs an http.server on 127.0.0.1 (port 0) in a thread. It follows the shapes
in Google's reference (see README.md) and records every request, so a test
can assert exactly what was sent. Behaviour that the reference does not
document (the exact text of an error message) is marked [unverified].
"""

from __future__ import annotations

import base64
import io
import json
import os
import re
import secrets
import subprocess
import tempfile
import threading
import time
import urllib.parse
import zipfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

ITEM_STATES = {"ITEM_STATE_UNSPECIFIED", "PENDING_REVIEW", "STAGED", "PUBLISHED",
               "PUBLISHED_TO_TESTERS", "REJECTED", "CANCELLED"}
PUBLISH_TYPES = {"PUBLISH_TYPE_UNSPECIFIED", "DEFAULT_PUBLISH", "STAGED_PUBLISH"}
PATH_RE = re.compile(r"^(/upload)?/v2/publishers/([^/]+)/items/([^/:]+):(\w+)$")


def _vt(v):
    p = [int(x) for x in v.split(".")]
    return tuple(p + [0] * (4 - len(p)))


def _b64d(s: str) -> bytes:
    return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))


def google_error(code: int, status: str, message: str) -> dict:
    """Error body in the shape of AIP-193 (google.aip.dev/193)."""
    return {"error": {"code": code, "message": message, "status": status}}


class Item:
    def __init__(self, published_version: str, published_state: str = "PUBLISHED"):
        self.published = [published_version] if published_version else []
        self.published_state = published_state if published_version else None
        self.submitted: list[str] = []
        self.submitted_state: str | None = None
        self.uploaded: str | None = None
        self.last_async: str | None = None
        self.polls_left = 0
        self.taken_down = False
        self.warned = False

    def status(self, name: str, item_id: str) -> dict:
        st = {"name": name, "itemId": item_id, "publicKey": "FAKEPUBLICKEY",
              "takenDown": self.taken_down, "warned": self.warned}
        if self.published:
            st["publishedItemRevisionStatus"] = {
                "state": self.published_state,
                "distributionChannels": [{"deployPercentage": 100, "crxVersion": v}
                                         for v in self.published]}
        if self.submitted_state:
            st["submittedItemRevisionStatus"] = {
                "state": self.submitted_state,
                "distributionChannels": [{"deployPercentage": 100, "crxVersion": v}
                                         for v in self.submitted]}
        if self.last_async:
            st["lastAsyncUploadState"] = self.last_async
        return st


class FakeCWS:
    def __init__(self, publisher: str, public_key_pem: str, client_email: str):
        self.publisher = publisher
        self.client_email = client_email
        self._pub_dir = tempfile.mkdtemp(prefix="fakecws-")
        self.pub_path = os.path.join(self._pub_dir, "pub.pem")
        with open(self.pub_path, "w") as f:
            f.write(public_key_pem)
        self.items: dict[str, Item] = {}
        self.requests: list[dict] = []
        self.inject: list[tuple[str, str, int]] = []  # (method, path substring, status)
        self.upload_polls = 0          # IN_PROGRESS polls before SUCCEEDED
        self.upload_final = "SUCCEEDED"
        self.metric_pages: list[list[dict]] = []
        self.echo_secrets_in_errors = False
        self.tokens: set[str] = set()
        self.token_requests: list[dict] = []
        self.lock = threading.Lock()
        fake = self

        class H(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def do_GET(self):
                fake._handle(self, "GET")

            def do_POST(self):
                fake._handle(self, "POST")

        self.httpd = ThreadingHTTPServer(("127.0.0.1", 0), H)
        self.thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)

    # ---------------------------------------------------------------- control

    def start(self) -> "FakeCWS":
        self.thread.start()
        return self

    def stop(self) -> None:
        self.httpd.shutdown()
        self.httpd.server_close()
        self.thread.join(timeout=5)
        try:
            os.remove(self.pub_path)
            os.rmdir(self._pub_dir)
        except OSError:
            pass

    @property
    def base_url(self) -> str:
        return f"http://127.0.0.1:{self.httpd.server_address[1]}"

    @property
    def token_url(self) -> str:
        return self.base_url + "/token"

    def writes(self) -> list[dict]:
        return [r for r in self.requests if r["method"] == "POST"]

    def calls(self, verb: str) -> list[dict]:
        return [r for r in self.requests if r.get("verb") == verb]

    # ---------------------------------------------------------------- serving

    def _send(self, h, code: int, body: dict | None):
        data = b"" if body is None else json.dumps(body).encode()
        h.send_response(code)
        h.send_header("Content-Type", "application/json")
        h.send_header("Content-Length", str(len(data)))
        h.end_headers()
        h.wfile.write(data)

    def _verify_jwt(self, assertion: str) -> str | None:
        """Returns None if valid, else the reason. Checks the claims Google's
        service-account page requires and the RS256 signature."""
        try:
            h64, c64, s64 = assertion.split(".")
            header, claims = json.loads(_b64d(h64)), json.loads(_b64d(c64))
        except Exception:
            return "malformed JWT"
        if header != {"alg": "RS256", "typ": "JWT"}:
            return f"bad header {header}"
        if claims.get("iss") != self.client_email:
            return "bad iss"
        if claims.get("aud") != self.token_url:
            return "bad aud"
        if claims.get("scope") != "https://www.googleapis.com/auth/chromewebstore":
            return "bad scope"
        if not 0 < claims.get("exp", 0) - claims.get("iat", 0) <= 3600:
            return "bad exp"
        with tempfile.NamedTemporaryFile(delete=False) as sig:
            sig.write(_b64d(s64))
        try:
            p = subprocess.run(["openssl", "dgst", "-sha256", "-verify", self.pub_path,
                                "-signature", sig.name], input=f"{h64}.{c64}".encode(),
                               capture_output=True)
        finally:
            os.remove(sig.name)
        return None if p.returncode == 0 else "bad signature"

    def _handle(self, h, method: str):
        length = int(h.headers.get("Content-Length") or 0)
        body = h.rfile.read(length) if length else b""
        url = urllib.parse.urlparse(h.path)
        rec = {"method": method, "path": url.path, "query": urllib.parse.parse_qs(url.query),
               "headers": dict(h.headers), "body": body, "verb": None}
        with self.lock:
            if url.path == "/token":
                return self._token(h, body)
            m = PATH_RE.match(url.path)
            rec["verb"] = m.group(4) if m else None
            self.requests.append(rec)
            for i, (meth, sub, code) in enumerate(self.inject):
                if meth == method and sub in url.path:
                    self.inject.pop(i)
                    return self._send(h, code, google_error(
                        code, {429: "RESOURCE_EXHAUSTED", 500: "INTERNAL", 503: "UNAVAILABLE",
                               400: "INVALID_ARGUMENT"}.get(code, "UNKNOWN"),
                        "injected" + (f" auth={h.headers.get('Authorization')} body={body[:200]!r}"
                                      if self.echo_secrets_in_errors else "")))
            auth = h.headers.get("Authorization", "")
            if not auth.startswith("Bearer ") or auth[7:] not in self.tokens:
                return self._send(h, 401, google_error(401, "UNAUTHENTICATED", "bad token"))
            if not m:
                return self._send(h, 404, google_error(404, "NOT_FOUND", "no such method"))
            is_upload, pub, item_id, verb = bool(m.group(1)), m.group(2), m.group(3), m.group(4)
            if pub != self.publisher or item_id not in self.items:
                return self._send(h, 404, google_error(404, "NOT_FOUND", "item not found"))
            it = self.items[item_id]
            name = f"publishers/{pub}/items/{item_id}"
            return getattr(self, "_" + verb)(h, method, it, name, item_id, body, rec, is_upload)

    def _token(self, h, body: bytes):
        form = urllib.parse.parse_qs(body.decode())
        self.token_requests.append({"headers": dict(h.headers), "form": form})
        if h.headers.get("Content-Type") != "application/x-www-form-urlencoded":
            return self._send(h, 400, {"error": "invalid_request"})
        if form.get("grant_type") != ["urn:ietf:params:oauth:grant-type:jwt-bearer"]:
            return self._send(h, 400, {"error": "unsupported_grant_type"})
        why = self._verify_jwt(form.get("assertion", [""])[0])
        if why:
            return self._send(h, 400, {"error": "invalid_grant", "error_description": why})
        tok = "ya29.fake" + secrets.token_hex(16)
        self.tokens.add(tok)
        return self._send(h, 200, {"access_token": tok, "token_type": "Bearer", "expires_in": 3600})

    # ------------------------------------------------------------- methods

    def _fetchStatus(self, h, method, it, name, item_id, body, rec, is_upload):
        if method != "GET":
            return self._send(h, 404, google_error(404, "NOT_FOUND", "wrong verb"))
        if it.last_async == "IN_PROGRESS":
            if it.polls_left > 0:
                it.polls_left -= 1
            else:
                it.last_async = self.upload_final
        return self._send(h, 200, it.status(name, item_id))

    def _upload(self, h, method, it, name, item_id, body, rec, is_upload):
        if method != "POST" or not is_upload:
            return self._send(h, 400, google_error(400, "INVALID_ARGUMENT", "use the /upload/ URI"))
        if h.headers.get("Content-Type") != "application/zip":
            return self._send(h, 400, google_error(400, "INVALID_ARGUMENT", "not a zip"))
        try:
            manifest = json.loads(zipfile.ZipFile(io.BytesIO(body)).read("manifest.json"))
            version = manifest["version"]
        except Exception:
            return self._send(h, 400, google_error(400, "INVALID_ARGUMENT", "bad package"))
        known = it.published + it.submitted
        if known and _vt(version) <= max(_vt(v) for v in known):
            # using-api: "If you have not increased the version field ... this will fail."
            return self._send(h, 400, google_error(400, "INVALID_ARGUMENT",
                                                   "version not increased [unverified text]"))
        it.uploaded = version
        rec["version"] = version
        if self.upload_polls:
            it.last_async, it.polls_left = "IN_PROGRESS", self.upload_polls - 1
            return self._send(h, 200, {"name": name, "itemId": item_id, "uploadState": "IN_PROGRESS"})
        if self.upload_final != "SUCCEEDED":
            return self._send(h, 200, {"name": name, "itemId": item_id, "uploadState": self.upload_final})
        return self._send(h, 200, {"name": name, "itemId": item_id, "crxVersion": version,
                                   "uploadState": "SUCCEEDED"})

    def _publish(self, h, method, it, name, item_id, body, rec, is_upload):
        try:
            req = json.loads(body or b"{}")
        except json.JSONDecodeError:
            return self._send(h, 400, google_error(400, "INVALID_ARGUMENT", "bad JSON"))
        rec["json"] = req
        pt = req.get("publishType", "PUBLISH_TYPE_UNSPECIFIED")
        if pt not in PUBLISH_TYPES:
            # Enum per the publish reference; message wording [unverified].
            return self._send(h, 400, google_error(
                400, "INVALID_ARGUMENT",
                f"Invalid value at 'publish_type' (type.googleapis.com/"
                f"google.chrome.webstore.v2.PublishType), \"{pt}\""))
        if not it.uploaded:
            return self._send(h, 400, google_error(400, "FAILED_PRECONDITION", "nothing to publish"))
        it.submitted, it.submitted_state = [it.uploaded], "PENDING_REVIEW"
        it.uploaded = None
        return self._send(h, 200, {"name": name, "itemId": item_id, "state": "PENDING_REVIEW",
                                   "warningInfo": {"warnings": []}})

    def _cancelSubmission(self, h, method, it, name, item_id, body, rec, is_upload):
        it.submitted_state = "CANCELLED"
        return self._send(h, 200, {})

    def _rollback(self, h, method, it, name, item_id, body, rec, is_upload):
        req = json.loads(body or b"{}")
        rec["json"] = req
        for k in ("targetCrxVersion", "newVersion", "rollbackReason"):
            if not req.get(k):
                return self._send(h, 400, google_error(400, "INVALID_ARGUMENT", f"{k} required"))
        cur = max(it.published, key=_vt)
        if _vt(req["newVersion"]) <= _vt(cur):
            return self._send(h, 400, google_error(400, "INVALID_ARGUMENT", "newVersion too low"))
        if not req.get("validateOnly"):
            it.published = [req["newVersion"]]
            it.submitted_state, it.submitted = None, []
        return self._send(h, 200, {})

    def _queryMetrics(self, h, method, it, name, item_id, body, rec, is_upload):
        q = rec["query"]
        for k in ("timeSpec.firstDate.year", "timeSpec.lastDate.day", "metrics"):
            if k not in q:
                return self._send(h, 400, google_error(400, "INVALID_ARGUMENT", f"{k} missing"))
        page = int(q.get("pageToken", ["0"])[0])
        rows = self.metric_pages[page] if page < len(self.metric_pages) else []
        res = {"metricRows": rows}
        if page + 1 < len(self.metric_pages):
            res["nextPageToken"] = str(page + 1)
        return self._send(h, 200, res)
