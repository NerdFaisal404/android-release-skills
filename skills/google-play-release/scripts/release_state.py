#!/usr/bin/env python3
"""Keep a small release ledger so a resumed session can skip checks that already passed.

The ledger is JSON (default .release/state.json). Every check is tied to the build it
ran against. When the build changes, earlier results are reported as stale instead of
being reused.

  release_state.py init --package com.example.app --version-code 14 --artifact app.aab
  release_state.py record --id qa:onboarding --status passed --device "Pixel 8 emulator API 35" --locale tr-TR --evidence qa/01.png
  release_state.py show
  release_state.py gate --require qa:onboarding qa:launcher-icon
"""

import argparse
import datetime
import hashlib
import json
import os
import sys
from pathlib import Path

SCHEMA = 1
DEFAULT_PATH = Path(".release/state.json")
STATUSES = ("passed", "failed", "blocked", "not_run", "not_applicable")
OK_STATUSES = ("passed", "not_applicable")


def now():
    return datetime.datetime.now(datetime.timezone.utc).replace(microsecond=0).isoformat()


def sha256_file(path):
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def load(path):
    path = Path(path)
    if not path.exists():
        return {"schema": SCHEMA, "package": None, "build": None, "checks": []}
    with open(path, encoding="utf-8") as handle:
        data = json.load(handle)
    if data.get("schema") != SCHEMA:
        raise SystemExit(f"error: {path} uses schema {data.get('schema')}, expected {SCHEMA}")
    return data


def save(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    with open(tmp, "w", encoding="utf-8") as handle:
        json.dump(data, handle, indent=2, ensure_ascii=False)
        handle.write("\n")
    os.replace(tmp, path)


def build_key(build):
    """Identity of a build: version code plus rebuild revision, or the artifact hash if no version is known."""
    if not build:
        return None
    if build.get("versionCode") is not None:
        return f"vc{build['versionCode']}.r{build.get('revision', 1)}"
    hashes = sorted(a["sha256"] for a in (build.get("artifacts") or {}).values())
    return f"sha:{hashes[0]}" if hashes else None


def set_build(data, package=None, version_code=None, version_name=None, artifact=None, sha256=None):
    """Point the ledger at a build. Returns True when it is a different build.

    An APK and an AAB with the same version code are the same build. A second artifact of the
    same kind with a different hash is a rebuild, so earlier results become stale.
    """
    kind = (Path(artifact).suffix.lower().lstrip(".") or "artifact") if artifact else None
    if artifact and not sha256:
        sha256 = sha256_file(artifact)
    old = data.get("build") or {}
    old_key = build_key(old)
    known = (old.get("artifacts") or {}).get(kind or "", {}).get("sha256")
    new_version = version_code is not None and old.get("versionCode") not in (None, version_code)
    rebuild = bool(kind) and known not in (None, sha256)
    if not old or new_version or rebuild:
        same_version = not new_version and old.get("versionCode") is not None
        build = {"revision": old.get("revision", 1) + 1 if same_version and rebuild else 1}
        if not new_version and version_code is None and old.get("versionCode") is not None:
            build["versionCode"] = old["versionCode"]
    else:
        build = dict(old)
        build["artifacts"] = dict(old.get("artifacts") or {})
    if package:
        data["package"] = package
    if version_code is not None:
        build["versionCode"] = version_code
    if version_name is not None:
        build["versionName"] = version_name
    if kind:
        build.setdefault("artifacts", {})[kind] = {"path": str(artifact), "sha256": sha256}
    build["recordedAt"] = now()
    data["build"] = build
    new_key = build_key(build)
    changed = not old or new_version or rebuild
    if not changed and new_key != old_key:
        for c in data["checks"]:
            if c.get("build") == old_key:
                c["build"] = new_key
    return changed


def record(data, check_id, status, device="", locale="", evidence="", note="", version_code=None):
    if status not in STATUSES:
        raise SystemExit(f"error: status must be one of {', '.join(STATUSES)}")
    build = data.get("build")
    if not build:
        raise SystemExit("error: no build in the ledger; run init first")
    if version_code is not None and build.get("versionCode") not in (None, version_code):
        raise SystemExit(
            f"error: checked build has versionCode {version_code}, ledger build has "
            f"{build.get('versionCode')}; run init for the build you tested"
        )
    entry = {
        "id": check_id,
        "status": status,
        "device": device,
        "locale": locale,
        "evidence": evidence,
        "note": note,
        "build": build_key(build),
        "at": now(),
    }
    checks = [
        c for c in data["checks"]
        if not (c["id"] == check_id and c.get("device", "") == device and c.get("locale", "") == locale)
    ]
    checks.append(entry)
    data["checks"] = checks
    return entry


def current(data):
    key = build_key(data.get("build"))
    return [c for c in data["checks"] if c.get("build") == key]


def stale(data):
    key = build_key(data.get("build"))
    return [c for c in data["checks"] if c.get("build") != key]


def gate(data, required=()):
    """Return a list of problems that block the next stage."""
    problems = []
    if not data.get("build"):
        return ["no build recorded"]
    checks = current(data)
    for c in checks:
        if c["status"] not in OK_STATUSES:
            problems.append(f"{c['status']}: {label(c)}")
    present = {c["id"] for c in checks if c["status"] in OK_STATUSES}
    for check_id in required:
        if check_id not in present and not any(c["id"].startswith(check_id + ":") and c["status"] in OK_STATUSES for c in checks):
            problems.append(f"missing: {check_id}")
    return problems


def label(c):
    parts = [c["id"]]
    if c.get("device"):
        parts.append(c["device"])
    if c.get("locale"):
        parts.append(c["locale"])
    return " | ".join(parts)


def show(data, as_json=False):
    if as_json:
        print(json.dumps({"package": data.get("package"), "build": data.get("build"),
                          "current": current(data), "stale": len(stale(data))}, ensure_ascii=False))
        return
    build = data.get("build") or {}
    artifacts = ", ".join(f"{k} {v['sha256'][:12]}" for k, v in (build.get("artifacts") or {}).items()) or "no artifact"
    print(f"package {data.get('package') or '?'} | versionCode {build.get('versionCode', '?')} | "
          f"versionName {build.get('versionName', '?')} | build {build_key(build)} | {artifacts}")
    checks = sorted(current(data), key=lambda c: (c["status"] in OK_STATUSES, c["id"]))
    for c in checks:
        extra = f" -> {c['evidence']}" if c.get("evidence") else ""
        note = f" ({c['note']})" if c.get("note") else ""
        print(f"{c['status'].upper():15} {label(c)}{extra}{note}")
    old = stale(data)
    if old:
        print(f"STALE           {len(old)} result(s) from earlier builds; rerun what still matters")
    if not checks:
        print("no checks recorded for this build")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--state", type=Path, default=DEFAULT_PATH, help="ledger path (default .release/state.json)")
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("init", help="set or switch the build under test")
    p.add_argument("--package")
    p.add_argument("--version-code", type=int)
    p.add_argument("--version-name")
    p.add_argument("--artifact", type=Path, help="AAB or APK; its SHA-256 identifies the build")

    p = sub.add_parser("record", help="add or replace one check result")
    p.add_argument("--id", required=True, help="e.g. qa:onboarding, aab:signer, billing:restore")
    p.add_argument("--status", required=True, choices=STATUSES)
    p.add_argument("--device", default="")
    p.add_argument("--locale", default="")
    p.add_argument("--evidence", default="")
    p.add_argument("--note", default="")
    p.add_argument("--version-code", type=int, help="refuse to record if it differs from the ledger build")

    p = sub.add_parser("show", help="print results for the current build")
    p.add_argument("--json", action="store_true")

    p = sub.add_parser("gate", help="exit 1 if anything blocks the next stage")
    p.add_argument("--require", nargs="*", default=[], help="check ids (or id prefixes) that must have passed")

    args = parser.parse_args(argv)
    data = load(args.state)

    if args.command == "init":
        if args.artifact and not args.artifact.is_file():
            raise SystemExit(f"error: {args.artifact} not found")
        changed = set_build(data, args.package, args.version_code, args.version_name, args.artifact)
        save(args.state, data)
        print(("new build" if changed else "same build") + f"; {len(current(data))} current, {len(stale(data))} stale result(s)")
    elif args.command == "record":
        entry = record(data, args.id, args.status, args.device, args.locale, args.evidence, args.note, args.version_code)
        save(args.state, data)
        print(f"{entry['status'].upper()} {label(entry)}")
    elif args.command == "show":
        show(data, args.json)
    elif args.command == "gate":
        problems = gate(data, args.require)
        for problem in problems:
            print(f"BLOCKED {problem}")
        print("GATE " + ("FAIL" if problems else "PASS"))
        return 1 if problems else 0
    return 0


if __name__ == "__main__":
    sys.exit(main())
