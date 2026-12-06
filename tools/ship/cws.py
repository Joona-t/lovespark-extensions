"""Chrome Web Store API v2 client (standard library only).

Every request shape here was checked against Google's reference on 2026-12-05:
  https://developer.chrome.com/docs/webstore/api/reference/rest
  https://chromewebstore.googleapis.com/$discovery/rest?version=v2
Anything a page did not state is marked [unverified] and the code logs the raw
response instead of assuming a shape. See README.md for the full table.

Credentials: a Google service-account JSON key, read at run time from the
LOVESPARK_CWS_SA_JSON environment variable or the macOS Keychain item
`lovespark-cws-sa`. Never from a file in the repo, never printed, never logged.
Every message this module produces passes through Redactor.scrub first.

RSA signing: Python's standard library has no RSA signer, so the JWT is signed
by `openssl dgst -sha256 -sign /dev/fd/N`. The key is written into an
anonymous pipe and handed to openssl as an inherited file descriptor: it never
touches the disk and never appears on a command line.
"""

from __future__ import annotations

import base64
import json
import os
import ssl
import subprocess
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass, field
from typing import Callable

API_BASE = "https://chromewebstore.googleapis.com"
TOKEN_URL = "https://oauth2.googleapis.com/token"
# Write methods need the full scope; read methods also accept .readonly
# (using-api page, "Authorization" section). One token with the full scope
# covers both.
SCOPE = "https://www.googleapis.com/auth/chromewebstore"
KEYCHAIN_SERVICE = "lovespark-cws-sa"
KEYCHAIN_PUBLISHER = "lovespark-cws-publisher"  # the publisher id: not secret, kept out of the public repo
ENV_SA = "LOVESPARK_CWS_SA_JSON"

# publishers.items/publish, enum PublishType. PUBLISH_TYPE_UNSPECIFIED is
# valid but means DEFAULT_PUBLISH; we always send an explicit value.
PUBLISH_TYPES = ("DEFAULT_PUBLISH", "STAGED_PUBLISH")

# UploadState enum (rest/v2/UploadState).
UPLOAD_SUCCEEDED = "SUCCEEDED"
UPLOAD_FAILED = "FAILED"
# The enum page names it IN_PROGRESS; the media.upload page's prose says
# UPLOAD_IN_PROGRESS. Both are treated as "still running" [unverified which
# one the server sends].
UPLOAD_IN_PROGRESS = ("IN_PROGRESS", "UPLOAD_IN_PROGRESS")

# queryMetrics "Supported metrics" list.
METRICS = ("installs", "installs-7d", "uninstalls", "users", "users-7d",
           "impressions", "page-views")

RETRY_STATUSES = frozenset({429, 500, 502, 503, 504})


class CWSError(Exception):
    """An API call failed. `status` is the HTTP status (0 for no response)."""

    def __init__(self, message: str, status: int = 0, body: str = ""):
        super().__init__(message)
        self.status = status
        self.body = body


class AuthError(CWSError):
    pass


class Redactor:
    """Removes every registered secret from text before it is shown anywhere."""

    def __init__(self) -> None:
        self._secrets: set[str] = set()

    def add(self, *values: str | None) -> None:
        for v in values:
            if v and len(v) >= 8:
                self._secrets.add(v)
                # The PEM body also shows up line by line and without newlines.
                if "\n" in v:
                    for line in v.splitlines():
                        if len(line) >= 16:
                            self._secrets.add(line)
                    self._secrets.add(v.replace("\n", ""))
                    self._secrets.add(v.replace("\n", "\\n"))

    def scrub(self, text: object) -> str:
        s = str(text)
        for secret in sorted(self._secrets, key=len, reverse=True):
            if secret in s:
                s = s.replace(secret, "[redacted]")
        return s


# ---------------------------------------------------------------- credentials

SYSTEM_CA_FILE = "/etc/ssl/cert.pem"


def _tls_context() -> ssl.SSLContext:
    """The default TLS context, plus macOS's system CA bundle when Python has none.

    The python.org installer for macOS ships without CA certificates until its
    "Install Certificates" step is run; on 2026-12-06 the first real call failed
    with CERTIFICATE_VERIFY_FAILED for that reason. Verification is never turned off:
    when no CA is loaded and SSL_CERT_FILE is unset, the system bundle is added."""
    ctx = ssl.create_default_context()
    if not ctx.get_ca_certs() and not os.environ.get("SSL_CERT_FILE") \
            and os.path.exists(SYSTEM_CA_FILE):
        ctx.load_verify_locations(cafile=SYSTEM_CA_FILE)
    return ctx


def _keychain_read(service: str) -> str | None:
    try:
        out = subprocess.run(
            ["security", "find-generic-password", "-s", service, "-w"],
            capture_output=True, text=True, timeout=15)
    except (OSError, subprocess.SubprocessError):
        return None
    if out.returncode != 0:
        return None
    value = out.stdout.strip()
    # `security ... -w` prints the value as hex when it holds a newline or other
    # unprintable byte, and the JSON key Google downloads is multi-line
    # (found 2026-12-06 on the first real Keychain item). Decode it back only
    # when the result is a JSON object, so any other hex-looking value is kept.
    if value and len(value) % 2 == 0 and all(c in "0123456789abcdefABCDEF" for c in value):
        try:
            text = bytes.fromhex(value).decode("utf-8")
        except (ValueError, UnicodeDecodeError):
            text = ""
        if text.lstrip().startswith("{"):
            value = text.strip()
    return value or None


def load_service_account(redactor: Redactor) -> dict:
    """Read the key from the environment, else the Keychain. Raises AuthError."""
    raw = os.environ.get(ENV_SA) or _keychain_read(KEYCHAIN_SERVICE)
    if not raw:
        raise AuthError(
            f"no service-account key: set {ENV_SA} or add the Keychain item "
            f"'{KEYCHAIN_SERVICE}' (see tools/ship/README.md, one-time setup)")
    redactor.add(raw)
    try:
        sa = json.loads(raw)
    except json.JSONDecodeError:
        # `from None`: the decoder's exception keeps the whole document.
        raise AuthError("service-account key is not valid JSON") from None
    if not isinstance(sa, dict) or sa.get("type") != "service_account" \
            or not sa.get("client_email") or not sa.get("private_key"):
        raise AuthError("service-account key lacks type=service_account, "
                        "client_email or private_key")
    redactor.add(sa.get("private_key"), sa.get("private_key_id"))
    return sa


def _b64url(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def sign_rs256(private_key_pem: str, message: bytes) -> bytes:
    """RSA SHA-256 signature through openssl, key passed on a pipe fd."""
    key = private_key_pem.encode()
    if len(key) > 16000:  # must fit the pipe buffer before openssl starts
        raise AuthError("private key unexpectedly large")
    r, w = os.pipe()
    try:
        os.write(w, key)
        os.close(w)
        w = -1
        proc = subprocess.run(
            ["openssl", "dgst", "-sha256", "-sign", f"/dev/fd/{r}"],
            input=message, capture_output=True, pass_fds=(r,), timeout=30)
    except (OSError, subprocess.SubprocessError) as e:
        raise AuthError(f"openssl could not run: {type(e).__name__}") from None
    finally:
        if w != -1:
            os.close(w)
        os.close(r)
    if proc.returncode != 0 or not proc.stdout:
        raise AuthError("openssl failed to sign the JWT (exit "
                        f"{proc.returncode})")
    return proc.stdout


def make_assertion(sa: dict, token_url: str, now: int | None = None) -> str:
    """JWT per developers.google.com/identity/protocols/oauth2/service-account
    (section "Preparing to make an authorized API call", HTTP/REST)."""
    now = int(time.time()) if now is None else now
    header = {"alg": "RS256", "typ": "JWT"}
    claims = {"iss": sa["client_email"], "scope": SCOPE, "aud": token_url,
              "iat": now, "exp": now + 3600}
    signing_input = (_b64url(json.dumps(header, separators=(",", ":")).encode())
                     + "." + _b64url(json.dumps(claims, separators=(",", ":")).encode()))
    sig = sign_rs256(sa["private_key"], signing_input.encode())
    return signing_input + "." + _b64url(sig)


def _check_url(url: str) -> None:
    """Only https, or plain http to this machine (the test fake)."""
    p = urllib.parse.urlparse(url)
    if p.scheme == "https":
        return
    if p.scheme == "http" and p.hostname in ("127.0.0.1", "localhost", "::1"):
        return
    raise ValueError(f"refusing non-https URL {url!r}")


# -------------------------------------------------------------------- client

@dataclass
class Client:
    publisher_id: str
    base_url: str = API_BASE
    token_url: str = TOKEN_URL
    sleep: Callable[[float], None] = time.sleep
    max_tries: int = 4
    backoff: float = 2.0
    log: Callable[[str], None] = lambda s: None
    sa_loader: Callable[[Redactor], dict] = load_service_account
    redactor: Redactor = field(default_factory=Redactor)
    _token: str | None = None
    _token_exp: float = 0.0

    def __post_init__(self) -> None:
        _check_url(self.base_url)
        _check_url(self.token_url)
        self.base_url = self.base_url.rstrip("/")
        if not self.publisher_id:
            raise ValueError("publisher id is required")

    # -- plumbing

    def _say(self, msg: str) -> None:
        self.log(self.redactor.scrub(msg))

    def name(self, item_id: str) -> str:
        return f"publishers/{self.publisher_id}/items/{item_id}"

    def access_token(self) -> str:
        if self._token and time.time() < self._token_exp - 60:
            return self._token
        sa = self.sa_loader(self.redactor)
        assertion = make_assertion(sa, self.token_url)
        self.redactor.add(assertion)
        data = urllib.parse.urlencode({
            "grant_type": "urn:ietf:params:oauth:grant-type:jwt-bearer",
            "assertion": assertion}).encode()
        status, body, _ = self._send("POST", self.token_url, data,
                                     {"Content-Type": "application/x-www-form-urlencoded"})
        if status != 200:
            raise AuthError(self.redactor.scrub(
                f"token exchange failed: HTTP {status}: {body[:500]}"), status,
                self.redactor.scrub(body))
        try:
            tok = json.loads(body)
            self._token = tok["access_token"]
        except (json.JSONDecodeError, KeyError, TypeError):
            raise AuthError("token response had no access_token") from None
        self.redactor.add(self._token)
        self._token_exp = time.time() + float(tok.get("expires_in", 3600))
        return self._token

    def _send(self, method: str, url: str, data: bytes | None,
              headers: dict) -> tuple[int, str, dict]:
        """One HTTP exchange with retries on 429/5xx only. Never retries 4xx."""
        delay = self.backoff
        for attempt in range(1, self.max_tries + 1):
            req = urllib.request.Request(url, data=data, method=method, headers=headers)
            try:
                with urllib.request.urlopen(req, timeout=300, context=_tls_context()) as resp:
                    return resp.status, resp.read().decode("utf-8", "replace"), dict(resp.headers)
            except urllib.error.HTTPError as e:
                status = e.code
                body = e.read().decode("utf-8", "replace") if e.fp else ""
                hdrs = dict(e.headers or {})
                e.close()
            except urllib.error.URLError as e:
                raise CWSError(self.redactor.scrub(
                    f"{method} {url}: no response ({e.reason})")) from None
            if status in RETRY_STATUSES and attempt < self.max_tries:
                wait = delay
                ra = hdrs.get("Retry-After")
                if ra and ra.isdigit():
                    wait = max(wait, float(ra))
                self._say(f"HTTP {status} on {method} {url}; retry {attempt}/"
                          f"{self.max_tries - 1} in {wait:g}s")
                self.sleep(wait)
                delay *= 2
                continue
            return status, body, hdrs
        raise AssertionError("unreachable")

    def _call(self, method: str, path: str, *, json_body: dict | None = None,
              raw: bytes | None = None, ctype: str | None = None,
              query: list[tuple[str, str]] | None = None) -> dict:
        url = self.base_url + path
        if query:
            url += "?" + urllib.parse.urlencode(query)
        headers = {"Authorization": f"Bearer {self.access_token()}"}
        data = None
        if json_body is not None:
            data = json.dumps(json_body).encode()
            headers["Content-Type"] = "application/json"
        elif raw is not None:
            data = raw
            headers["Content-Type"] = ctype or "application/octet-stream"
        elif method == "POST":
            data = b""
        status, body, _ = self._send(method, url, data, headers)
        if not 200 <= status < 300:
            raise CWSError(self.redactor.scrub(
                f"{method} {path}: HTTP {status}: {body[:1000]}"), status,
                self.redactor.scrub(body))
        if not body.strip():
            return {}
        try:
            return json.loads(body)
        except json.JSONDecodeError:
            raise CWSError(self.redactor.scrub(
                f"{method} {path}: response is not JSON: {body[:300]}"), status) from None

    # -- API methods (publishers.items.* and media.upload)

    def fetch_status(self, item_id: str) -> dict:
        """GET /v2/{name}:fetchStatus"""
        return self._call("GET", f"/v2/{self.name(item_id)}:fetchStatus")

    def upload(self, item_id: str, zip_bytes: bytes, *, poll_interval: float = 5.0,
               timeout: float = 600.0) -> dict:
        """POST /upload/v2/{name}:upload with the ZIP as the body (using-api:
        "Always use the upload URI and send the ZIP file as the body"), then,
        while the state is IN_PROGRESS, poll fetchStatus.lastAsyncUploadState.
        Returns the final upload response (uploadState SUCCEEDED) or raises."""
        res = self._call("POST", f"/upload/v2/{self.name(item_id)}:upload",
                         raw=zip_bytes, ctype="application/zip")
        state = res.get("uploadState")
        self._say(f"upload response: {json.dumps(res)}")
        polls = 0
        max_polls = max(1, int(timeout / poll_interval))
        while state in UPLOAD_IN_PROGRESS:
            if polls >= max_polls:
                raise CWSError(f"upload still {state} after {timeout:g}s of polling")
            self.sleep(poll_interval)
            polls += 1
            st = self.fetch_status(item_id)
            state = st.get("lastAsyncUploadState")
            self._say(f"poll {polls}: lastAsyncUploadState={state}")
            if state == UPLOAD_SUCCEEDED:
                res = dict(res, uploadState=state)
        if state != UPLOAD_SUCCEEDED:
            raise CWSError(self.redactor.scrub(
                f"upload did not succeed: uploadState={state!r}; raw={json.dumps(res)[:500]}"))
        return res

    def publish(self, item_id: str, publish_type: str = "DEFAULT_PUBLISH", *,
                block_on_warnings: bool = True) -> dict:
        """POST /v2/{name}:publish. Only the two documented PublishType values
        are accepted; anything else raises before a request is sent."""
        if publish_type not in PUBLISH_TYPES:
            raise ValueError(f"publishType must be one of {PUBLISH_TYPES}, got {publish_type!r}")
        body = {"publishType": publish_type, "blockOnWarnings": bool(block_on_warnings)}
        res = self._call("POST", f"/v2/{self.name(item_id)}:publish", json_body=body)
        self._say(f"publish response: {json.dumps(res)}")
        return res

    def cancel_submission(self, item_id: str) -> dict:
        """POST /v2/{name}:cancelSubmission (empty body, empty response)."""
        return self._call("POST", f"/v2/{self.name(item_id)}:cancelSubmission")

    def rollback(self, item_id: str, target_version: str, new_version: str,
                 reason: str, *, validate_only: bool = False) -> dict:
        """POST /v2/{name}:rollback. All three strings are required by the
        reference; empty response on success."""
        if not (target_version and new_version and reason.strip()):
            raise ValueError("rollback needs targetCrxVersion, newVersion and a reason")
        body = {"targetCrxVersion": target_version, "newVersion": new_version,
                "rollbackReason": reason, "validateOnly": bool(validate_only)}
        return self._call("POST", f"/v2/{self.name(item_id)}:rollback", json_body=body)

    def query_metrics(self, item_id: str, first: tuple[int, int, int],
                      last: tuple[int, int, int], metrics: tuple[str, ...] = METRICS,
                      dimension: str | None = None, page_size: int = 1000) -> list[dict]:
        """GET /v2/{name}:queryMetrics, following nextPageToken. Query names
        come from the discovery document (timeSpec.firstDate.year, metrics
        repeated, ...). Returns all metricRows."""
        base = [("timeSpec.firstDate.year", str(first[0])),
                ("timeSpec.firstDate.month", str(first[1])),
                ("timeSpec.firstDate.day", str(first[2])),
                ("timeSpec.lastDate.year", str(last[0])),
                ("timeSpec.lastDate.month", str(last[1])),
                ("timeSpec.lastDate.day", str(last[2])),
                ("pageSize", str(page_size))]
        base += [("metrics", m) for m in metrics]
        if dimension:
            base.append(("dimensions", dimension))
        rows: list[dict] = []
        token = None
        for _ in range(1000):
            q = base + ([("pageToken", token)] if token else [])
            res = self._call("GET", f"/v2/{self.name(item_id)}:queryMetrics", query=q)
            rows.extend(res.get("metricRows") or [])
            token = res.get("nextPageToken")
            if not token:
                return rows
        raise CWSError("queryMetrics: more than 1000 pages")


# ------------------------------------------------------------ status helpers

def revision_versions(status: dict) -> dict:
    """{'published': [...], 'submitted': [...]} crxVersions from fetchStatus."""
    out = {}
    for key, label in (("publishedItemRevisionStatus", "published"),
                       ("submittedItemRevisionStatus", "submitted")):
        rev = status.get(key) or {}
        out[label] = [c.get("crxVersion") for c in rev.get("distributionChannels") or []
                      if c.get("crxVersion")]
    return out


def revision_state(status: dict, which: str) -> str | None:
    key = "publishedItemRevisionStatus" if which == "published" else "submittedItemRevisionStatus"
    return (status.get(key) or {}).get("state")
