#!/usr/bin/env python3
"""Summarize the release environment in one short report so the agent does not rediscover it.

  preflight.py [project_dir] [--json]

Reports the project type, Gradle identifiers read statically from build files, signing
setup, available release tools, connected adb devices with phone/tablet class, and release
work that already exists in the project (ledger, built bundles, Play metadata, store packs,
billing SDKs) so it is reused instead of recreated.
Static values are hints: confirm the shipped identity with aab_check.py.
"""

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

TOOLS = ("adb", "bundletool", "java", "keytool", "jarsigner", "zipalign", "apksigner",
         "flutter", "npx", "eas", "fastlane", "gh")
SKIP_DIRS = {".git", "build", "node_modules", ".gradle", ".dart_tool", "Pods", ".idea"}


def run(cmd, timeout=20):
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        return proc.returncode, proc.stdout.strip()
    except (OSError, subprocess.TimeoutExpired):
        return 127, ""


def project_type(root):
    kinds = []
    if (root / "pubspec.yaml").exists():
        kinds.append("flutter")
    pkg = root / "package.json"
    if pkg.exists():
        text = pkg.read_text(encoding="utf-8", errors="ignore")
        if '"expo"' in text:
            kinds.append("expo")
        elif '"react-native"' in text:
            kinds.append("react-native")
    if any((root / n).exists() for n in ("settings.gradle", "settings.gradle.kts",
                                         "android/settings.gradle", "android/settings.gradle.kts")):
        kinds.append("gradle")
    if (root / "shared").is_dir() and "gradle" in kinds and list(root.glob("*/src/commonMain")):
        kinds.append("kotlin-multiplatform")
    return kinds or ["unknown"]


def app_build_files(root):
    found = []
    for path in root.rglob("build.gradle*"):
        if SKIP_DIRS.intersection(path.parts):
            continue
        text = path.read_text(encoding="utf-8", errors="ignore")
        if re.search(r"com\.android\.application|id\s*\(?\s*[\"']com\.android\.application", text):
            found.append((path, text))
    return found


def grab(pattern, text):
    match = re.search(pattern, text)
    return match.group(1) if match else None


def product_flavors(text):
    """Names declared directly inside productFlavors { ... }."""
    start = re.search(r"productFlavors\s*\{", text)
    if not start:
        return []
    depth, i, names, line_start = 1, start.end(), [], start.end()
    while i < len(text) and depth:
        ch = text[i]
        if ch == "{":
            if depth == 1:
                head = text[line_start:i]
                match = re.search(r"(?:create|register)\(\s*[\"'](\w+)[\"']\s*\)\s*$|(\w+)\s*$", head)
                if match:
                    names.append(match.group(1) or match.group(2))
            depth += 1
        elif ch == "}":
            depth -= 1
        if ch in "{}\n":
            line_start = i + 1
        i += 1
    return sorted(set(names))


def gradle_info(path, text):
    info = {
        "file": str(path),
        "applicationId": grab(r"applicationId\s*=?\s*[\"']([\w.]+)[\"']", text),
        "namespace": grab(r"namespace\s*=?\s*[\"']([\w.]+)[\"']", text),
        "versionCode": grab(r"versionCode\s*=?\s*(\d+|[\w.()\"']+)", text),
        "versionName": grab(r"versionName\s*=?\s*([\"'][^\"']+[\"']|[\w.()]+)", text),
        "minSdk": grab(r"minSdk(?:Version)?\s*=?\s*(\w[\w.]*)", text),
        "targetSdk": grab(r"targetSdk(?:Version)?\s*=?\s*(\w[\w.]*)", text),
        "flavors": product_flavors(text),
        "releaseSigning": bool(re.search(r"signingConfig\s*=?\s*signingConfigs\.(?:getByName\(\s*[\"'])?release", text)),
        "minify": grab(r"isMinifyEnabled\s*=\s*(true|false)|minifyEnabled\s+(true|false)", text),
    }
    if info["versionName"]:
        info["versionName"] = info["versionName"].strip("\"'")
    if "flutter" in text.lower() and info["versionCode"] and not info["versionCode"].isdigit():
        info["versionCode"] += " (from pubspec version)"
    return {k: v for k, v in info.items() if v not in (None, [], "")}


def pubspec_version(root):
    path = root / "pubspec.yaml"
    if path.exists():
        return grab(r"(?m)^version:\s*(\S+)", path.read_text(encoding="utf-8", errors="ignore"))
    return None


def signing_files(root):
    hits = []
    for pattern in ("key.properties", "keystore.properties", "android/key.properties"):
        if (root / pattern).exists():
            hits.append(pattern)
    return hits


BILLING_SDKS = {
    "com.revenuecat.purchases": "RevenueCat",
    "purchases_flutter": "RevenueCat (Flutter)",
    "react-native-purchases": "RevenueCat (React Native)",
    "com.android.billingclient": "Play Billing Library",
    "in_app_purchase": "in_app_purchase (Flutter)",
    "react-native-iap": "react-native-iap",
}


def walk(root, max_depth=7):
    """Yield files and folders under root. Skip caches and dependencies; inside build/ keep only outputs/."""
    for current, dirs, files in os.walk(root):
        rel = Path(current).relative_to(root).parts
        inside_build = "build" in rel and "outputs" not in rel
        if len(rel) >= max_depth:
            dirs[:] = []
        elif inside_build:
            dirs[:] = [d for d in dirs if d == "outputs"]
        else:
            dirs[:] = [d for d in dirs if d not in SKIP_DIRS - {"build"}]
        here = Path(current)
        for name in dirs:
            yield here / name
        if not inside_build:
            for name in files:
                yield here / name


def existing_work(root):
    """Release work already present. Each item: kind, path, detail, and what to do with it."""
    found = []
    ledger = root / ".release/state.json"
    if ledger.exists():
        try:
            data = json.loads(ledger.read_text(encoding="utf-8"))
            build = data.get("build") or {}
            detail = f"{data.get('package')} versionCode {build.get('versionCode')} with {len(data.get('checks', []))} result(s)"
        except (ValueError, OSError):
            detail = "unreadable"
        found.append(("ledger", ledger, detail, "run release_state.py next and continue from the open stage"))
    files = list(walk(root))
    bundles = sorted((p for p in files if p.suffix in (".aab", ".apk") and "outputs" in p.parts),
                     key=lambda p: p.stat().st_mtime, reverse=True)
    for p in bundles[:4]:
        found.append(("artifact", p, f"{p.stat().st_size // 1024} KB",
                      "reuse if it is the intended candidate; aab_check.py skips it when it already passed"))
    for p in files:
        parts = p.parts
        if p.name == "Fastfile":
            found.append(("fastlane", p, "", "use its lanes for builds and uploads"))
        if p.is_dir() and parts[-3:-1] == ("metadata", "android"):
            found.append(("play-metadata", p, "fastlane supply listing", "update these files instead of writing a new listing"))
        if p.is_dir() and parts[-2:-1] == ("listings",) and "play" in parts:
            found.append(("play-metadata", p, "Gradle Play Publisher listing", "update these files instead of writing a new listing"))
        if p.name == "START-HERE.md" and (p.parent / "Google-Play").is_dir():
            found.append(("store-pack", p.parent, "", "run assets_check.py on it before producing new assets"))
        if p.name == "PRIVACY.md" or p.name.lower().startswith("privacy-policy"):
            found.append(("privacy", p, "", "check it matches the public policy URL"))
    if "com.github.triplet.play" in " ".join(t for _, t in app_build_files(root)):
        found.append(("publisher", root, "Gradle Play Publisher plugin", "use its tasks for uploads"))
    deps = " ".join(p.read_text(encoding="utf-8", errors="ignore") for p in files
                    if p.name in ("build.gradle", "build.gradle.kts", "libs.versions.toml", "pubspec.yaml", "package.json"))
    sdks = sorted({name for key, name in BILLING_SDKS.items() if key in deps})
    if sdks:
        found.append(("billing-sdk", root, ", ".join(sdks),
                      "an SDK alone does not mean the build sells anything; confirm billing:model"))
    return found


def devices():
    if not shutil.which("adb"):
        return None
    code, out = run(["adb", "devices", "-l"])
    rows = []
    for line in out.splitlines()[1:]:
        parts = line.split()
        if len(parts) < 2:
            continue
        serial, state = parts[0], parts[1]
        row = {"serial": serial, "state": state}
        if state == "device":
            sh = lambda *a: run(["adb", "-s", serial, "shell", *a])[1]
            row["model"] = sh("getprop", "ro.product.model")
            row["api"] = sh("getprop", "ro.build.version.sdk")
            row["emulator"] = serial.startswith("emulator-") or sh("getprop", "ro.kernel.qemu") == "1"
            size = re.findall(r"(\d+)x(\d+)", sh("wm", "size"))
            density = re.findall(r"(\d+)", sh("wm", "density"))
            if size and density:
                w, h = map(int, size[-1])
                sw = round(min(w, h) * 160 / int(density[-1]))
                row["smallestWidthDp"] = sw
                row["class"] = "tablet" if sw >= 600 else "phone"
        rows.append(row)
    return rows


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("project", nargs="?", default=".", type=Path)
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--no-devices", action="store_true", help="skip adb device queries")
    args = parser.parse_args(argv)
    root = args.project.resolve()

    result = {
        "project": str(root),
        "type": project_type(root),
        "apps": [gradle_info(p, t) for p, t in app_build_files(root)],
        "pubspecVersion": pubspec_version(root),
        "signingFiles": signing_files(root),
        "tools": {t: bool(shutil.which(t)) for t in TOOLS},
        "devices": None if args.no_devices else devices(),
        "existing": [{"kind": k, "path": str(p), "detail": d, "reuse": r} for k, p, d, r in existing_work(root)],
    }
    if args.json:
        print(json.dumps({k: v for k, v in result.items() if v not in (None, [])}))
        return 0

    print(f"project  {root} ({', '.join(result['type'])})")
    for app in result["apps"] or [{"file": "no com.android.application module found"}]:
        fields = " ".join(f"{k}={v}" for k, v in app.items() if k != "file")
        print(f"app      {app['file']} {fields}".rstrip())
    if result["pubspecVersion"]:
        print(f"pubspec  version {result['pubspecVersion']}")
    print(f"signing  {', '.join(result['signingFiles']) or 'no key.properties found'}")
    have = [t for t, ok in result["tools"].items() if ok]
    missing = [t for t, ok in result["tools"].items() if not ok]
    print(f"tools    have: {' '.join(have) or '-'} | missing: {' '.join(missing) or '-'}")
    if result["devices"] is None:
        print("devices  adb not available" if not args.no_devices else "devices  skipped")
    elif not result["devices"]:
        print("devices  none connected")
    for d in result["devices"] or []:
        kind = "emulator" if d.get("emulator") else "physical"
        print(f"device   {d['serial']} {d['state']} {d.get('model', '')} API {d.get('api', '?')} "
              f"{kind} {d.get('class', '?')} sw{d.get('smallestWidthDp', '?')}dp")
    for item in result["existing"]:
        detail = f" ({item['detail']})" if item["detail"] else ""
        print(f"exists   {item['kind']}: {item['path']}{detail} -> {item['reuse']}")
    if not result["existing"]:
        print("exists   no earlier release work found")
    return 0


if __name__ == "__main__":
    sys.exit(main())
