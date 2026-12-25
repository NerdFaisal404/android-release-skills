#!/usr/bin/env python3
"""Find what an iOS App Store release still needs, and remember what is finished.

  ios_release.py scan [project_dir]                 # read-only project summary
  ios_release.py start --bundle-id ID --version 1.0.0 [--build 3]   # build can follow later
  ios_release.py plan                               # every step, with the next open one
  ios_release.py record ID STATUS [--note WHY] [--evidence PATH_OR_URL]
  ios_release.py ipa app.ipa [--bundle-id] [--version] [--build] [--team] [--revenuecat] [--record]

Results live in .release/ios-state.json. A new version or build reopens the steps that
depend on it. Python 3 standard library only. Secret values are never printed.
"""

import argparse
import datetime
import json
import os
import plistlib
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

SCHEMA = 1
DEFAULT_STATE = Path(".release/ios-state.json")
STATUSES = ("done", "waiting", "failed", "not_applicable")
CLOSED = ("done", "not_applicable")
SKIP_DIRS = {".git", "build", "node_modules", ".dart_tool", "Pods", ".idea", "DerivedData", ".symlinks", ".gradle"}

# (stage, [(id, scope, who, what)]). Scope says what reopens a step: a new build, a new
# version, or nothing (app). "you" steps need the app owner.
STAGES = (
    ("Audit", (
        ("audit:project", "version", "agent", "Release branch, version, signing team"),
        ("audit:store", "version", "agent", "App record, builds, products and draft read on the live pages"),
        ("audit:app-record", "app", "agent", "App record exists for the exact bundle ID"),
        ("audit:agreements", "app", "you", "Developer agreements active (Paid Apps too if the app sells anything)"),
    )),
    ("Purchases and RevenueCat", (
        ("purchase:model", "app", "agent", "What the app sells; not_applicable for a free app"),
        ("purchase:product", "app", "agent", "In-app purchase or subscription in App Store Connect"),
        ("purchase:revenuecat", "app", "agent", "RevenueCat app, valid credentials, entitlement and offering"),
        ("purchase:notifications", "app", "agent", "Apple server notification URLs saved"),
    )),
    ("App code", (
        ("app:purchase-code", "version", "agent", "Buy, restore and every purchase result handled on iOS"),
        ("app:privacy-policy", "version", "agent", "Public privacy policy matches this build"),
        ("app:checks", "version", "agent", "Analyzer, tests and secret scan pass; branch pushed"),
    )),
    ("Simulator", (
        ("qa:simulator", "version", "agent", "First launch, main flow, icon, and paywall if any"),
    )),
    ("TestFlight", (
        ("build:ipa", "build", "agent", "Signed IPA verified"),
        ("build:upload", "build", "agent", "Uploaded, processed and assigned to the existing internal group"),
        ("build:encryption", "build", "you", "Encryption question answered"),
        ("purchase:test-buy", "build", "you", "TestFlight purchase made and active in RevenueCat"),
        ("purchase:restore", "build", "you", "Restore works after a reinstall"),
    )),
    ("Store assets", (
        ("store:copy", "version", "agent", "Listing copy checked for each language"),
        ("store:screenshots", "version", "agent", "Screenshots for each required device size"),
        ("purchase:screenshot", "app", "agent", "Paywall screenshot for the purchase review"),
    )),
    ("App Store Connect draft", (
        ("draft:listing", "version", "agent", "Copy and screenshots saved"),
        ("draft:build", "build", "agent", "Tested build attached"),
        ("draft:app-info", "app", "agent", "Category, age rating, content rights, compliance"),
        ("draft:price-countries", "app", "agent", "Price and countries saved"),
        ("draft:privacy", "version", "agent", "App Privacy answers saved, not published"),
        ("draft:purchase", "app", "agent", "Purchase screenshot, notes, price and countries saved"),
        ("draft:review-info", "version", "agent", "Review contact, notes and release option saved"),
    )),
    ("Submit and release", (
        ("submit:approval", "build", "you", "Final summary approved"),
        ("submit:privacy", "version", "agent", "App Privacy answers published"),
        ("submit:review", "build", "agent", "Version and purchase submitted; status Waiting for Review"),
        ("release:live", "version", "you", "Approved by Apple, released, store page checked"),
    )),
)
STEPS = {step[0]: step for _, steps in STAGES for step in steps}


# ---------- ledger ----------

def load(path):
    if not Path(path).exists():
        return {"schema": SCHEMA, "app": {}, "steps": {}}
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    if data.get("schema") != SCHEMA:
        raise SystemExit(f"error: {path} uses schema {data.get('schema')}, expected {SCHEMA}")
    return data


def save(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    os.replace(tmp, path)


def record(data, step_id, status, note="", evidence=""):
    if step_id not in STEPS:
        raise SystemExit(f"error: unknown step {step_id}; run plan to see the step IDs")
    if status != "done" and not note.strip():
        raise SystemExit(f"error: {status} needs --note with the reason, so a later session knows why")
    app = data["app"]
    if not app.get("version"):
        raise SystemExit("error: run start first with the bundle ID and version")
    data["steps"][step_id] = {
        "status": status, "note": note, "evidence": evidence,
        "version": app["version"], "build": app.get("build"),
        "at": datetime.datetime.now(datetime.timezone.utc).date().isoformat(),
    }


def state_of(data, step_id):
    """Return (state, entry). State is a status, open, or reopened."""
    entry = data["steps"].get(step_id)
    if step_id.startswith(("purchase:", "draft:purchase", "app:purchase-code")) and step_id != "purchase:model":
        model = data["steps"].get("purchase:model") or {}
        if model.get("status") == "not_applicable":
            return "not_applicable", {"note": "free app"}
    if not entry:
        return "open", {}
    scope, app = STEPS[step_id][1], data["app"]
    changed = scope != "app" and entry["version"] != app.get("version")
    changed = changed or (scope == "build" and entry["build"] != app.get("build"))
    return ("reopened" if changed else entry["status"]), entry


def print_plan(data):
    app = data["app"]
    print(f"{app.get('bundleId', '?')} {app.get('version', '?')} ({app.get('build') or 'build not chosen'})")
    marks = {"done": "[x]", "not_applicable": "[-]", "waiting": "[~]", "failed": "[!]", "open": "[ ]", "reopened": "[ ]"}
    pending, upcoming = 0, None
    for number, (stage, steps) in enumerate(STAGES, 1):
        rows = [(step, *state_of(data, step[0])) for step in steps]
        left = sum(state not in CLOSED for _, state, _ in rows)
        pending += left
        print(f"\n{number}. {stage}: {'finished' if not left else f'{left} left'}")
        for (step_id, _, who, what), state, entry in rows:
            extra = []
            if state == "reopened":
                extra.append(f"last {entry['status']} for {entry['version']} ({entry['build']})")
            elif state == "done":
                extra.append(entry["at"])
            if entry.get("note"):
                extra.append(entry["note"])
            owner = "  <- you" if who == "you" and state not in CLOSED else ""
            print(f"   {marks[state]} {step_id:23} {what}" + (f" ({'; '.join(extra)})" if extra else "") + owner)
            if upcoming is None and state in ("open", "reopened", "failed"):
                upcoming = step_id
    print(f"\n{pending} step(s) left. " + (f"NEXT {upcoming}" if upcoming else
                                         "Waiting on the marked steps." if pending else "Release finished."))


# ---------- scan ----------

def run(cmd, cwd=None, timeout=20):
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, errors="replace", timeout=timeout, cwd=cwd)
        return proc.returncode, proc.stdout.strip()
    except (OSError, subprocess.TimeoutExpired):
        return 127, ""


def files_under(root, max_depth=7):
    for current, dirs, files in os.walk(root):
        depth = len(Path(current).relative_to(root).parts)
        dirs[:] = [] if depth >= max_depth else sorted(d for d in dirs if d not in SKIP_DIRS)
        for name in [*dirs, *files]:
            yield Path(current) / name


def read(path):
    return path.read_text(encoding="utf-8", errors="ignore") if path.is_file() else ""


def setting(text, name):
    values = {v.strip().strip('"') for v in re.findall(rf"\b{name} = ([^;]+);", text)}
    return sorted(v for v in values if v)


def scan(root):
    out = []
    add = lambda key, value: out.append((key, value))
    files = list(files_under(root))
    projects = [p for p in files if p.suffix == ".xcodeproj"]
    pubspec, package = read(root / "pubspec.yaml"), read(root / "package.json")
    kind = "Flutter" if pubspec else "Expo" if '"expo"' in package else "React Native" if '"react-native"' in package else "native"
    add("project", f"{root} ({kind}, {len(projects)} Xcode project(s))")
    if not projects:
        add("warn", "no .xcodeproj found; generate it with the project's own tool, or run from the app folder")
    for project in projects:
        text = read(project / "project.pbxproj")
        ids = [i for i in setting(text, "PRODUCT_BUNDLE_IDENTIFIER") if not re.search(r"Tests?$", i)]
        add("xcode", f"{project.relative_to(root)} bundle={','.join(ids) or '?'} "
                     f"team={','.join(setting(text, 'DEVELOPMENT_TEAM')) or 'not set'} "
                     f"version={','.join(setting(text, 'MARKETING_VERSION')) or '?'} "
                     f"build={','.join(setting(text, 'CURRENT_PROJECT_VERSION')) or '?'} "
                     f"minimum-iOS={','.join(setting(text, 'IPHONEOS_DEPLOYMENT_TARGET')) or '?'} "
                     f"devices={','.join(setting(text, 'TARGETED_DEVICE_FAMILY')) or '?'} (1 iPhone, 2 iPad)")
        if any(re.match(r"com\.(example|yourcompany|mycompany)\b", i) for i in ids):
            add("warn", "placeholder bundle ID; ask for the real one, it is permanent after the app record exists")
    match = re.search(r"(?m)^version:\s*(\S+)", pubspec)
    if match:
        add("pubspec", f"version {match.group(1)} (Flutter uses this unless the build overrides it)")
    code, branch = run(["git", "branch", "--show-current"], root)
    if code == 0:
        dirty = len(run(["git", "status", "--short"], root)[1].splitlines())
        add("git", f"branch {branch or 'detached'}, {dirty} uncommitted file(s)")
        tracked = run(["git", "ls-files", "*.p8", "*.p12", "*.mobileprovision"], root)[1].splitlines()
        hits = run(["git", "grep", "-IlE", "sk_[A-Za-z0-9]{20,}|BEGIN (EC |RSA )?PRIVATE KEY"], root)[1].splitlines()
        tracked += [h for h in hits if any(KEYS[k].search((root / h).read_bytes()) for k in ("secret", "private") if (root / h).is_file())]
        if not run(["git", "remote"], root)[1]:
            add("warn", "no git remote, so the release branch cannot be pushed yet")
        if tracked:
            add("warn", "possible secrets in git: " + ", ".join(sorted(set(tracked))))
    deps = pubspec + package + " ".join(read(p) for p in files if p.name in ("Podfile", "Package.swift", "Package.resolved", "project.pbxproj"))
    sdks = [name for key, name in (("purchases_flutter", "RevenueCat"), ("react-native-purchases", "RevenueCat"),
                                   ("purchases-ios", "RevenueCat"), ("'RevenueCat'", "RevenueCat"),
                                   ("in_app_purchase", "in_app_purchase"), ("react-native-iap", "react-native-iap")) if key in deps]
    storekit = any(re.search(r"(?m)^\s*import StoreKit\b", read(p)) for p in files if p.suffix == ".swift")
    sdks = sorted(set(sdks)) + (["StoreKit"] if storekit else [])
    add("purchases", (", ".join(sdks) + " (confirm what this build really sells)") if sdks else "no purchase SDK found")
    crypto = sorted({name for name in ("sqlcipher", "pointycastle", "cryptography", "CryptoSwift", "libsodium", "OpenSSL")
                     if name.lower() in deps.lower()})
    add("encryption", (", ".join(crypto) + " bundled") if crypto else "no known bundled library found; check the code before answering")
    for p in files:
        if p.name == "PrivacyInfo.xcprivacy":
            add("exists", f"privacy manifest {p.relative_to(root)}")
        elif p.is_dir() and p.suffix == ".appiconset":
            if any(p.glob("*.png")):
                add("exists", f"icon set {p.relative_to(root)}")
            else:
                add("warn", f"icon set {p.relative_to(root)} has no images")
        elif p.is_dir() and p.name == "metadata" and p.parent.name == "fastlane":
            add("exists", f"fastlane listing {p.relative_to(root)}; update it instead of starting a new one")
        elif p.name == "Fastfile":
            add("exists", f"fastlane lanes {p.relative_to(root)}; use them for builds and uploads")
    for folder in (root / "build/ios/archive", root / "build/ios/ipa"):
        for p in sorted(folder.glob("*")) if folder.is_dir() else []:
            if p.suffix in (".xcarchive", ".ipa"):
                add("exists", f"earlier build {p.relative_to(root)}")
    missing = [t for t in ("xcodebuild", "xcrun", "codesign") if not shutil.which(t)]
    add("xcode-tools", f"missing {', '.join(missing)}" if missing else run(["xcodebuild", "-version"])[1].replace("\n", ", ") or "not configured")
    return out


# ---------- ipa ----------

def profile_plist(raw):
    start, end = raw.find(b"<?xml"), raw.rfind(b"</plist>")
    return plistlib.loads(raw[start:end + 8]) if start >= 0 and end > start else {}


KEYS = {
    "appl": re.compile(rb"(?<![A-Za-z0-9_])appl_[A-Za-z0-9]{20,}"),
    "goog": re.compile(rb"(?<![A-Za-z0-9_])goog_[A-Za-z0-9]{20,}"),
    "test": re.compile(rb"(?<![A-Za-z0-9_])test_[A-Za-z0-9]{24,}"),
    # A real key contains digits; the Flutter engine has plain-word symbols that start with sk_.
    "secret": re.compile(rb"(?<![A-Za-z0-9_])sk_(?=[A-Za-z]*[0-9])[A-Za-z0-9]{20,}"),
    "private": re.compile(rb"-----BEGIN (?:EC |RSA )?PRIVATE KEY-----\s+[A-Za-z0-9+/]{40}"),
}


def check_ipa(path, expected, revenuecat):
    """Return [(PASS|FAIL|WARN|SKIP, message)] for a signed App Store IPA."""
    rows = []
    add = lambda ok, message: rows.append(("PASS" if ok else "FAIL", message))
    with zipfile.ZipFile(path) as archive:
        names = archive.namelist()
        info_name = next((n for n in names if re.fullmatch(r"Payload/[^/]+\.app/Info\.plist", n)), None)
        if not info_name:
            return [("FAIL", "no app found in Payload/")]
        app = info_name[: -len("Info.plist")]
        info = plistlib.loads(archive.read(info_name))
        for label, key in (("bundle-id", "CFBundleIdentifier"), ("version", "CFBundleShortVersionString"), ("build", "CFBundleVersion")):
            want, have = expected.get(label), str(info.get(key))
            add(not want or want == have, f"{label} {have}" + (f", expected {want}" if want and want != have else ""))
        icons = info.get("CFBundleIcons", {}).get("CFBundlePrimaryIcon", {})
        add(bool(icons), f"icon {icons.get('CFBundleIconName') or 'listed'}" if icons else "no primary icon in Info.plist")
        if "ITSAppUsesNonExemptEncryption" in info:
            rows.append(("PASS", f"encryption answer in Info.plist: {info['ITSAppUsesNonExemptEncryption']}"))
        else:
            rows.append(("WARN", "no encryption answer in Info.plist; App Store Connect will ask for it"))
        if app + "embedded.mobileprovision" in names:
            profile = profile_plist(archive.read(app + "embedded.mobileprovision"))
            ent = profile.get("Entitlements", {})
            team = (profile.get("TeamIdentifier") or ["?"])[0]
            want = expected.get("team")
            add(not want or want == team, f"team {team}" + (f", expected {want}" if want and want != team else ""))
            store = "ProvisionedDevices" not in profile and not profile.get("ProvisionsAllDevices") and not ent.get("get-task-allow")
            add(store, "App Store profile" if store else "profile is for development, ad hoc or enterprise, not the App Store")
        else:
            rows.append(("WARN", "no embedded profile; confirm the team and signature another way"))
        manifests = [n for n in names if n.endswith("PrivacyInfo.xcprivacy")]
        rows.append(("PASS" if manifests else "WARN", f"{len(manifests)} privacy manifest(s)"))
        found = {kind: set() for kind in KEYS}
        for name in names:
            if name.endswith("/"):
                continue
            blob = archive.read(name)
            for kind, pattern in KEYS.items():
                if pattern.search(blob):
                    found[kind].add(name[len(app):] if name.startswith(app) else name)
        for kind, label in (("secret", "RevenueCat secret key"), ("private", "private key")):
            add(not found[kind], f"no {label}" if not found[kind] else f"{label} inside {', '.join(sorted(found[kind]))}")
        if revenuecat:
            add(bool(found["appl"]), "iOS RevenueCat key present" if found["appl"] else "no appl_ key in the build")
            add(any("revenuecat" in n.lower() for n in manifests), "RevenueCat privacy manifest")
            for kind, label in (("goog", "Android RevenueCat key"), ("test", "possible Test Store key")):
                if found[kind]:
                    rows.append(("WARN", f"{label} inside {', '.join(sorted(found[kind]))}"))
    if shutil.which("codesign") and shutil.which("ditto"):
        with tempfile.TemporaryDirectory() as tmp:
            run(["ditto", "-x", "-k", str(path), tmp], timeout=300)
            bundle = next(Path(tmp, "Payload").glob("*.app"), None)
            code = run(["codesign", "--verify", "--deep", "--strict", str(bundle)], timeout=300)[0] if bundle else 1
            add(code == 0, "code signature valid" if code == 0 else "code signature check failed")
    else:
        rows.append(("SKIP", "code signature needs macOS"))
    return rows


# ---------- command line ----------

def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--state", type=Path, default=DEFAULT_STATE, help="ledger path (default .release/ios-state.json)")
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("scan", help="summarize the project; changes nothing")
    p.add_argument("project", nargs="?", type=Path, default=Path("."))
    p = sub.add_parser("start", help="set the version and build being released")
    p.add_argument("--bundle-id")
    p.add_argument("--version")
    p.add_argument("--build", help="leave out until the uploaded builds are known")
    p.add_argument("--replace-id", action="store_true", help="correct a wrong bundle ID in this ledger")
    sub.add_parser("plan", help="list every step and the next open one")
    p = sub.add_parser("record", help="save the result of one step")
    p.add_argument("id")
    p.add_argument("status", choices=STATUSES)
    p.add_argument("--note", default="")
    p.add_argument("--evidence", default="")
    p = sub.add_parser("ipa", help="check a signed IPA before upload")
    p.add_argument("file", type=Path)
    for name in ("--bundle-id", "--version", "--build", "--team"):
        p.add_argument(name)
    p.add_argument("--revenuecat", action="store_true", help="also require the RevenueCat key and privacy manifest")
    p.add_argument("--record", action="store_true", help="save the result as build:ipa")
    args = parser.parse_args(argv)

    if args.command == "scan":
        for key, value in scan(args.project.resolve()):
            print(f"{key:12} {value}")
        return 0
    data = load(args.state)
    if args.command == "start":
        new = {"bundleId": args.bundle_id, "version": args.version, "build": args.build}
        old_id = data["app"].get("bundleId")
        if old_id and args.bundle_id and old_id != args.bundle_id and not args.replace_id:
            raise SystemExit(f"error: this ledger belongs to {old_id}; add --replace-id to correct the ID, "
                             "or --state FILE for another app")
        data["app"].update({k: v for k, v in new.items() if v})
        missing = [k for k in ("bundleId", "version") if not data["app"].get(k)]
        if missing:
            raise SystemExit(f"error: still need {', '.join(missing)}")
        save(args.state, data)
        print_plan(data)
    elif args.command == "plan":
        print_plan(data)
    elif args.command == "record":
        record(data, args.id, args.status, args.note, args.evidence)
        save(args.state, data)
        print(f"{args.status.upper()} {args.id}")
    elif args.command == "ipa":
        if not args.file.is_file():
            raise SystemExit(f"error: {args.file} not found")
        app = data["app"]
        expected = {"bundle-id": args.bundle_id or app.get("bundleId"), "version": args.version or app.get("version"),
                    "build": args.build or app.get("build"), "team": args.team}
        rows = check_ipa(args.file, expected, args.revenuecat)
        for status, message in rows:
            print(f"{status} {message}")
        bad = [m for s, m in rows if s == "FAIL"]
        if args.record:
            record(data, "build:ipa", "failed" if bad else "done", "; ".join(bad), str(args.file))
            save(args.state, data)
        return 1 if bad else 0
    return 0


if __name__ == "__main__":
    sys.exit(main())
