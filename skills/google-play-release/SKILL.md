---
name: google-play-release
description: Run Android release QA on a phone emulator and tablet, verify billing when present, and prepare or submit an authorized Google Play release. Use for first launches, updates, and release readiness reviews.
license: MIT
---

# Google Play Release

Run the applicable steps in order. Separate local preparation, creating or editing store records, distributing to testers, sending for review, and publishing. Use the user's authorized scope for each external action. If blocked, report the failed or unrun check and continue work that does not depend on it.

## Scripts and state

Use the scripts in `scripts/` for checks they cover and read their one-line results. Keep results in the release ledger with `release_state.py` (default `.release/state.json`). The ledger marks results from another build as stale. See [scripts and state](references/scripts-and-state.md) for options, stages, and check IDs.

**Reuse before creating.** Start every session with `preflight.py` and `release_state.py next`:

- Continue from the stage `next` reports. Do not redo a stage it marks done or skipped for the current build.
- Reuse what `preflight.py` lists under `exists`, such as the ledger, a built bundle, fastlane or Gradle Play Publisher metadata, a store pack, or the billing SDK. Update those files in place instead of writing a parallel copy, and record the reuse in the ledger.
- Let the scripts skip work that already passed. Use `--force` only when the build, signing, or delivery changed in a way the ledger cannot see.
- Give every `failed`, `blocked`, or `not_applicable` result a `--note` with the reason. The ledger refuses one without a reason.
- Write captures and reports only under `.release/` or the location the project already uses. Keep fixed file names so a rerun replaces files. Run `release_state.py clean` after a build change and delete with `--yes` only with the operator's agreement.

## 1. Run the app on Android

Run `scripts/preflight.py` and read the repo's release tooling. Identify the effective application ID, release variant, version, intended features, supported devices, and expected UI languages. Build or install a release representative Android APK, or use the supplied release candidate. Start on a **phone emulator**, then run the same core flows on an **Android tablet**. Prefer a physical tablet when available. Record a tablet emulator as such.

Run `scripts/qa_run.sh` on each device for install, launch, locale switching, and crash checks with `--state`. Then follow [Android device QA](references/android-device-qa.md) for fresh install onboarding, home design and the primary flow, language switching and fallback, launcher icon, and tablet layout. For an update, also exercise an in-place upgrade and state retention with compatible signing. Record real device results and bug evidence with `release_state.py record`. Fix in-scope blockers and rerun their affected checks.

If an unconfigured paywall blocks navigation in a new app, use the project's local QA fixture or demo to exercise the same UI flows. Record that setup and repeat the affected flows on the Play-delivered candidate after billing is configured.

**Before store work:** All applicable device checks must pass before Play registration, provider configuration, or production of store screenshots. `release_state.py gate --require qa:launch qa:onboarding qa:home qa:locale qa:launcher-icon` (plus `qa:tablet-layout` and `qa:upgrade` when they apply) must pass. A missing device, untested locale, or unresolved release blocker remains open. Diagnostic screenshots are part of QA.

## 2. Determine whether the release uses in-app purchases

Inspect the installed variant's reachable purchase and restore paths, release flags, billing dependencies, and existing products or customer obligations. Record the result before opening Play Console.

- **No in-app purchases:** Verify the app's free paths and that checkout and paid promotions are absent or disabled. Skip new product and RevenueCat setup. Preserve and verify access and restore for existing buyers when applicable.
- **Purchases enabled:** Identify one-time unlocks, consumables, or subscriptions. Record the billing provider and expected products, prices or terms, regions, and access. Open the paywall or purchase card during local QA and check its layout, copy, and unavailable state. Complete live catalog and checkout checks in step 3.

An SDK dependency alone does not establish that the release sells anything. Confirm a mismatch between the intended model and observed behavior before proceeding.

## 3. Verify Play registration, then verify billing if needed

1. In the authorized Play developer account, look up the exact release package. Reuse its existing app record. If it is missing, create a record when authorized, using the intended package, default language, app or game classification, download pricing, and support contact. Follow the [Play registration instructions](references/build-and-console.md#play-registration-and-testing) for first upload and eligibility. Resolve ownership or package conflicts before making changes.
2. Build and validate the signed AAB before uploading it. Run `scripts/aab_check.py` with the expected package, version code, upload certificate SHA-256, current minimum target SDK, and `--state`. Resolve every `FAIL`, and treat a `SKIP` as unrun. See the [build checks](references/build-and-console.md#build-checks) for what the script cannot cover. For updates, check version codes across tracks and preserve app signing and existing data. Reuse an already uploaded AAB when it is the verified candidate.
3. If the app sells in-app purchases, confirm the Play billing setup. If Play needs a billing enabled signed build to unlock product setup, distribute one on an authorized test track. Reuse or connect the billing provider. For RevenueCat, use `revenuecat-android` when installed. Match the Android app and public SDK key, validate Play credentials and notifications, and reconcile products, active buy options or base plans, offerings, packages, and entitlements. For direct Play Billing or another existing provider, verify its equivalent configuration using its official guidance.
4. For purchases, install the final signed candidate from the authorized Play test track and verify its version code. With a signed-in license tester, check that the purchase card loads the expected product, localized price, and terms. Exercise no-charge checkout, entitlement or fulfillment, cancel or decline, and restore or lifecycle behavior applicable to the product. Verify the Play-delivered build again after changes that can affect these results. See [billing setup and testing](references/build-and-console.md#play-registration-and-testing).

**Before store capture:** Record that applicable billing checks passed on the candidate, or why they do not apply, with `billing:*` IDs in the ledger. A test on an older build, a mocked catalog, or a saved Console draft does not establish a passing result. For local-only work, continue local preparation and report the pending Play and billing checks.

## 4. Prepare the listing and localized assets

Reuse checked listing copy for the current build when it covers the requested locales. When copy needs work, use `rankwell-store-listing` if installed to research and validate the title and descriptions and identify applicable Play Console tags. Pass the selected copy to the asset workflow for the same build and locales. Record `listing:copy` in the release ledger after validating the final text for every requested locale.

Use `localized-store-assets` when installed. Capture real screens from the verified release experience on the checked phone and tablet layouts. Prepare the requested store icon, feature graphic, screenshots, listing copy, and alt text. Check the mapping between UI languages and store locales. If a listing translation uses screenshots with the app's default UI language, document the fallback and keep listing claims accurate. Verify dimensions, image order, and text limits. Reopen any authorized listing draft to confirm the saved result.

## 5. Verify the candidate and stage the release

1. Check the public privacy-policy URL signed out and open the policy in the installed app. Complete the applicable declarations from the actual build and SDK behavior. For restricted features, test [reviewer access](references/reviewer-access.md) on the exact Play-delivered candidate and save the instructions in the private Console fields. See [App content](references/build-and-console.md#app-content).
2. Use an authorized test track to check Play delivery if it has not been checked already. Review the pre-launch report when available and resolve blocking findings. Check the app's production access and required testing on the account dashboard. Follow the [testing reference](references/build-and-console.md#play-registration-and-testing).
3. Attach or promote the verified AAB to the intended track. Reopen the saved draft and verify its version code, release notes, device coverage, named markets and any Rest of World selection. Check whether testing tracks inherit production targeting.
4. Resolve preview errors and inspect every pending item in Publishing overview, including unrelated tracks and changes that could go live in the same batch. Use the [replacement procedure](references/build-and-console.md#replace-a-release) if replacing an older draft or submission.

## 6. Submit, publish, and verify status

Read the next action's effect in Play Console and match it to the authorized outcome. With managed publishing off, approval can publish automatically. Check whether managed publishing is available for the current app state. A first production launch can reach all eligible users in the approved markets once published. Staged rollout percentages apply to updates. See [Console state and publication](references/build-and-console.md#console-state-and-publication).

After the authorized action, check Submission activity and report whether checks are pending, the release is in review, changes are ready to publish, or rollout has started. After publication, verify availability and the delivered version in the approved market or rollout cohort. Check Android vitals when data is available and use only authorized rollout controls.

## Handoff

Start from `release_state.py show`. Report the package, variant, build and artifacts, phone and tablet coverage, UI and listing locales, and billing and reviewer evidence where applicable. Give each outstanding check a status and the smallest action needed to resume. Include the actual Play state, track, markets, and submission ID when available.
