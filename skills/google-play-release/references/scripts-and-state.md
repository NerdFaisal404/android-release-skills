# Scripts and release state

Run scripts from the app repository with paths to this skill's `scripts/` folder. Each prints one short line per check (`PASS`, `FAIL`, `WARN`, `SKIP`, `INFO`) and exits 1 on a failure. Read the lines instead of rebuilding the commands by hand. A `SKIP` means a check did not run, not a pass.

| Script | Use it for | Writes to the ledger |
| --- | --- | --- |
| `preflight.py [project] [--json]` | Project type, static application ID, versions, flavors, signing files, missing tools, and connected devices with phone or tablet class. Static values are hints until `aab_check.py` reads the bundle. | No |
| `aab_check.py <aab> [--bundletool jar] [--expected-package] [--expected-version-code] [--expected-sha256] [--min-target-sdk] [--state]` | Bundle structure, `bundletool validate`, manifest identity, SDK levels, debuggable flag, permissions, signer fingerprint, `jarsigner`, and 16 KB LOAD alignment of 64-bit native libraries. | Sets the build from the bundle hash, then records each check |
| `qa_run.sh --package <id> [--serial] [--apk] [--fresh] [--locales a,b] [--out] [--wait] [--state] [--force]` | Install, launch, first-screen capture, process and crash-buffer check, once per app locale (API 33+). Use `--fresh` only with the operator's consent because it erases app data. | Records `qa:launch` per device and locale |
| `release_state.py init / record / show / has / next / gate / clean` | The ledger itself. | Yes |

## Skip work that is already done

- `preflight.py` lists existing release work under `exists`, with what to do with it: the ledger, recent bundles in `build/outputs`, fastlane and Gradle Play Publisher metadata, store packs, privacy policy files, and billing SDKs. It skips dependency and cache folders, and inside `build/` it reads only `outputs/`.
- `release_state.py next` prints done and skipped stages and the first open stage with its missing checks. Start there.
- `aab_check.py --state` exits early when the ledger's current build is the same AAB (same SHA-256) and every bundle check already passed.
- `qa_run.sh --state` skips a device and locale that already passed `qa:launch` on the installed version code.
- `--force` reruns either script.

`qa_run.sh` is a smoke test. Onboarding, home and the primary flow, tablet layout, and the launcher icon still need hands-on checks. Record those results with `release_state.py record`.

## Ledger

The default ledger is `.release/state.json` in the app repository. Ask before committing it. It holds the package, the build under test, and one entry per check, device, and locale.

```json
{
  "schema": 1,
  "package": "com.example.app",
  "build": {"versionCode": 14, "versionName": "1.0.1", "revision": 1,
            "artifacts": {"apk": {"path": "app-release.apk", "sha256": "…"}, "aab": {"path": "app-release.aab", "sha256": "…"}}},
  "checks": [
    {"id": "qa:onboarding", "status": "passed", "device": "Pixel 8 emulator API 35 phone sw411dp",
     "locale": "tr-TR", "evidence": ".release/qa/onboarding-tr.png", "note": "", "build": "…", "at": "…"}
  ]
}
```

Statuses are `passed`, `failed`, `blocked`, `not_run`, and `not_applicable`. `failed`, `blocked`, and `not_applicable` need `--note` with the reason. Each entry stores the build it ran against. A build is its version code: an APK used for device QA and the AAB with the same version code count as one build. A new version code, or a second artifact of the same kind with a different hash (a rebuild), starts a new build, and earlier entries become stale. `show` counts them, and `gate` ignores them. Rerun the affected checks yourself when signing or delivery changes the behavior without a new artifact.

```sh
python3 "$S/release_state.py" show
python3 "$S/release_state.py" record --id qa:onboarding --status passed --device "<device line from qa_run>" --locale tr-TR --evidence <capture>
python3 "$S/release_state.py" gate --require qa:launch qa:onboarding qa:home qa:locale qa:launcher-icon
```

`gate` fails when any current check is failed, blocked, or not run, or when a required ID (or ID prefix) has no passing result. Use it at the "Before store work" and "Before store capture" checkpoints.

## Stages

`next` walks these stages in order. A stage is done when each listed check (or every check under that ID prefix) passed or is `not_applicable` with a reason for the current build.

| Stage | Checks |
| --- | --- |
| device-qa | `qa:launch`, `qa:onboarding`, `qa:home`, `qa:locale`, `qa:launcher-icon` |
| purchase-model | `billing:model` (`not_applicable` with a reason for a free build skips the billing stage) |
| play-record | `play:record` |
| bundle | `aab:structure`, `aab:validate`, `aab:manifest`, `aab:signer`, `aab:jarsigner`, `aab:16kb` |
| billing | `billing:catalog`, `billing:checkout`, `billing:restore` |
| store-assets | `assets:pack`, `listing:copy` |
| release-draft | `play:delivery`, `play:draft` |
| publish | `play:status` |

Record `qa:tablet-layout` and `qa:upgrade` too when they apply. `gate --require` can demand them at a checkpoint.

## Keep the workspace clean

Results stay per build, so the history of a build remains readable. After a new build, `release_state.py clean` lists results from earlier builds and the captures under `.release/` that only those results use. `clean --yes` removes them. It never deletes files outside the ledger folder.

## Check IDs

| Area | IDs |
| --- | --- |
| Device QA | `qa:launch`, `qa:onboarding`, `qa:home`, `qa:tablet-layout`, `qa:locale`, `qa:launcher-icon`, `qa:upgrade` |
| Bundle | `aab:structure`, `aab:validate`, `aab:manifest`, `aab:target-sdk`, `aab:signer`, `aab:jarsigner`, `aab:16kb` |
| Billing | `billing:model`, `billing:catalog`, `billing:checkout`, `billing:restore`, `billing:reviewer-access` |
| Store | `play:record`, `play:delivery`, `play:pre-launch`, `assets:pack`, `listing:copy`, `play:draft`, `play:status` |

Use the same device text for one device across checks, such as the `INFO device` line that `qa_run.sh` prints, so that results group cleanly in the handoff.
