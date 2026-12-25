"""Offline tests for the skill scripts. Run: python3 -m unittest discover tests"""

import contextlib
import importlib.util
import io
import json
import os
import plistlib
import shutil
import stat
import struct
import subprocess
import sys
import tempfile
import unittest
import zipfile
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PLAY = ROOT / "skills/google-play-release/scripts"
ASSETS = ROOT / "skills/localized-store-assets/scripts"
IOS = ROOT / "skills/ios-app-store-release/scripts"
sys.path[:0] = [str(PLAY), str(ASSETS), str(IOS)]

import ios_release  # noqa: E402
import release_state  # noqa: E402


def png(path, width, height, alpha=False):
    color = 6 if alpha else 2
    row = b"\x00" + b"\x80" * (width * (4 if alpha else 3))
    raw = zlib.compress(row * height)

    def chunk(kind, body):
        return struct.pack(">I", len(body)) + kind + body + struct.pack(">I", zlib.crc32(kind + body))

    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, color, 0, 0, 0))
                     + chunk(b"IDAT", raw) + chunk(b"IEND", b""))


def elf64(align):
    header = bytearray(64)
    header[:6] = b"\x7fELF\x02\x01"
    struct.pack_into("<Q", header, 0x20, 64)
    struct.pack_into("<HH", header, 0x36, 56, 1)
    ph = bytearray(56)
    struct.pack_into("<I", ph, 0, 1)
    struct.pack_into("<Q", ph, 48, align)
    return bytes(header + ph)


def write_exec(path, body):
    path.write_text(body)
    path.chmod(path.stat().st_mode | stat.S_IEXEC)


class Temp(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())

    def tearDown(self):
        shutil.rmtree(self.tmp)


class ReleaseStateTest(Temp):
    def test_results_go_stale_when_build_changes(self):
        state = self.tmp / "state.json"
        aab = self.tmp / "a.aab"
        aab.write_bytes(b"one")
        run = lambda *a: release_state.main(["--state", str(state), *a])
        run("init", "--package", "com.example", "--version-code", "3", "--artifact", str(aab))
        run("record", "--id", "qa:onboarding", "--status", "passed", "--device", "phone")
        self.assertEqual(run("gate", "--require", "qa:onboarding"), 0)
        self.assertEqual(run("gate", "--require", "qa:launcher-icon"), 1)

        aab.write_bytes(b"two")
        run("init", "--version-code", "4", "--artifact", str(aab))
        data = release_state.load(state)
        self.assertEqual(len(release_state.current(data)), 0)
        self.assertEqual(len(release_state.stale(data)), 1)
        self.assertEqual(run("gate", "--require", "qa:onboarding"), 1)

    def test_apk_then_aab_keeps_results_but_rebuild_makes_them_stale(self):
        state = self.tmp / "state.json"
        apk, aab = self.tmp / "app.apk", self.tmp / "app.aab"
        apk.write_bytes(b"apk")
        aab.write_bytes(b"aab")
        run = lambda *a: release_state.main(["--state", str(state), *a])
        run("init", "--package", "com.example", "--version-code", "14", "--artifact", str(apk))
        run("record", "--id", "qa:onboarding", "--status", "passed")
        run("init", "--version-code", "14", "--artifact", str(aab))
        self.assertEqual(run("gate", "--require", "qa:onboarding"), 0)
        aab.write_bytes(b"rebuilt aab")
        run("init", "--artifact", str(aab))
        data = release_state.load(state)
        self.assertEqual(data["build"]["revision"], 2)
        self.assertEqual(data["build"]["versionCode"], 14)
        self.assertEqual(run("gate", "--require", "qa:onboarding"), 1)

    def test_version_learned_later_keeps_results(self):
        state = self.tmp / "state.json"
        aab = self.tmp / "app.aab"
        aab.write_bytes(b"aab")
        run = lambda *a: release_state.main(["--state", str(state), *a])
        run("init", "--artifact", str(aab))
        run("record", "--id", "aab:signer", "--status", "passed")
        run("init", "--version-code", "9", "--artifact", str(aab))
        self.assertEqual(run("gate", "--require", "aab:signer"), 0)

    def test_failed_check_blocks_and_version_mismatch_is_refused(self):
        state = self.tmp / "state.json"
        run = lambda *a: release_state.main(["--state", str(state), *a])
        run("init", "--package", "com.example", "--version-code", "7")
        with self.assertRaises(SystemExit):
            run("record", "--id", "qa:launch", "--status", "failed", "--locale", "ar")
        run("record", "--id", "qa:launch", "--status", "failed", "--locale", "ar", "--note", "crash on start")
        self.assertEqual(run("gate"), 1)
        run("record", "--id", "qa:launch", "--status", "passed", "--locale", "ar")
        self.assertEqual(run("gate", "--require", "qa:launch"), 0)
        with self.assertRaises(SystemExit):
            run("record", "--id", "qa:launch", "--status", "passed", "--version-code", "8")


    def test_next_skips_finished_stages_and_billing_for_free_apps(self):
        state = self.tmp / "state.json"
        run = lambda *a: release_state.main(["--state", str(state), *a])
        run("init", "--package", "com.example", "--version-code", "3")
        data = release_state.load(state)
        self.assertEqual(release_state.next_stage(data)[0], "device-qa")
        for check in ("qa:launch", "qa:onboarding", "qa:home", "qa:locale", "qa:launcher-icon"):
            run("record", "--id", check, "--status", "passed")
        run("record", "--id", "billing:model", "--status", "not_applicable", "--note", "free build, no purchase paths")
        run("record", "--id", "play:record", "--status", "passed")
        data = release_state.load(state)
        name, _, missing, _ = release_state.next_stage(data)
        self.assertEqual(name, "bundle")
        self.assertIn("aab:signer", missing)
        states = {n: st for n, st, _, _ in release_state.stages(data)}
        self.assertEqual(states["billing"], "skipped")
        self.assertEqual(states["device-qa"], "done")

    def test_clean_removes_only_stale_captures_inside_the_ledger_folder(self):
        state = self.tmp / ".release/state.json"
        old_shot = self.tmp / ".release/qa/old.png"
        new_shot = self.tmp / ".release/qa/new.png"
        outside = self.tmp / "outside.png"
        for f in (old_shot, new_shot, outside):
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_bytes(b"x")
        run = lambda *a: release_state.main(["--state", str(state), *a])
        run("init", "--version-code", "1")
        run("record", "--id", "qa:launch", "--status", "passed", "--evidence", str(old_shot))
        run("record", "--id", "qa:home", "--status", "passed", "--evidence", str(outside))
        run("init", "--version-code", "2")
        run("record", "--id", "qa:launch", "--status", "passed", "--evidence", str(new_shot))
        run("clean")
        self.assertTrue(old_shot.exists())
        run("clean", "--yes")
        self.assertFalse(old_shot.exists())
        self.assertTrue(new_shot.exists())
        self.assertTrue(outside.exists())
        data = release_state.load(state)
        self.assertEqual(len(data["checks"]), 1)


class AabCheckTest(Temp):
    def make_aab(self, align):
        aab = self.tmp / "app.aab"
        with zipfile.ZipFile(aab, "w") as z:
            z.writestr("base/manifest/AndroidManifest.xml", b"proto")
            z.writestr("base/lib/arm64-v8a/libgame.so", elf64(align))
            z.writestr("base/lib/armeabi-v7a/libgame.so", b"\x7fELF\x01\x01" + b"\x00" * 60)
        return aab

    def rows(self, *argv):
        out = subprocess.run([sys.executable, str(PLAY / "aab_check.py"), "--json", *argv],
                             capture_output=True, text=True, env=self.env)
        return out.returncode, {r["id"]: r for r in json.loads(out.stdout)["checks"]}

    def setUp(self):
        super().setUp()
        bin_dir = self.tmp / "bin"
        bin_dir.mkdir()
        write_exec(bin_dir / "bundletool", """#!/bin/sh
case "$1" in
  validate) exit 0 ;;
  dump) cat <<'XML'
<manifest xmlns:android="http://schemas.android.com/apk/res/android" package="com.example.app" android:versionCode="14" android:versionName="1.0.1">
  <uses-sdk android:minSdkVersion="24" android:targetSdkVersion="34"/>
  <uses-permission android:name="android.permission.INTERNET"/>
  <application/>
</manifest>
XML
;;
esac
""")
        self.env = dict(os.environ, PATH=f"{bin_dir}{os.pathsep}{os.environ['PATH']}")

    def test_unaligned_native_library_and_low_target_fail(self):
        code, rows = self.rows(str(self.make_aab(4096)), "--expected-package", "com.example.app", "--min-target-sdk", "35")
        self.assertEqual(code, 1)
        self.assertEqual(rows["aab:structure"]["status"], "PASS")
        self.assertEqual(rows["aab:manifest"]["status"], "PASS")
        self.assertEqual(rows["aab:target-sdk"]["status"], "FAIL")
        self.assertEqual(rows["aab:16kb"]["status"], "FAIL")
        if shutil.which("keytool"):
            self.assertEqual(rows["aab:signer"]["status"], "FAIL")

    def test_wrong_package_fails_and_aligned_library_passes(self):
        code, rows = self.rows(str(self.make_aab(16384)), "--expected-package", "com.other")
        self.assertEqual(rows["aab:manifest"]["status"], "FAIL")
        self.assertEqual(rows["aab:16kb"]["status"], "PASS")

    @unittest.skipUnless(shutil.which("keytool") and shutil.which("jarsigner"), "needs a JDK")
    def test_signed_bundle_matches_expected_fingerprint_and_records_state(self):
        aab = self.make_aab(16384)
        ks = self.tmp / "upload.jks"
        subprocess.run(["keytool", "-genkeypair", "-keystore", str(ks), "-storepass", "secret1",
                        "-keypass", "secret1", "-alias", "upload", "-keyalg", "RSA", "-keysize", "2048",
                        "-dname", "CN=Test", "-validity", "2"], check=True, capture_output=True)
        subprocess.run(["jarsigner", "-keystore", str(ks), "-storepass", "secret1", str(aab), "upload"],
                       check=True, capture_output=True)
        listing = subprocess.run(["keytool", "-list", "-v", "-keystore", str(ks), "-storepass", "secret1"],
                                 capture_output=True, text=True).stdout
        fp = listing.split("SHA256:")[1].split()[0]
        state = self.tmp / "state.json"
        code, rows = self.rows(str(aab), "--expected-sha256", fp.lower(), "--state", str(state))
        self.assertEqual(code, 0, rows)
        self.assertEqual(rows["aab:signer"]["status"], "PASS")
        self.assertEqual(rows["aab:jarsigner"]["status"], "PASS")
        data = release_state.load(state)
        self.assertEqual(data["package"], "com.example.app")
        self.assertEqual(data["build"]["versionCode"], 14)
        self.assertEqual(release_state.gate(data, ["aab:signer", "aab:16kb"]), [])

        again = subprocess.run([sys.executable, str(PLAY / "aab_check.py"), str(aab), "--state", str(state)],
                               capture_output=True, text=True, env=self.env)
        self.assertEqual(again.returncode, 0)
        self.assertIn("already passed", again.stdout)
        forced = subprocess.run([sys.executable, str(PLAY / "aab_check.py"), str(aab), "--state", str(state), "--force"],
                                capture_output=True, text=True, env=self.env)
        self.assertIn("aab:signer", forced.stdout)


class AssetsCheckTest(Temp):
    def good_pack(self):
        gp = self.tmp / "Google-Play"
        png(gp / "Shared/App-Icon.png", 512, 512, alpha=True)
        loc = gp / "tr-TR"
        png(loc / "Feature-Graphic.png", 1024, 500)
        copy = loc / "Listing-Copy"
        copy.mkdir(parents=True)
        (copy / "App-Name.txt").write_text("Kedi Bulmacası", encoding="utf-8")
        (copy / "Short-Description.txt").write_text("Kedileri yerleştir, bulmacayı çöz.", encoding="utf-8")
        (copy / "Full-Description.txt").write_text("Uzun açıklama.", encoding="utf-8")
        for group, size, count in (("phone", (1080, 1920), 2), ("tablet-10in", (1920, 1080), 4)):
            for n in range(1, count + 1):
                png(loc / f"Screenshots/{group}/{n:02d}.png", *size)
                alt = loc / f"Screenshot-Alt-Text/{group}/{n:02d}-Alt-Text.txt"
                alt.parent.mkdir(parents=True, exist_ok=True)
                alt.write_text("Bir kedi bulmacası", encoding="utf-8")
        (self.tmp / "START-HERE.md").write_text("build 14")
        return loc

    def run_check(self):
        out = subprocess.run([sys.executable, str(ASSETS / "assets_check.py"), "--json", str(self.tmp)],
                             capture_output=True, text=True)
        return out.returncode, json.loads(out.stdout)

    def test_good_pack_passes(self):
        self.good_pack()
        code, result = self.run_check()
        self.assertEqual(code, 0, result)
        self.assertEqual(result["warn"], 0, result)
        self.assertEqual(result["screenshots"]["Google-Play/tr-TR/phone"], 2)

    def test_problems_are_reported(self):
        loc = self.good_pack()
        png(loc / "Screenshots/phone/02.png", 1080, 1920, alpha=True)
        png(loc / "Screenshots/phone/04.png", 1080, 3000)
        png(loc / "Feature-Graphic.png", 1024, 512)
        (loc / "Screenshots/phone/notes.txt").write_text("x")
        (loc / "Listing-Copy/App-Name.txt").write_text("x" * 31, encoding="utf-8")
        code, result = self.run_check()
        messages = " | ".join(r["message"] for r in result["problems"] if r["status"] == "FAIL")
        self.assertEqual(code, 1)
        for expected in ("alpha", "aspect ratio", "1024x500", "image-only", "gaps", "App-Name.txt"):
            self.assertIn(expected, messages)


class QaRunTest(Temp):
    FAKE_ADB = r"""#!/usr/bin/env bash
log="$FAKE_LOG"; echo "$*" >>"$log"
[[ "$1" == devices ]] && { printf 'List of devices attached\nemulator-5554\tdevice\n'; exit 0; }
shift 2
case "$1 $2" in
  "shell getprop") case "$3" in ro.product.model) echo "Pixel Tablet";; ro.build.version.sdk) echo 35;; *) echo;; esac ;;
  "shell wm") [[ "$3" == size ]] && echo "Physical size: 2560x1600" || echo "Physical density: 320" ;;
  "shell pm") echo "package:/data/app/base.apk" ;;
  "shell dumpsys") echo "versionCode=14 minSdk=24 targetSdk=35"; echo "versionName=1.0.1" ;;
  "shell pidof") [[ -n "$FAKE_DEAD" ]] && exit 1; echo 4242 ;;
  "shell cmd") [[ "$4" == get-app-locales ]] && echo "Locales for com.example for user 0 are []"; exit 0 ;;
  "exec-out screencap") printf 'PNG' ;;
  "install -r") echo Success ;;
  *) exit 0 ;;
esac
"""

    def run_qa(self, *extra, dead=False):
        bin_dir = self.tmp / "bin"
        bin_dir.mkdir(exist_ok=True)
        write_exec(bin_dir / "adb", self.FAKE_ADB)
        env = dict(os.environ, PATH=f"{bin_dir}{os.pathsep}{os.environ['PATH']}", FAKE_LOG=str(self.tmp / "adb.log"))
        if dead:
            env["FAKE_DEAD"] = "1"
        return subprocess.run(["bash", str(PLAY / "qa_run.sh"), "--package", "com.example", "--wait", "0",
                               "--out", str(self.tmp / "qa"), *extra], capture_output=True, text=True, env=env)

    def test_tablet_locales_and_state(self):
        state = self.tmp / "state.json"
        release_state.main(["--state", str(state), "init", "--package", "com.example", "--version-code", "14"])
        out = self.run_qa("--locales", "tr-TR,ar", "--state", str(state))
        self.assertEqual(out.returncode, 0, out.stdout + out.stderr)
        self.assertIn("tablet sw800dp", out.stdout)
        self.assertIn("set-app-locales com.example --locales ar", (self.tmp / "adb.log").read_text())
        data = release_state.load(state)
        self.assertEqual(sorted(c["locale"] for c in data["checks"]), ["", "ar", "tr-TR"])
        self.assertEqual(release_state.gate(data, ["qa:launch"]), [])

    def test_second_run_skips_passed_locales(self):
        state = self.tmp / "state.json"
        release_state.main(["--state", str(state), "init", "--package", "com.example", "--version-code", "14"])
        self.run_qa("--locales", "tr-TR", "--state", str(state))
        out = self.run_qa("--locales", "tr-TR,ar", "--state", str(state))
        self.assertEqual(out.returncode, 0, out.stdout + out.stderr)
        self.assertIn("SKIP qa:launch tr-TR", out.stdout)
        self.assertIn("PASS qa:launch ar", out.stdout)
        shots = sorted(p.name for p in (self.tmp / "qa").glob("*.png"))
        self.assertEqual(len(shots), 3)
        forced = self.run_qa("--locales", "tr-TR", "--state", str(state), "--force")
        self.assertIn("PASS qa:launch tr-TR", forced.stdout)
        self.assertEqual(len(list((self.tmp / "qa").glob("*.png"))), 3)

    def test_dead_process_fails(self):
        out = self.run_qa(dead=True)
        self.assertEqual(out.returncode, 1)
        self.assertIn("process not running", out.stdout)


class PreflightTest(Temp):
    def test_finds_existing_release_work(self):
        (self.tmp / "settings.gradle").write_text("")
        app = self.tmp / "app"
        (app / "build/outputs/bundle/release").mkdir(parents=True)
        (app / "build/outputs/bundle/release/app-release.aab").write_bytes(b"aab")
        (app / "build/intermediates/x").mkdir(parents=True)
        (app / "build/intermediates/x/junk.aab").write_bytes(b"no")
        (app / "build.gradle").write_text('plugins { id "com.android.application" }\n'
                                          'dependencies { implementation "com.revenuecat.purchases:purchases:8.0.0" }')
        (self.tmp / "fastlane/metadata/android/en-US").mkdir(parents=True)
        (self.tmp / "fastlane/Fastfile").write_text("lane :beta do end")
        (self.tmp / "node_modules/x/fastlane/metadata/android/de-DE").mkdir(parents=True)
        release_state.main(["--state", str(self.tmp / ".release/state.json"), "init", "--version-code", "5"])
        out = subprocess.run([sys.executable, str(PLAY / "preflight.py"), str(self.tmp), "--json", "--no-devices"],
                             capture_output=True, text=True)
        items = json.loads(out.stdout)["existing"]
        kinds = {(i["kind"], Path(i["path"]).name) for i in items}
        self.assertIn(("ledger", "state.json"), kinds)
        self.assertIn(("artifact", "app-release.aab"), kinds)
        self.assertIn(("play-metadata", "en-US"), kinds)
        self.assertIn(("fastlane", "Fastfile"), kinds)
        self.assertIn(("billing-sdk", self.tmp.name), kinds)
        self.assertNotIn(("artifact", "junk.aab"), kinds)
        self.assertNotIn(("play-metadata", "de-DE"), kinds)

    def test_reads_gradle_kts_identity_and_flavors(self):
        app = self.tmp / "app"
        app.mkdir()
        (self.tmp / "settings.gradle.kts").write_text('include(":app")')
        (app / "build.gradle.kts").write_text("""
plugins { id("com.android.application") }
android {
    namespace = "com.example.app"
    defaultConfig {
        applicationId = "com.example.app"
        minSdk = 24
        targetSdk = 35
        versionCode = 14
        versionName = "1.0.1"
    }
    flavorDimensions += "tier"
    productFlavors {
        create("free") { dimension = "tier" }
        create("pro") { dimension = "tier" }
    }
    buildTypes { release { signingConfig = signingConfigs.getByName("release") } }
}
""")
        out = subprocess.run([sys.executable, str(PLAY / "preflight.py"), str(self.tmp), "--json", "--no-devices"],
                             capture_output=True, text=True)
        result = json.loads(out.stdout)
        found = result["apps"][0]
        self.assertEqual(result["type"], ["gradle"])
        self.assertEqual(found["applicationId"], "com.example.app")
        self.assertEqual(found["versionCode"], "14")
        self.assertEqual(found["targetSdk"], "35")
        self.assertEqual(found["flavors"], ["free", "pro"])
        self.assertTrue(found["releaseSigning"])


class IosReleaseTest(Temp):
    def run_cli(self, *args):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = ios_release.main(["--state", str(self.tmp / "ios.json"), *args])
        return code, out.getvalue()

    def start(self, version="1.0.0", build="1"):
        return self.run_cli("start", "--bundle-id", "com.example.app", "--version", version, "--build", build)

    def state(self, step):
        return ios_release.state_of(ios_release.load(self.tmp / "ios.json"), step)[0]

    def test_plan_names_the_next_step_and_what_the_user_does(self):
        self.assertIn("NEXT audit:project", self.start()[1])
        self.run_cli("record", "audit:project", "done")
        plan = self.run_cli("plan")[1]
        self.assertIn("NEXT audit:store", plan)
        self.assertRegex(plan, r"audit:agreements .*<- you")

    def test_new_build_and_version_reopen_only_what_depends_on_them(self):
        self.start()
        for step in ("draft:price-countries", "store:copy", "build:upload"):
            self.run_cli("record", step, "done")
        self.start(build="2")
        self.assertEqual([self.state(s) for s in ("draft:price-countries", "store:copy", "build:upload")],
                         ["done", "done", "reopened"])
        self.start(version="1.1.0", build="3")
        self.assertEqual([self.state(s) for s in ("draft:price-countries", "store:copy")], ["done", "reopened"])

    def test_free_app_closes_purchase_steps(self):
        self.start()
        self.run_cli("record", "purchase:model", "not_applicable", "--note", "free, sells nothing")
        for step in ("purchase:revenuecat", "purchase:restore", "app:purchase-code", "draft:purchase"):
            self.assertEqual(self.state(step), "not_applicable")
        self.assertEqual(self.state("app:privacy-policy"), "open")

    def test_waiting_step_does_not_block_the_next_one(self):
        self.start()
        for step in ("audit:project", "audit:store", "audit:app-record"):
            self.run_cli("record", step, "done")
        self.run_cli("record", "audit:agreements", "waiting", "--note", "owner signs")
        self.assertIn("NEXT purchase:model", self.run_cli("plan")[1])

    def test_refuses_missing_reason_unknown_step_and_other_app(self):
        self.start()
        for args in (("record", "qa:simulator", "failed"), ("record", "nope", "done"),
                     ("start", "--bundle-id", "com.other", "--version", "1", "--build", "1")):
            with self.assertRaises(SystemExit):
                self.run_cli(*args)

    def test_build_number_can_wait_and_a_wrong_id_can_be_corrected(self):
        self.assertIn("build not chosen", self.run_cli("start", "--bundle-id", "com.example.app", "--version", "1.0.0")[1])
        self.run_cli("record", "audit:project", "done")
        plan = self.run_cli("start", "--bundle-id", "com.real.app", "--replace-id", "--build", "4")[1]
        self.assertIn("com.real.app 1.0.0 (4)", plan)
        self.assertEqual(self.state("audit:project"), "done")

    def ipa(self, extra=b"", devices=False, key=b"appl_" + b"a1" * 14):
        path = self.tmp / "app.ipa"
        profile = {"TeamIdentifier": ["TEAM123456"], "Entitlements": {"get-task-allow": False}}
        if devices:
            profile["ProvisionedDevices"] = ["x"]
        info = {"CFBundleIdentifier": "com.example.app", "CFBundleShortVersionString": "1.0.0", "CFBundleVersion": "1",
                "CFBundleIcons": {"CFBundlePrimaryIcon": {"CFBundleIconName": "AppIcon"}}}
        with zipfile.ZipFile(path, "w") as z:
            z.writestr("Payload/App.app/Info.plist", plistlib.dumps(info, fmt=plistlib.FMT_BINARY))
            z.writestr("Payload/App.app/embedded.mobileprovision", b"cms" + plistlib.dumps(profile) + b"sig")
            z.writestr("Payload/App.app/RevenueCat_RevenueCat.bundle/PrivacyInfo.xcprivacy", b"x")
            z.writestr("Payload/App.app/App", b"\0" + key + b"\0" + extra + b"\0")
        return path

    def failures(self, path, **expected):
        rows = ios_release.check_ipa(path, expected, True)
        return [m for s, m in rows if s == "FAIL" and "code signature" not in m]

    def test_good_ipa_passes_and_engine_symbols_are_not_secrets(self):
        path = self.ipa(extra=b"sk_LocalizedLabelLongName")
        self.assertEqual(self.failures(path, **{"bundle-id": "com.example.app", "team": "TEAM123456"}), [])

    def test_bad_ipa_is_reported_without_printing_the_secret(self):
        secret = b"sk_" + b"Ab3" * 10
        found = self.failures(self.ipa(extra=secret, devices=True, key=b""), build="2")
        text = " | ".join(found)
        for part in ("build 1, expected 2", "not the App Store", "secret key inside App", "no appl_ key"):
            self.assertIn(part, text)
        self.assertNotIn(secret.decode(), text)

    def test_scan_reads_the_project_and_flags_tracked_keys(self):
        project = self.tmp / "ios/Runner.xcodeproj"
        project.mkdir(parents=True)
        (project / "project.pbxproj").write_text(
            "PRODUCT_BUNDLE_IDENTIFIER = com.example.app;\nPRODUCT_BUNDLE_IDENTIFIER = com.example.app.RunnerTests;\n"
            'DEVELOPMENT_TEAM = TEAM123456;\nTARGETED_DEVICE_FAMILY = "1,2";\n')
        (self.tmp / "pubspec.yaml").write_text("version: 1.2.0+7\ndependencies:\n  purchases_flutter: ^9.0.0\n")
        (self.tmp / "AuthKey_X.p8").write_text("x")
        subprocess.run(["git", "init", "-q"], cwd=self.tmp, check=True)
        subprocess.run(["git", "add", "."], cwd=self.tmp, check=True)
        text = "\n".join(f"{k} {v}" for k, v in ios_release.scan(self.tmp))
        for part in ("Flutter", "bundle=com.example.app team=TEAM123456", "version 1.2.0+7", "RevenueCat", "AuthKey_X.p8",
                     "placeholder bundle ID", "no git remote"):
            self.assertIn(part, text)


def have_pillow():
    return importlib.util.find_spec("PIL") is not None


class ShotPlanTest(Temp):
    def plan(self, **changes):
        slides = []
        for n, (kind, layout, head, emphasis) in enumerate((
                ("gameplay", "hero", "Brain puzzles\nfor every break", "puzzles"),
                ("gameplay", "caption-top", "Logic puzzles\nthat light up", "light"),
                ("gameplay", "caption-bottom", "Plan the\nperfect route", "route")), 1):
            png(self.tmp / f"captures/{n}.png", 1080, 2160)
            slides.append({"id": f"s{n}", "kind": kind, "layout": layout, "capture": f"captures/{n}.png",
                           "headline": {"en-US": head}, "emphasis": {"en-US": emphasis},
                           "alt": {"en-US": f"Puzzle screen {n}"}})
        (self.tmp / "listing/en-US").mkdir(parents=True)
        for name, text in (("App-Name.txt", "Mind Mix"), ("Short-Description.txt", "Eight puzzle games."),
                           ("Full-Description.txt", "Puzzles for a short break.")):
            (self.tmp / "listing/en-US" / name).write_text(text, encoding="utf-8")
        plan = {"app": "Mind Mix", "category": "game", "locales": ["en-US"],
                "keywords": {"en-US": ["brain puzzles", "logic"]},
                "stores": {"google-play": ["phone"], "app-store": ["iphone-6.9"]},
                "listing_copy": {"google-play": "listing/{locale}"},
                "feature_graphic": {"headline": {"en-US": "Eight puzzle games"}, "emphasis": {"en-US": "puzzle"}},
                "slides": slides}
        plan.update(changes)
        path = self.tmp / "screenshot-plan.json"
        path.write_text(json.dumps(plan), encoding="utf-8")
        return path, plan

    def run_plan(self, path):
        out = subprocess.run([sys.executable, str(ASSETS / "shot_plan.py"), "--json", str(path)],
                             capture_output=True, text=True)
        return out.returncode, json.loads(out.stdout)

    def test_good_plan_passes_and_reports_keywords(self):
        path, _ = self.plan()
        code, result = self.run_plan(path)
        self.assertEqual(code, 0, result)
        rows = {r["path"]: r for r in result["problems"]}
        self.assertIn("brain puzzles (01)", rows["keywords en-US"]["message"])

    def test_store_rules_and_story_problems_fail(self):
        path, plan = self.plan()
        plan["slides"][0].update(kind="login", headline={"en-US": "Best puzzle app.\nDownload now"})
        plan["slides"][1]["alt"] = {"en-US": "x" * 141}
        plan["slides"][2]["capture"] = "captures/missing.png"
        plan["slides"][2]["emphasis"] = {"en-US": "stars"}
        path.write_text(json.dumps(plan), encoding="utf-8")
        code, result = self.run_plan(path)
        messages = " | ".join(r["message"] for r in result["problems"] if r["status"] == "FAIL")
        self.assertEqual(code, 1)
        for expected in ("slot 1 shows a login", "ranking or novelty claim", "call to action",
                         "alt text 141/140", "capture not found", "emphasis 'stars'"):
            self.assertIn(expected, messages)

    def test_missing_caption_keywords_and_repeated_layout_warn(self):
        path, plan = self.plan(keywords={"en-US": ["sudoku"]})
        plan["slides"][1]["layout"] = "hero"
        path.write_text(json.dumps(plan), encoding="utf-8")
        code, result = self.run_plan(path)
        warns = " | ".join(r["message"] for r in result["problems"] if r["status"] == "WARN")
        self.assertEqual(code, 0)
        self.assertIn("none of the target keywords", warns)
        self.assertIn("same layout", warns)

    def test_example_plan_only_lacks_captures(self):
        example = ASSETS.parent / "references/screenshot-plan.example.json"
        code, result = self.run_plan(example)
        fails = {r["message"].split(":")[0] for r in result["problems"] if r["status"] == "FAIL"}
        self.assertEqual(code, 1)
        self.assertEqual(fails, {"capture not found", "art not found"}, result)

    @unittest.skipUnless(have_pillow(), "Pillow not installed")
    def test_render_builds_a_pack_that_passes_assets_check(self):
        path, _ = self.plan(stores={"google-play": ["phone"]})
        pack = self.tmp / "pack"
        out = subprocess.run([sys.executable, str(ASSETS / "render_shots.py"), str(path), "--out", str(pack)],
                             capture_output=True, text=True)
        self.assertEqual(out.returncode, 0, out.stdout + out.stderr)
        self.assertIn("caption covers", out.stdout)
        loc = pack / "Google-Play/en-US"
        self.assertEqual(sorted(p.name for p in (loc / "Screenshots/phone").iterdir()), ["01.png", "02.png", "03.png"])
        self.assertTrue((loc / "Feature-Graphic.png").exists())
        self.assertTrue((pack / "Review/google-play-en-US-phone.png").exists())
        check = subprocess.run([sys.executable, str(ASSETS / "assets_check.py"), "--json", str(pack)],
                               capture_output=True, text=True)
        self.assertEqual(check.returncode, 0, check.stdout)

    @unittest.skipUnless(have_pillow(), "Pillow not installed")
    def test_render_refuses_a_failing_plan(self):
        path, plan = self.plan()
        plan["slides"][0]["headline"] = {"en-US": "Top puzzles"}
        path.write_text(json.dumps(plan), encoding="utf-8")
        out = subprocess.run([sys.executable, str(ASSETS / "render_shots.py"), str(path), "--out",
                              str(self.tmp / "pack")], capture_output=True, text=True)
        self.assertEqual(out.returncode, 1)
        self.assertFalse((self.tmp / "pack").exists())


class StoreCaptureTest(Temp):
    FAKE_ADB = r"""#!/usr/bin/env bash
echo "$*" >>"$FAKE_LOG"
[[ "$1" == devices ]] && { printf 'List of devices attached\nemulator-5556\tdevice\n'; exit 0; }
shift 2
case "$1 $2" in
  "shell wm") [[ "$3" == size ]] && echo "Physical size: 2560x1600" || echo "Physical density: 320" ;;
  "exec-out screencap") printf '\x89PNG\r\n\x1a\n' ;;
  *) exit 0 ;;
esac
"""

    def run_capture(self, *args):
        bin_dir = self.tmp / "bin"
        bin_dir.mkdir(exist_ok=True)
        write_exec(bin_dir / "adb", self.FAKE_ADB)
        env = dict(os.environ, PATH=f"{bin_dir}{os.pathsep}{os.environ['PATH']}", FAKE_LOG=str(self.tmp / "adb.log"))
        return subprocess.run(["bash", str(ASSETS / "store_capture.sh"), "--out", str(self.tmp / "caps"), *args],
                              capture_output=True, text=True, env=env)

    def test_demo_mode_and_tablet_capture(self):
        out = self.run_capture("--demo", "on", "--name", "01-journey")
        self.assertEqual(out.returncode, 0, out.stdout + out.stderr)
        log = (self.tmp / "adb.log").read_text()
        self.assertIn("command clock -e hhmm 1200", log)
        self.assertIn("command notifications -e visible false", log)
        self.assertTrue((self.tmp / "caps/tablet/01-journey.png").exists())
        off = self.run_capture("--demo", "off")
        self.assertIn("command exit", (self.tmp / "adb.log").read_text())
        self.assertIn("restored", off.stdout)

    def test_rejects_unsafe_names(self):
        out = self.run_capture("--name", "../x")
        self.assertEqual(out.returncode, 2)


if __name__ == "__main__":
    unittest.main()
