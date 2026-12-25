# Mobile Release Skills

Build and verify Android and iOS releases with Codex or Claude Code. These [Agent Skills](https://agentskills.io/specification) cover Google Play launches and updates, iOS builds, TestFlight and App Store submission, and Rankwell-assisted store listings.

## Release workflow

Use `google-play-release` for Android and Google Play. Use `ios-app-store-release` for a whole App Store release, from RevenueCat to App Review. Use `ios-testflight-release` for an iOS build, a direct iPhone or iPad install, or TestFlight only. For a cross-platform project, the requested destination determines which flow to use.

### Google Play

```mermaid
flowchart TD
    Phone["Run Android phone emulator QA"] --> Tablet["Repeat QA on an Android tablet"]
    Tablet --> QA{"Onboarding, home, languages, and icon pass?"}
    QA -->|No| Fix["Record issues, fix, and rerun affected checks"]
    Fix --> QA
    QA -->|Yes| IAP["Check the release for in-app purchases"]
    IAP --> Play["Find or create the Play Console app record"]
    Play --> Sales{"Does this build sell in-app purchases?"}
    Sales -->|Yes| Billing["Configure Play Billing and RevenueCat if used"]
    Billing --> Test["Verify price, test checkout, and access on the Play build"]
    Test -->|Pass| Copy["Research and check listing copy with Rankwell"]
    Test -->|Blocked| Diagnose["Diagnose the failure and rerun purchase checks"]
    Diagnose --> Test
    Sales -->|No| Copy
    Copy --> Assets["Plan, capture, render, and check store screenshots"]
    Assets --> Draft["Complete App content, testing, and the release draft"]
    Draft --> Release["Submit or publish as authorized"]
    Release --> Status["Verify Play status and delivered build"]
```

Device QA checks the installed app. It covers fresh onboarding, the home screen and primary flow, actual UI languages and fallback, tablet layout, and the launcher icon. A screenshot can document a bug during QA. Store screenshot production begins once device QA and any applicable purchase verification pass.

### iOS and TestFlight

Verify the iOS target, tests, simulator app, and Home Screen icon. For a device install, use the selected Apple Developer team and verify signing, provisioning, and launch. For TestFlight, match the team and bundle ID in App Store Connect, choose the next build number, verify the icon in the signed distribution package, then confirm processing and tester access in the requested scope.

| Skill | What it covers |
| --- | --- |
| [`google-play-release`](skills/google-play-release/SKILL.md) | Runs the release in order, from device QA and billing decisions through Play registration, signed bundle checks, reviewer access, testing, and rollout. |
| [`ios-testflight-release`](skills/ios-testflight-release/SKILL.md) | Verifies iOS builds, app icons, and signing, installs on registered devices, and uploads and verifies TestFlight builds. |
| [`ios-app-store-release`](skills/ios-app-store-release/SKILL.md) | Lists what an App Store release still needs, then works through RevenueCat, TestFlight, the App Store Connect draft and App Review in your signed-in Chrome. |
| [`revenuecat-android`](skills/revenuecat-android/SKILL.md) | Connects Play to RevenueCat, maps products to entitlements, and verifies checkout and restore on the Play candidate. Use when the app uses RevenueCat. |
| [`rankwell-store-listing`](skills/rankwell-store-listing/SKILL.md) | Researches and checks titles, descriptions, App Store keywords, and Play tag recommendations by locale. |
| [`localized-store-assets`](skills/localized-store-assets/SKILL.md) | Plans an ASO screenshot story, captures verified screens, renders store-sized screenshots and the feature graphic, localizes copy and artwork, and checks the upload pack. Also supports App Store assets when requested. |

## Scripts and release state

Repeatable checks run as small scripts with one-line `PASS`/`FAIL`/`WARN`/`SKIP` output, so the agent reads results instead of rebuilding commands each run. They use Python 3 and the standard library, plus `adb`, `bundletool`, a JDK, or Pillow where a step needs them. A missing tool is reported as `SKIP`, never as a pass.

| Script | Checks |
| --- | --- |
| [`preflight.py`](skills/google-play-release/scripts/preflight.py) | Project type, application ID, versions, flavors, signing files, missing tools, and connected phones and tablets |
| [`aab_check.py`](skills/google-play-release/scripts/aab_check.py) | Bundle validity, manifest identity, target SDK, upload certificate, `jarsigner`, and 16 KB native alignment |
| [`qa_run.sh`](skills/google-play-release/scripts/qa_run.sh) | Install, launch, screenshots, and crash check on one device, per app locale |
| [`release_state.py`](skills/google-play-release/scripts/release_state.py) | A `.release/state.json` ledger tied to the build hash, with stale detection and a `gate` command for checkpoints |
| [`ios_release.py`](skills/ios-app-store-release/scripts/ios_release.py) | iOS project scan, pending list and progress for an App Store release, and signed IPA checks |
| [`store_capture.sh`](skills/localized-store-assets/scripts/store_capture.sh) | Demo-mode status bar and fixed-name captures per device group |
| [`shot_plan.py`](skills/localized-store-assets/scripts/shot_plan.py) | Screenshot plan: slot 1, layout rhythm, gameplay count, store wording rules, alt text, App Store caption keywords, and capture size |
| [`render_shots.py`](skills/localized-store-assets/scripts/render_shots.py) | Store-sized screenshots, feature graphic, alt text, Play's 20% caption limit, and thumbnail review sheets (needs Pillow) |
| [`assets_check.py`](skills/localized-store-assets/scripts/assets_check.py) | Store pack images, numbering, alt text, and listing copy limits for every locale |

Each Google Play release session starts with `preflight.py`, which lists release work already in the project (ledger, built bundles, fastlane or Gradle Play Publisher metadata, store packs, billing SDKs), and `release_state.py next`, which skips finished stages and names the first open one. The scripts skip checks that already passed on the same build. Every skipped or blocked check needs a recorded reason. `release_state.py clean` removes results and captures from earlier builds. See [scripts and state](skills/google-play-release/references/scripts-and-state.md). Run the offline tests with `python3 -m unittest discover tests`.

## Install

Run these commands from your app repository with a version of GitHub CLI that includes `gh skill install`. They install from the current `main` branch. To try a skill from a pull request, pin its commit SHA in place of `main`.

**Codex**

```sh
for skill in google-play-release ios-testflight-release ios-app-store-release rankwell-store-listing localized-store-assets revenuecat-android; do
  gh skill install NerdFaisal404/mobile-release-skills "$skill" --pin main --agent codex --scope project || break
done
```

**Claude Code**

```sh
for skill in google-play-release ios-testflight-release ios-app-store-release rankwell-store-listing localized-store-assets revenuecat-android; do
  gh skill install NerdFaisal404/mobile-release-skills "$skill" --pin main --agent claude-code --scope project || break
done
```

For manual installation, clone this repository and copy each complete folder from `skills/` into your app’s `.agents/skills/` for Codex or `.claude/skills/` for Claude Code. Keep the supporting files beside each `SKILL.md`. For installation across projects, use `--scope user` with GitHub CLI. [GitHub CLI install reference](https://cli.github.com/manual/gh_skill_install) · [Codex skills](https://developers.openai.com/codex/skills) · [Claude Code skills](https://code.claude.com/docs/en/skills)

## Prepare a store listing with Rankwell

Set up Rankwell once for the agent you use. In Codex, use the upstream CLI installation with [uv](https://docs.astral.sh/uv/).

```sh
uv tool install 'git+https://github.com/AkashShahriar55/rankwell@v0.2.3'
codex mcp add rankwell -- rankwell mcp
codex mcp list
```

In Claude Code, install the Rankwell plugin. Start a new session after setup. Public iOS keyword research works without store credentials. Register the app in Rankwell to use its listing checks, and configure the corresponding store account to read private listings or apply changes. If Rankwell is unavailable, the skill can still draft and check copy from verified app facts and supplied listing data. [Rankwell setup](https://github.com/AkashShahriar55/rankwell#quick-start)

Invoke `$rankwell-store-listing` in Codex or `/rankwell-store-listing` in Claude Code from the app repository. Listing-only work can start from an existing build and its verified features.

1. Identify the build, store, listing, countries, and languages.
2. Research and draft the requested copy. Use Rankwell's keyword data and copy checks for the App Store. Use Rankwell's copy checks and Play Console's tag choices for Google Play. Verify each field's limits and review the proposed changes.
3. Hand the approved copy to `localized-store-assets` when screenshots or upload packs are needed. Apply store changes only within the authorized scope, then reopen the listing to verify what was saved.

> Prepare a draft Google Play listing for this release in English (U.S.). Use Rankwell for the title and descriptions, suggest relevant Play Console tags, and mark anything you cannot verify. Give me the exact text and field counts for review.

## Make ASO-ready store screenshots

Invoke `$localized-store-assets` in Codex or `/localized-store-assets` in Claude Code after device QA. The skill captures real screens with a clean status bar and writes a `screenshot-plan.json`. Slot 1 shows the core experience, and each later slide sells one benefit in a short headline. The skill checks the plan against Play and App Store screenshot rules, then renders every device size with a thumbnail review sheet. [Screenshot story and listing flow](skills/localized-store-assets/references/screenshot-story.md)

> Make Google Play phone screenshots and a feature graphic for this build in English (U.S.). Capture the screens on the emulator, plan the story with my Rankwell keywords, and show me the review sheet before the upload pack.

### Try it on your own app

Install the skills as shown above, then install Pillow once with `python3 -m pip install pillow`. Run these commands from the app repository with the release build open on an emulator. For Codex, set `S=.agents/skills/localized-store-assets/scripts` instead.

```sh
S=.claude/skills/localized-store-assets/scripts
bash "$S/store_capture.sh" --demo on          # clean status bar
bash "$S/store_capture.sh" --name hook        # open each screen, then capture it
bash "$S/store_capture.sh" --name core-1
bash "$S/store_capture.sh" --demo off
cp .claude/skills/localized-store-assets/references/screenshot-plan.example.json screenshot-plan.json
python3 "$S/shot_plan.py" screenshot-plan.json                     # fix every FAIL
python3 "$S/render_shots.py" screenshot-plan.json --out store-pack
python3 "$S/assets_check.py" store-pack
```

Captures are saved under `.release/store-captures/phone/` or `tablet/`. In `screenshot-plan.json`, write one slide per capture with its headline, emphasis word, and alt text, and set your font, colors, and listing copy folder. Open `store-pack/Review/` to check every slide at search-result size before uploading. Leave `Review/` out of the upload. The [example plan](skills/localized-store-assets/references/screenshot-plan.example.json) has five slides for a game.

## Run a first Google Play release

Start a session in the app repository. Invoke `$google-play-release` in Codex or `/google-play-release` in Claude Code. Use the [first-release prompt](examples/first-release.md) or start with this request.

> Check this app for its first Google Play release. Run it on an Android phone emulator and a tablet first. Verify onboarding, home, the primary flow, supported UI languages, and the launcher icon. Identify whether this build has in-app purchases. Work locally and tell me what still needs Play Console access.

For a Console run, give the agent the target developer account, track, markets, and the actions you authorize. For an update, include the existing package and signing context. The handoff shows the build, device and locale coverage, billing results, artifact paths, any blockers, and the observed Play status.

## Build for TestFlight

Start a session in the iOS app repository. Mention TestFlight or invoke `$ios-testflight-release` in Codex or `/ios-testflight-release` in Claude Code.

> Build this iOS app, verify the Home Screen icon on an iPhone simulator, and upload the next TestFlight build. Use the Apple Developer team that owns the existing App Store Connect record and distribute to the existing internal testing group. Confirm processing and show me the build link and icon.

For a local run, request an iOS readiness check or a direct install on a registered iPhone. The [Xcode and TestFlight reference](skills/ios-testflight-release/references/xcode-and-testflight.md) covers both routes.

## Start an iOS App Store release

Open Chrome, sign in to App Store Connect and RevenueCat, and start a session in the app repository. Claude Code needs its Chrome connection (`claude --chrome`). Then say:

> Start iOS release

The agent checks the project and both accounts, and shows what is finished, what it will do, and what only you can do. It then works through the list and remembers progress in `.release/ios-state.json`, so the same words resume the release in a later session.

```mermaid
flowchart TD
    Start["Start iOS release"] --> List["Show the pending list"]
    List --> Cat["Product and RevenueCat"]
    Cat --> Code["App code and privacy policy"]
    Code --> Sim["Simulator checks"]
    Sim --> TF["TestFlight build, purchase and Restore"]
    TF --> Assets["Listing copy and screenshots"]
    Assets --> Draft["App Store Connect draft"]
    Draft --> Yes{"You approve the summary?"}
    Yes -->|Yes| Review["Submit to App Review"]
    Yes -->|Change something| Draft
```

You type passwords and codes, decide agreements and the encryption answer, make the TestFlight purchase, and approve publishing the privacy answers, submitting and releasing. Add details to the first message when you know them:

> Start iOS release. Pro is a one-time purchase at $4.99. Leave out France and mainland China.

## Example from a Google Play release

These listing assets were prepared for **Purrwheel Express**. The phone and tablet captures show the app’s English UI. The store headlines appear in English (U.S.), Turkish, and Modern Standard Arabic.

| Phone | Tablets |
| :---: | :---: |
| <a href="examples/screenshots/purrwheel-phone-en-us.png"><img src="examples/screenshots/purrwheel-phone-en-us.png" width="192" alt="Purrwheel Express phone screenshot showing the first cat puzzle and its rotating seats"></a><br>English (U.S.) · Phone | <a href="examples/screenshots/purrwheel-tablet-7in-tr.png"><img src="examples/screenshots/purrwheel-tablet-7in-tr.png" width="300" alt="Turkish Google Play artwork showing a completed cat puzzle on a 7-inch tablet"></a><br>Turkish · 7-inch tablet<br><a href="examples/screenshots/purrwheel-tablet-10in-ar.png"><img src="examples/screenshots/purrwheel-tablet-10in-ar.png" width="300" alt="Arabic Google Play artwork showing the daily cat puzzle on a 10-inch tablet"></a><br>Arabic · 10-inch tablet |

The recorded handoff distinguished checkout on an earlier internal build from restore on the Play-installed candidate, 1.0.1 (4). The candidate also passed the no-charge reviewer demo check. An invalid credential was rejected, a valid one opened a paid Mirror Lake puzzle, and ending the demo returned to regular play. [Play Billing testing](https://developer.android.com/google/play/billing/test) · [Google Play reviewer access](https://support.google.com/googleplay/android-developer/answer/15748846)

Build 4 reached **In review** after the older closed-test draft was discarded, with automated checks still running and managed publishing off. See the [first-release examples](examples/first-release.md#example-handoffs) for how the current skill reports a blocked device check and an incomplete purchase check. [Review and publishing](https://support.google.com/googleplay/android-developer/answer/9859654)

## License

The skills and supporting code use the [MIT license](LICENSE). The Purrwheel Express artwork remains the app publisher’s property.
