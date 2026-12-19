#!/usr/bin/env python3
"""Check a signed Android App Bundle before upload and print one PASS/FAIL/WARN/SKIP line per check.

  aab_check.py app-release.aab --expected-package com.example.app --min-target-sdk 35 \
      --expected-sha256 AB:CD:... --state .release/state.json

Checks: bundle structure, bundletool validate, manifest identity and SDK levels,
signer certificate, jarsigner verification, and 16 KB ELF alignment of native
libraries for 64-bit ABIs. A missing tool gives SKIP, never a silent pass.
Exit code 1 when any check fails.
"""

import argparse
import json
import re
import shutil
import struct
import subprocess
import sys
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import release_state  # noqa: E402

ANDROID_NS = "{http://schemas.android.com/apk/res/android}"
PAGE_16K = 16384
ABIS_16K = ("arm64-v8a", "x86_64")


class Report:
    def __init__(self):
        self.rows = []

    def add(self, status, check_id, detail=""):
        self.rows.append({"status": status, "id": check_id, "detail": detail})

    @property
    def failed(self):
        return any(r["status"] == "FAIL" for r in self.rows)


def run(cmd, timeout=180):
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    except (OSError, subprocess.TimeoutExpired) as error:
        return 127, str(error)
    return proc.returncode, (proc.stdout + proc.stderr).strip()


def bundletool_cmd(explicit):
    if explicit:
        path = Path(explicit)
        if path.suffix == ".jar":
            return ["java", "-jar", str(path)] if shutil.which("java") else None
        return [str(path)]
    found = shutil.which("bundletool")
    return [found] if found else None


def check_structure(aab, report):
    try:
        with zipfile.ZipFile(aab) as archive:
            names = archive.namelist()
            bad = archive.testzip()
    except zipfile.BadZipFile as error:
        report.add("FAIL", "aab:structure", f"not a ZIP bundle ({error})")
        return []
    if bad:
        report.add("FAIL", "aab:structure", f"corrupt entry {bad}")
    elif "base/manifest/AndroidManifest.xml" not in names:
        report.add("FAIL", "aab:structure", "base/manifest/AndroidManifest.xml missing")
    else:
        modules = sorted({n.split("/", 1)[0] for n in names if "/manifest/AndroidManifest.xml" in n})
        report.add("PASS", "aab:structure", f"modules: {', '.join(modules)}")
    return names


def check_manifest(bt, aab, args, report):
    if not bt:
        report.add("SKIP", "aab:validate", "bundletool not found; pass --bundletool path/to/bundletool.jar")
        report.add("SKIP", "aab:manifest", "needs bundletool")
        return {}
    code, out = run(bt + ["validate", f"--bundle={aab}"])
    report.add("PASS" if code == 0 else "FAIL", "aab:validate", "" if code == 0 else out.splitlines()[-1][:200])
    code, out = run(bt + ["dump", "manifest", f"--bundle={aab}", "--module=base"])
    if code != 0:
        report.add("FAIL", "aab:manifest", out[:200])
        return {}
    try:
        root = ET.fromstring(out[out.find("<"):])
    except ET.ParseError as error:
        report.add("FAIL", "aab:manifest", f"unreadable manifest ({error})")
        return {}
    sdk = root.find("uses-sdk")
    info = {
        "package": root.get("package"),
        "versionCode": int(root.get(ANDROID_NS + "versionCode", "0") or 0),
        "versionName": root.get(ANDROID_NS + "versionName"),
        "minSdk": int(sdk.get(ANDROID_NS + "minSdkVersion")) if sdk is not None and sdk.get(ANDROID_NS + "minSdkVersion") else None,
        "targetSdk": int(sdk.get(ANDROID_NS + "targetSdkVersion")) if sdk is not None and sdk.get(ANDROID_NS + "targetSdkVersion") else None,
        "permissions": sorted(p.get(ANDROID_NS + "name") for p in root.iter("uses-permission")),
        "debuggable": (root.find("application") is not None
                       and root.find("application").get(ANDROID_NS + "debuggable") == "true"),
    }
    problems = []
    if args.expected_package and info["package"] != args.expected_package:
        problems.append(f"package {info['package']} != {args.expected_package}")
    if args.expected_version_code and info["versionCode"] != args.expected_version_code:
        problems.append(f"versionCode {info['versionCode']} != {args.expected_version_code}")
    if info["debuggable"]:
        problems.append("application is debuggable")
    detail = f"{info['package']} {info['versionName']} ({info['versionCode']}) min {info['minSdk']} target {info['targetSdk']}"
    report.add("FAIL" if problems else "PASS", "aab:manifest", "; ".join(problems) or detail)
    if args.min_target_sdk:
        if info["targetSdk"] is None:
            report.add("WARN", "aab:target-sdk", "targetSdkVersion not found in manifest")
        elif info["targetSdk"] < args.min_target_sdk:
            report.add("FAIL", "aab:target-sdk", f"target {info['targetSdk']} < required {args.min_target_sdk}")
        else:
            report.add("PASS", "aab:target-sdk", f"target {info['targetSdk']}")
    report.add("INFO", "aab:permissions", ", ".join(info["permissions"]) or "none")
    return info


def normalize_fp(value):
    return re.sub(r"[^0-9A-F]", "", (value or "").upper())


def check_signer(aab, args, report):
    if not shutil.which("keytool"):
        report.add("SKIP", "aab:signer", "keytool not found (install a JDK)")
    else:
        code, out = run(["keytool", "-printcert", "-jarfile", str(aab)])
        match = re.search(r"SHA256:\s*([0-9A-Fa-f:]+)", out)
        if not match:
            report.add("FAIL", "aab:signer", "bundle is not signed" if "Not a signed jar" in out else out[:200])
        else:
            fp = match.group(1)
            owner = re.search(r"Owner:\s*(.+)", out)
            if args.expected_sha256 and normalize_fp(fp) != normalize_fp(args.expected_sha256):
                report.add("FAIL", "aab:signer", f"SHA-256 {fp} != expected upload certificate")
            else:
                note = "" if args.expected_sha256 else " (pass --expected-sha256 to compare with the upload key)"
                report.add("PASS", "aab:signer", f"SHA-256 {fp}{' ' + owner.group(1).strip() if owner else ''}{note}")
    if not shutil.which("jarsigner"):
        report.add("SKIP", "aab:jarsigner", "jarsigner not found")
    else:
        code, out = run(["jarsigner", "-verify", str(aab)])
        ok = code == 0 and "jar verified" in out
        report.add("PASS" if ok else "FAIL", "aab:jarsigner", "" if ok else out.splitlines()[0][:200] if out else "verification failed")


def elf_load_alignments(data):
    """Return p_align of each PT_LOAD segment, or None if the data is not ELF."""
    if len(data) < 52 or data[:4] != b"\x7fELF":
        return None
    is64 = data[4] == 2
    endian = "<" if data[5] == 1 else ">"
    if is64:
        phoff, = struct.unpack_from(endian + "Q", data, 0x20)
        phentsize, phnum = struct.unpack_from(endian + "HH", data, 0x36)
    else:
        phoff, = struct.unpack_from(endian + "I", data, 0x1C)
        phentsize, phnum = struct.unpack_from(endian + "HH", data, 0x2A)
    aligns = []
    for i in range(phnum):
        off = phoff + i * phentsize
        if off + phentsize > len(data):
            break
        p_type, = struct.unpack_from(endian + "I", data, off)
        if p_type != 1:
            continue
        if is64:
            p_align, = struct.unpack_from(endian + "Q", data, off + 48)
        else:
            p_align, = struct.unpack_from(endian + "I", data, off + 28)
        aligns.append(p_align)
    return aligns


def check_native(aab, names, report):
    libs = [n for n in names if re.search(r"/lib/[^/]+/[^/]+\.so$", n)]
    if not libs:
        report.add("SKIP", "aab:16kb", "no native libraries")
        return
    bad, checked = [], 0
    with zipfile.ZipFile(aab) as archive:
        for name in libs:
            abi = name.split("/lib/", 1)[1].split("/", 1)[0]
            if abi not in ABIS_16K:
                continue
            with archive.open(name) as handle:
                head = handle.read(1 << 16)
            aligns = elf_load_alignments(head)
            checked += 1
            if aligns is None:
                bad.append(f"{name} (not ELF)")
            elif any(a < PAGE_16K for a in aligns):
                bad.append(f"{name} (align {min(aligns)})")
    if not checked:
        report.add("SKIP", "aab:16kb", "no 64-bit native libraries")
    elif bad:
        report.add("FAIL", "aab:16kb", f"{len(bad)}/{checked} not 16 KB aligned: " + ", ".join(bad[:5]))
    else:
        report.add("PASS", "aab:16kb", f"{checked} 64-bit libraries have 16 KB LOAD alignment")


BUNDLE_CHECKS = ("aab:structure", "aab:validate", "aab:manifest", "aab:signer", "aab:jarsigner", "aab:16kb")


def already_passed(state_path, aab):
    """True when the ledger's current build is this exact AAB and every bundle check passed."""
    if not Path(state_path).exists():
        return False
    data = release_state.load(state_path)
    known = ((data.get("build") or {}).get("artifacts") or {}).get("aab", {}).get("sha256")
    if not known or known != release_state.sha256_file(aab):
        return False
    checks = release_state.current(data)
    return all(release_state.satisfied(checks, i) for i in BUNDLE_CHECKS)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("aab", type=Path)
    parser.add_argument("--bundletool", help="bundletool binary or .jar (default: bundletool on PATH)")
    parser.add_argument("--expected-package")
    parser.add_argument("--expected-version-code", type=int)
    parser.add_argument("--expected-sha256", help="upload certificate SHA-256 from Play Console")
    parser.add_argument("--min-target-sdk", type=int, help="current Play target API requirement")
    parser.add_argument("--state", type=Path, help="record results in this release ledger")
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--force", action="store_true", help="rerun even if this exact bundle already passed")
    args = parser.parse_args(argv)

    if not args.aab.is_file():
        raise SystemExit(f"error: {args.aab} not found")
    if args.state and not args.force and already_passed(args.state, args.aab):
        print(f"SKIP aab:*           {args.aab.name} already passed every bundle check in {args.state}; --force to rerun")
        return 0
    report = Report()
    names = check_structure(args.aab, report)
    info = check_manifest(bundletool_cmd(args.bundletool), args.aab, args, report)
    check_signer(args.aab, args, report)
    if names:
        check_native(args.aab, names, report)

    if args.state:
        data = release_state.load(args.state)
        release_state.set_build(data, info.get("package"), info.get("versionCode"),
                                info.get("versionName"), args.aab)
        for row in report.rows:
            if row["status"] in ("PASS", "FAIL", "SKIP"):
                status = {"PASS": "passed", "FAIL": "failed", "SKIP": "not_run"}[row["status"]]
                if row["status"] == "SKIP" and row["detail"].startswith("no "):
                    status = "not_applicable"
                release_state.record(data, row["id"], status, note=row["detail"][:160] or row["status"].lower())
        release_state.save(args.state, data)

    if args.json:
        print(json.dumps({"artifact": str(args.aab), "manifest": info, "checks": report.rows}))
    else:
        for row in report.rows:
            print(f"{row['status']:4} {row['id']:16} {row['detail']}".rstrip())
    return 1 if report.failed else 0


if __name__ == "__main__":
    sys.exit(main())
