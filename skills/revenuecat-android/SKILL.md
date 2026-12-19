---
name: revenuecat-android
description: Set up, audit, or troubleshoot RevenueCat and Google Play Billing for an Android app, including a Kotlin or Flutter client, Play service credentials, one-time purchases, subscriptions, entitlements, and sandbox checkout.
license: MIT
---

# Configure RevenueCat for Android

For a full release, `google-play-release` runs phone and tablet QA and identifies the purchase model before provider setup. Begin live RevenueCat setup after the exact package is confirmed in the authorized Play account. For a standalone billing audit, start with the release variant below.

## Start with the release variant

1. Read project guidance, the selected Gradle variant, merged manifest, billing code, and existing release workflow. Verify the built `applicationId` against the exact Play app and RevenueCat Android app. Use the existing Play app, upload key, and customer mappings for an update.
2. Confirm whether the intended binary offers paid purchases. For a free-only build, verify the free paths work and checkout, prices, and paid promotions are disabled. Preserve purchase and restore access for existing customers when the release is an update with prior purchases. Work on a paid catalog when that variant is requested.
3. Record the product type, exact IDs, regions, prices, and launch scope before writing anything to a provider. Confirm missing material decisions, such as a recurring commitment or an unlock that customers can repurchase. Preserve existing identifiers and customer identity.
4. Check the authorization for each external change. Separate draft setup from account-wide permission grants, key creation, price or region changes, product activation, tester distribution, review submission, and production rollout. Once the user has authorized an action for the verified app and track, proceed and verify its resulting state. Leave contracts, financial details, and interactive sign-in to the account owner when their involvement is required.

## Choose the relevant reference

- Start with [Play Console and credentials](references/play-console.md) when connecting an app, setting up Play App Signing, auditing permissions, or diagnosing credential validation.
- Use [Catalog and SDK](references/catalog-and-sdk.md) when mapping products, choosing an Android public SDK key, implementing checkout, or reconciling customer identity and restoration.
- Use [Purchase verification](references/testing.md) to verify the Play-installed build, run no-charge checkout and restore, and diagnose missing products or failed checkout.

Verify reviewer access separately from sandbox purchase testing. For content behind a paywall, follow the reviewer access reference in `google-play-release` when installed and [Google's reviewer access requirements](https://support.google.com/googleplay/android-developer/answer/15748846).

Verify the effective variant and live provider state when access is available. Keep the Android client limited to the app-specific public SDK key. Protect Google service account JSON, RevenueCat secret and developer keys, signing keys, and test-account credentials in their authorized storage or integration endpoints.

When `google-play-release` is installed, run `release_state.py next` first and skip checks that already passed for the current build. For a free build, record `billing:model` as `not_applicable` with the reason, and the billing stage is skipped. Record each billing result with its `release_state.py` under `billing:*` IDs so a resumed session can reuse it for the same build.

Finish with the verified package and variant, catalog mapping and availability, credential and notification checks, test outcomes, and actual release state. For incomplete setup, give the failed check and the smallest remaining owner action. Keep credential values out of the handoff.
