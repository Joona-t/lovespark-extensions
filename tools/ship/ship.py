#!/usr/bin/env python3
"""ship: update LoveSpark's Chrome Web Store items through the CWS API v2.

  ship.py status [item]
  ship.py metrics [item] --days N --out FILE
  ship.py check <folder> [--previous PKG] [--offline] [--skip-quality] [--ack-pr N]
  ship.py release <folder> [--previous PKG] [--staged] [--yes-publish] [--skip-quality] [--ack-pr N]
  ship.py evidence <folder> -- <command ...>
  ship.py cancel <item> [--yes-publish]
  ship.py rollback <item> --to VERSION --reason TEXT [--new-version V] [--yes-publish]

`release`, `cancel` and `rollback` are dry runs unless --yes-publish is given:
they print exactly what would be sent and send no write request. The package is
built by tools/build/package.py (the same bytes `package.py --out` writes).
Exit codes: 0 done, 2 held by the gate, 3 API or configuration error, 64 usage.
See README.md.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import cws  # noqa: E402
import gate  # noqa: E402

REPO = HERE.parent.parent
DEFAULT_REGISTRY = REPO / "tools" / "fleet-test" / "store-items.json"
DEFAULT_STATE = HERE / "state"
SHARED_LIB = Path("infrastructure") / "lovespark-shared-lib"   # relative to --root
ENV_PUBLISHER = "LOVESPARK_CWS_PUBLISHER_ID"

EXIT_OK, EXIT_HELD, EXIT_API, EXIT_USAGE = 0, 2, 3, 64


class Usage(Exception):
    pass


class Parser(argparse.ArgumentParser):
    def error(self, message):  # argparse's own exit code 2 would read as "held"
        self.print_usage(sys.stderr)
        raise Usage(message)


class Ctx:
    def __init__(self, args):
        self.args = args
        self.registry_path = Path(args.registry)
        self.items = gate.load_registry(self.registry_path)
        self.state = Path(args.state_dir)
        self.root = Path(args.root)
        self.redactor = cws.Redactor()
        self._client = None

    def say(self, msg: str) -> None:
        print(self.redactor.scrub(msg), file=sys.stderr, flush=True)

    def out(self, msg: str) -> None:
        print(self.redactor.scrub(msg), flush=True)

    def publisher(self) -> str | None:
        if self.args.publisher:
            return self.args.publisher
        if os.environ.get(ENV_PUBLISHER):
            return os.environ[ENV_PUBLISHER]
        try:
            pub = json.loads(self.registry_path.read_text()).get("publisher_id")
        except (OSError, json.JSONDecodeError):
            pub = None
        return pub or cws._keychain_read(cws.KEYCHAIN_PUBLISHER)

    def client(self) -> cws.Client:
        if getattr(self.args, "offline", False):
            raise cws.AuthError("--offline: no store call made")
        if self._client is None:
            pub = self.publisher()
            if not pub:
                raise cws.AuthError(f"no publisher id: pass --publisher or set {ENV_PUBLISHER}")
            self._client = cws.Client(
                publisher_id=pub, base_url=self.args.base_url, token_url=self.args.token_url,
                log=self.say, redactor=self.redactor,
                sleep=_SLEEP if _SLEEP is not None else __import__("time").sleep)
        return self._client

    def item_for_folder(self, folder: Path) -> dict | None:
        folder = folder.resolve()
        for it in self.items:
            if it.get("folder") and (self.root / it["folder"]).resolve() == folder:
                return it
        return None

    def item_for_ref(self, ref: str) -> dict | None:
        it = gate.find_item(self.items, ref)
        if it is None and Path(ref).is_dir():
            it = self.item_for_folder(Path(ref))
        return it


_SLEEP = None  # tests replace this with a no-op so nothing waits


def _manifest(folder: Path) -> dict:
    return json.loads((folder / "manifest.json").read_text(encoding="utf-8"))


def _rel(ctx: Ctx, folder: Path) -> str:
    try:
        return folder.resolve().relative_to(ctx.root.resolve()).as_posix()
    except ValueError:
        return folder.name


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _status_summary(it: dict, st: dict) -> dict:
    v = cws.revision_versions(st)
    return {"store_id": it.get("store_id"), "name": it.get("store_name"),
            "published_state": cws.revision_state(st, "published"),
            "published_versions": v["published"],
            "submitted_state": cws.revision_state(st, "submitted"),
            "submitted_versions": v["submitted"],
            "takenDown": st.get("takenDown"), "warned": st.get("warned"),
            "lastAsyncUploadState": st.get("lastAsyncUploadState")}


# ------------------------------------------------------------------ commands

def cmd_status(ctx: Ctx) -> int:
    if ctx.args.item:
        it = ctx.item_for_ref(ctx.args.item)
        if not it or not it.get("store_id"):
            ctx.say(f"no registry item with a store id matches {ctx.args.item!r}")
            return EXIT_HELD
        targets = [it]
    else:
        targets = [it for it in ctx.items if it.get("store_id")]
        # A public listing with no store id is never uploaded, whatever is upgraded in its
        # folder (2026-12-06: 9 such items were silently left out of a whole round).
        for it in ctx.items:
            if not it.get("store_id") and str(it.get("status", "")).startswith("public"):
                ctx.say(f"!!  public listing with no store id, never uploaded: {it.get('store_name')} "
                        f"({it.get('folder') or 'no folder'}); add its id to the registry")
    code = EXIT_OK
    for it in targets:
        try:
            st = ctx.client().fetch_status(it["store_id"])
        except cws.CWSError as e:
            ctx.say(f"{it['store_id']}: {e}")
            code = EXIT_API
            if isinstance(e, cws.AuthError):
                return EXIT_API
            continue
        gate.sync_rejections(ctx.state, it["store_id"], st)
        rec = _status_summary(it, st)
        rec["raw"] = st  # unknown fields stay visible
        ctx.out(json.dumps(rec, sort_keys=True))
    return code


def cmd_metrics(ctx: Ctx) -> int:
    a = ctx.args
    if a.days < 1:
        raise Usage("--days must be at least 1")
    targets = [ctx.item_for_ref(a.item)] if a.item else [it for it in ctx.items if it.get("store_id")]
    if not targets or not all(t and t.get("store_id") for t in targets):
        ctx.say(f"no registry item with a store id matches {a.item!r}")
        return EXIT_HELD
    last = date.today()
    first = last - timedelta(days=a.days - 1)
    out = Path(a.out)
    code = EXIT_OK
    for it in targets:
        try:
            rows = ctx.client().query_metrics(it["store_id"], (first.year, first.month, first.day),
                                              (last.year, last.month, last.day))
        except cws.CWSError as e:
            ctx.say(f"{it['store_id']}: {e}")
            code = EXIT_API
            if isinstance(e, cws.AuthError):
                return EXIT_API
            continue
        for row in rows:
            d = row.get("date") or {}
            gate.append_jsonl(out, {
                "fetched": _now(), "store_id": it["store_id"], "folder": it.get("folder"),
                "date": f"{d.get('year', 0):04d}-{d.get('month', 0):02d}-{d.get('day', 0):02d}",
                "metrics": {mv.get("metric"): mv.get("value") for mv in row.get("metricValues") or []},
                "row": row})
        ctx.say(f"{it['store_id']}: {len(rows)} rows appended to {out}")
    return code


def _previous_manifest(ctx: Ctx, it: dict) -> tuple[dict | None, str]:
    if ctx.args.previous:
        return gate.read_previous_manifest(Path(ctx.args.previous)), str(ctx.args.previous)
    pkg_dir = ctx.state / "packages" / str(it.get("store_id"))
    zips = sorted(pkg_dir.glob("*.zip"), key=lambda p: gate.parse_version(p.stem)) if pkg_dir.is_dir() else []
    if zips:
        return gate.read_previous_manifest(zips[-1]), f"last released package {zips[-1].name}"
    return None, "none"


def package_for(ctx: Ctx, folder: Path, it: dict | None) -> gate.Package:
    """The package exactly as tools/build/package.py builds it, with the
    registry's ship_include / ship_exclude and --include / --exclude added."""
    a = ctx.args
    include = list((it or {}).get("ship_include") or []) + list(getattr(a, "include", None) or [])
    exclude = list((it or {}).get("ship_exclude") or []) + list(getattr(a, "exclude", None) or [])
    return gate.build_package(folder, include, exclude)


def quality_ls_check(ctx: Ctx, folder: Path, it: dict) -> tuple[bool, str]:
    if ctx.args.skip_quality:
        why = "ls-check SKIPPED by --skip-quality: the repo's quality rules were NOT run"
        ctx.say("!" * 72 + f"\n!!  {why}\n" + "!" * 72)
        gate.append_jsonl(ctx.state / "skips.jsonl", {
            "ts": _now(), "cmd": ctx.args.cmd, "folder": _rel(ctx, folder),
            "store_id": it.get("store_id"), "skipped": "ls-check",
            "yes_publish": bool(getattr(ctx.args, "yes_publish", False))})
        return True, why
    return gate.check_ls_check(folder, ctx.root / SHARED_LIB)


def run_gate(ctx: Ctx, folder: Path, *, need_status: bool):
    """Returns (item, manifest, results, package or None, status)."""
    results: list[tuple[str, bool, str]] = []
    if not (folder / "manifest.json").is_file():
        raise Usage(f"{folder} has no manifest.json")
    manifest = _manifest(folder)
    it = ctx.item_for_folder(folder)
    ok, why = gate.check_shippable(it)
    results.append(("shippable", ok, why))
    if not ok:
        return it, manifest, results, None, None

    status = None
    try:
        status = ctx.client().fetch_status(it["store_id"])
    except cws.AuthError as e:
        if need_status:
            raise
        ctx.say(f"fetchStatus skipped ({e}); live version taken from the registry")
    if status is not None:
        gate.sync_rejections(ctx.state, it["store_id"], status)

    results.append(("store state", *gate.check_store_state(status)))
    results.append(("version", *gate.check_version(manifest, it, status)))
    results.append(("name", *gate.check_name(folder, manifest, it)))
    prev, prev_src = _previous_manifest(ctx, it)
    ok, why = gate.check_permissions(manifest, prev)
    if not ok and prev is not None:
        wok, wwhy = gate.check_warnings_evidence(ctx.state, it["folder"], manifest, prev)
        why = (f"{why.replace(' (HOLD for Joona)', '')}; but {wwhy}" if wok else f"{why}; {wwhy}")
        ok = wok
    results.append(("permissions", ok, f"{why} (previous: {prev_src})"))
    results.append(("justifications", *gate.check_justified(manifest, prev, it)))
    pkg = package_for(ctx, folder, it)
    results.append(("package files", *gate.check_package(pkg)))
    results.append(("secrets", *gate.check_secrets(folder, pkg)))
    results.append(("home paths", *gate.check_home_paths(pkg)))
    results.append(("ls-check", *quality_ls_check(ctx, folder, it)))
    rel = it["folder"]
    if getattr(ctx.args, "offline", False):
        ok, why, acked = True, "not read (offline)", []   # `check --offline` only; a release is never offline
    else:
        ok, why, acked = gate.check_open_prs(ctx.root, rel, getattr(ctx.args, "ack_pr", None) or [])
    if acked:
        ctx.say(f"!!  open pull request(s) {acked} touch {rel} and were acknowledged with --ack-pr")
        gate.append_jsonl(ctx.state / "skips.jsonl", {
            "ts": _now(), "cmd": ctx.args.cmd, "folder": rel, "store_id": it.get("store_id"),
            "skipped": "open pull requests", "pull_requests": acked})
    results.append(("open pull requests", ok, why))
    probes = gate.covering_probes(Path(ctx.args.fleet_test), rel)
    results.append(("probe evidence", *gate.check_evidence(ctx.state, rel, probes, pkg.sha256)))
    if pkg.sha256:
        results.append(("rejected hash", *gate.check_not_rejected(ctx.state, it["store_id"], pkg.sha256)))
    ok, why = gate.check_weekly_cap(ctx.state, it, ctx.items)
    lift = getattr(ctx.args, "lift_cap", None)
    if not ok and lift:
        ctx.say(f"!!  weekly cap lifted: {lift}")
        gate.append_jsonl(ctx.state / "skips.jsonl", {
            "ts": _now(), "cmd": ctx.args.cmd, "folder": rel, "store_id": it.get("store_id"),
            "skipped": "weekly cap", "cap_result": why, "reason": lift})
        ok, why = True, f"lifted ({why}): {lift}"
    results.append(("weekly cap", ok, why))
    return it, manifest, results, pkg, status


def _print_results(ctx: Ctx, results) -> bool:
    all_ok = True
    for name, ok, why in results:
        ctx.out(f"{'PASS' if ok else 'HOLD'}  {name}: {why}")
        all_ok &= ok
    return all_ok


def cmd_check(ctx: Ctx) -> int:
    folder = Path(ctx.args.folder)
    it, manifest, results, pkg, _ = run_gate(ctx, folder, need_status=False)
    ok = _print_results(ctx, results)
    if pkg and pkg.sha256:
        ctx.out(f"package: {len(pkg.files)} files, {len(pkg.data)} bytes, sha256 {pkg.sha256}")
    ctx.out("GATE: " + ("PASS (nothing uploaded)" if ok else "HELD"))
    return EXIT_OK if ok else EXIT_HELD


def cmd_release(ctx: Ctx) -> int:
    a = ctx.args
    folder = Path(a.folder)
    live = a.yes_publish
    it, manifest, results, pkg, status = run_gate(ctx, folder, need_status=live)
    if not _print_results(ctx, results):
        ctx.out("GATE: HELD; nothing sent")
        return EXIT_HELD
    files, zb, digest = pkg.files, pkg.data, pkg.sha256
    sid, version = it["store_id"], manifest["version"]
    publish_type = "STAGED_PUBLISH" if a.staged else "DEFAULT_PUBLISH"
    pub = ctx.publisher() or "<PUBLISHER_ID>"
    base = a.base_url.rstrip("/")
    name = f"publishers/{pub}/items/{sid}"
    plan = [
        f"POST {base}/upload/v2/{name}:upload  Content-Type: application/zip  "
        f"body: {len(zb)} bytes, sha256 {digest}, {len(files)} files, version {version}",
        f"GET  {base}/v2/{name}:fetchStatus  (repeated while uploadState is IN_PROGRESS)",
        f"POST {base}/v2/{name}:publish  body: "
        + json.dumps({"publishType": publish_type, "blockOnWarnings": True}),
        f"GET  {base}/v2/{name}:fetchStatus  (confirm {version} is submitted or published)",
    ]
    if not live:
        dry = ctx.state / "dry-run" / f"{sid}-{version}.zip"
        dry.parent.mkdir(parents=True, exist_ok=True)
        dry.write_bytes(zb)
        ctx.out("DRY RUN (no --yes-publish): nothing sent. Would send, in order:")
        for line in plan:
            ctx.out("  " + line)
        ctx.out(f"package sha256 {digest} (tools/build/package.py); written for inspection: "
                f"state/dry-run/{dry.name}")
        return EXIT_OK

    c = ctx.client()
    record = {"ts": _now(), "store_id": sid, "item_key": gate.item_key(it),
              "folder": _rel(ctx, folder), "version": version, "sha256": digest,
              "publish_type": publish_type}
    try:
        up = c.upload(sid, zb, poll_interval=a.poll_interval, timeout=a.upload_timeout)
        record["upload"] = up
        pr = c.publish(sid, publish_type, block_on_warnings=True)
        record["publish"] = pr
        gate.append_jsonl(ctx.state / "submissions.jsonl",
                          {"ts": record["ts"], "store_id": sid, "item_key": record["item_key"],
                           "version": version, "sha256": digest})
        warnings = (pr.get("warningInfo") or {}).get("warnings") or []
        for w in warnings:
            ctx.say(f"publish warning: {w.get('reason')}: {w.get('description')}")
        st = c.fetch_status(sid)
        record["status_after"] = st
    except cws.CWSError as e:
        record["error"] = str(e)
        gate.append_jsonl(ctx.state / "releases.jsonl", record)
        ctx.say(f"API error: {e}")
        return EXIT_API
    v = cws.revision_versions(st)
    confirmed = version in v["submitted"] or version in v["published"]
    record["confirmed"] = confirmed
    gate.append_jsonl(ctx.state / "releases.jsonl", record)
    pkg = ctx.state / "packages" / sid / f"{version}.zip"
    pkg.parent.mkdir(parents=True, exist_ok=True)
    pkg.write_bytes(zb)
    if not confirmed:
        ctx.say(f"fetchStatus does not show {version} after publish: {json.dumps(st)}")
        return EXIT_API
    ctx.out(f"RELEASED {sid} {version}: publish state {pr.get('state')}, "
            f"submitted {cws.revision_state(st, 'submitted')} {v['submitted']}, "
            f"published {cws.revision_state(st, 'published')} {v['published']}")
    return EXIT_OK


def cmd_evidence(ctx: Ctx) -> int:
    """Run a probe command and record its exit code against the package hash."""
    a = ctx.args
    folder = Path(a.folder)
    if not (folder / "manifest.json").is_file():
        raise Usage(f"{folder} has no manifest.json")
    cmd = list(a.command or [])
    if cmd and cmd[0] == "--":
        cmd = cmd[1:]
    if not cmd:
        raise Usage("give the command after --, e.g. evidence <folder> -- python locked.py probe_x.py")
    it = ctx.item_for_folder(folder)
    rel = (it or {}).get("folder") or _rel(ctx, folder)
    probes = gate.covering_probes(Path(a.fleet_test), rel)
    named = [s for s in probes if any(Path(arg).name == s for arg in cmd)]
    if not named:
        raise Usage(f"the command runs none of the probes that cover {rel} "
                    f"({', '.join(probes) or 'none cover it'})")
    before = package_for(ctx, folder, it)
    if not before.sha256:
        ctx.out("HOLD  no package can be built, so there is nothing to record a run against: "
                + "; ".join(before.refusals))
        return EXIT_HELD
    cwd = Path(a.cwd) if a.cwd else Path(a.fleet_test)
    ctx.say(f"running in {cwd.name}/: {' '.join(cmd)}")
    try:
        r = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True)
        code, output = r.returncode, (r.stdout or "") + (r.stderr or "")
    except OSError as e:
        code, output = 127, f"could not start: {e}"
    sys.stdout.write(output)
    after = package_for(ctx, folder, it)
    run = {"ts": _now(), "folder": rel, "command": cmd, "exit_code": code,
           "counts": gate.verdict_counts(output), "package_sha256": before.sha256,
           "manifest_version": _manifest(folder).get("version"),
           "output_tail": output.splitlines()[-20:]}
    if after.sha256 != before.sha256:
        run["exit_code"] = code if code else 1
        run["note"] = f"the folder changed during the run (package {after.sha256[:12]} after): not a pass"
    for script in named:
        gate.record_evidence(ctx.state, rel, script, run)
    passed = gate.run_passed(run)
    ctx.out(f"{'PASS' if passed else 'FAIL'} recorded for {', '.join(named)} on {rel}: exit {run['exit_code']}, "
            f"{run['counts']}, package {before.sha256[:12]}" + (f" ({run['note']})" if "note" in run else ""))
    return EXIT_OK if passed else EXIT_HELD


CANCELLABLE = ("PENDING_REVIEW", "STAGED")


def cmd_cancel(ctx: Ctx) -> int:
    """cancelSubmission: withdraw a submission that is pending review (or staged)."""
    a = ctx.args
    it = ctx.item_for_ref(a.item)
    ok, why = gate.check_shippable(it)
    if not ok:
        ctx.out(f"HOLD  {why}")
        return EXIT_HELD
    sid = it["store_id"]
    status = None
    try:
        status = ctx.client().fetch_status(sid)
    except cws.AuthError as e:
        if a.yes_publish:
            raise
        ctx.say(f"fetchStatus skipped ({e}); cannot tell whether a submission is pending")
    if status is not None:
        state = cws.revision_state(status, "submitted")
        if state not in CANCELLABLE:
            ctx.out(f"HOLD  nothing to cancel: submitted revision state is {state}")
            return EXIT_HELD
        ctx.say(f"submitted revision: {state} {cws.revision_versions(status)['submitted']}")
    pub = ctx.publisher() or "<PUBLISHER_ID>"
    line = f"POST {a.base_url.rstrip('/')}/v2/publishers/{pub}/items/{sid}:cancelSubmission  (empty body)"
    if not a.yes_publish:
        ctx.out("DRY RUN (no --yes-publish): nothing sent. Would send:")
        ctx.out("  " + line)
        return EXIT_OK
    rec = {"ts": _now(), "store_id": sid, "before": status}
    try:
        rec["response"] = ctx.client().cancel_submission(sid)
        rec["status_after"] = after = ctx.client().fetch_status(sid)
    except cws.CWSError as e:
        rec["error"] = str(e)
        gate.append_jsonl(ctx.state / "cancellations.jsonl", rec)
        ctx.say(f"API error: {e}")
        return EXIT_API
    gate.append_jsonl(ctx.state / "cancellations.jsonl", rec)
    state = cws.revision_state(after, "submitted")
    if state in CANCELLABLE:
        ctx.say(f"fetchStatus still shows the submission as {state} after cancelSubmission")
        return EXIT_API
    ctx.out(f"CANCELLED {sid}: submitted revision now {state}")
    return EXIT_OK


def cmd_rollback(ctx: Ctx) -> int:
    a = ctx.args
    it = ctx.item_for_ref(a.item)
    ok, why = gate.check_shippable(it)
    if not ok:
        ctx.out(f"HOLD  {why}")
        return EXIT_HELD
    if not a.reason.strip():
        raise Usage("--reason must not be empty")
    sid = it["store_id"]
    status = None
    try:
        status = ctx.client().fetch_status(sid)
    except cws.AuthError as e:
        if a.yes_publish:
            raise
        ctx.say(f"fetchStatus skipped ({e}); versions taken from the registry")
    published = cws.revision_versions(status)["published"] if status else []
    live = gate.max_version(published) or it.get("store_version")
    try:
        gate.parse_version(a.to)
    except ValueError as e:
        raise Usage(str(e))
    if not live or not gate.version_gt(live, a.to):
        ctx.out(f"HOLD  target {a.to} is not lower than the published version {live}")
        return EXIT_HELD
    candidates = [live] + cws.revision_versions(status)["submitted"] if status else [live]
    folder_v = None
    if it.get("folder") and (ctx.root / it["folder"] / "manifest.json").is_file():
        folder_v = _manifest(ctx.root / it["folder"]).get("version")
        candidates.append(folder_v)
    new_version = a.new_version or gate.bump_version(gate.max_version(candidates))
    if not gate.version_gt(new_version, live):
        ctx.out(f"HOLD  new version {new_version} is not higher than published {live}")
        return EXIT_HELD
    pub = ctx.publisher() or "<PUBLISHER_ID>"
    body = {"targetCrxVersion": a.to, "newVersion": new_version,
            "rollbackReason": a.reason, "validateOnly": False}
    line = f"POST {a.base_url.rstrip('/')}/v2/publishers/{pub}/items/{sid}:rollback  body: {json.dumps(body)}"
    if not a.yes_publish:
        ctx.out("DRY RUN (no --yes-publish): nothing sent. Would send:")
        ctx.out("  " + line)
        return EXIT_OK
    rec = {"ts": _now(), "store_id": sid, "from": live, "to": a.to,
           "new_version": new_version, "reason": a.reason}
    try:
        rec["response"] = ctx.client().rollback(sid, a.to, new_version, a.reason)
        rec["status_after"] = ctx.client().fetch_status(sid)
    except cws.CWSError as e:
        rec["error"] = str(e)
        gate.append_jsonl(ctx.state / "rollbacks.jsonl", rec)
        ctx.say(f"API error: {e}")
        return EXIT_API
    gate.append_jsonl(ctx.state / "rollbacks.jsonl", rec)
    ctx.out(f"ROLLED BACK {sid}: {a.to} republished as {new_version} "
            f"(Google: live 'within a minute'; status now "
            f"{cws.revision_versions(rec['status_after'])['published']})")
    return EXIT_OK


# ----------------------------------------------------------------------- CLI

def build_parser() -> Parser:
    p = Parser(prog="ship.py", description=__doc__.split("\n")[1])
    p.add_argument("--registry", default=str(DEFAULT_REGISTRY))
    p.add_argument("--state-dir", default=str(DEFAULT_STATE))
    p.add_argument("--root", default=str(REPO), help="folder the registry's folder paths are relative to")
    p.add_argument("--publisher", help=f"publisher id (else ${ENV_PUBLISHER} or registry publisher_id)")
    p.add_argument("--base-url", default=cws.API_BASE, help=argparse.SUPPRESS)
    p.add_argument("--token-url", default=cws.TOKEN_URL, help=argparse.SUPPRESS)
    p.add_argument("--fleet-test", default=str(REPO / "tools" / "fleet-test"), help=argparse.SUPPRESS)
    sub = p.add_subparsers(dest="cmd", required=True, parser_class=Parser)

    s = sub.add_parser("status", help="fetchStatus for one item or all with a store id")
    s.add_argument("item", nargs="?")

    s = sub.add_parser("metrics", help="queryMetrics, appended as JSON lines")
    s.add_argument("item", nargs="?")
    s.add_argument("--days", type=int, default=28)
    s.add_argument("--out", required=True)

    for name in ("check", "release"):
        s = sub.add_parser(name)
        s.add_argument("folder")
        s.add_argument("--previous", help="previous package (.zip, folder or manifest.json)")
        s.add_argument("--include", action="append", metavar="GLOB",
                       help="ship this unreferenced file pattern (adds to registry ship_include)")
        s.add_argument("--exclude", action="append", metavar="GLOB",
                       help="leave this unreferenced pattern out (adds to registry ship_exclude)")
        s.add_argument("--skip-quality", action="store_true",
                       help="do not run ls-check (printed loudly and recorded in state/skips.jsonl)")
        s.add_argument("--ack-pr", action="append", type=int, metavar="NUMBER",
                       help="release although this open pull request touches the folder "
                            "(recorded in state/skips.jsonl)")
        s.add_argument("--lift-cap", metavar="REASON",
                       help="release past the weekly cap, with Joona's words as the reason "
                            "(recorded in state/skips.jsonl)")
        if name == "check":
            s.add_argument("--offline", action="store_true",
                           help="make no store call at all (live version from the registry)")
        if name == "release":
            s.add_argument("--staged", action="store_true", help="STAGED_PUBLISH instead of DEFAULT_PUBLISH")
            s.add_argument("--yes-publish", action="store_true", help="really send; default is a dry run")
            s.add_argument("--poll-interval", type=float, default=5.0)
            s.add_argument("--upload-timeout", type=float, default=600.0)

    s = sub.add_parser("evidence", help="run a probe command, record its result against the package hash")
    s.add_argument("folder")
    s.add_argument("--cwd", help="where the command runs (default tools/fleet-test)")
    s.add_argument("command", nargs=argparse.REMAINDER)

    s = sub.add_parser("cancel", help="cancelSubmission (dry run unless --yes-publish)")
    s.add_argument("item")
    s.add_argument("--yes-publish", action="store_true")

    s = sub.add_parser("rollback")
    s.add_argument("item")
    s.add_argument("--to", required=True)
    s.add_argument("--reason", required=True)
    s.add_argument("--new-version")
    s.add_argument("--yes-publish", action="store_true")
    return p


COMMANDS = {"status": cmd_status, "metrics": cmd_metrics, "check": cmd_check,
            "release": cmd_release, "evidence": cmd_evidence, "cancel": cmd_cancel,
            "rollback": cmd_rollback}


def main(argv: list[str] | None = None) -> int:
    ctx = None
    try:
        args = build_parser().parse_args(argv)
        ctx = Ctx(args)
        return COMMANDS[args.cmd](ctx)
    except Usage as e:
        print(f"usage error: {e}", file=sys.stderr)
        return EXIT_USAGE
    except cws.CWSError as e:
        msg = ctx.redactor.scrub(e) if ctx else str(e)
        print(f"API error: {msg}", file=sys.stderr)
        return EXIT_API
    except Exception as e:  # last line of defence: never print a secret
        msg = ctx.redactor.scrub(f"{type(e).__name__}: {e}") if ctx else type(e).__name__
        print(f"error: {msg}", file=sys.stderr)
        return EXIT_API


if __name__ == "__main__":
    sys.exit(main())
