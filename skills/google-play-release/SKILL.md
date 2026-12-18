---
name: google-play-release
description: Prepare and verify signed Android App Bundles and manage authorized Google Play Console drafts, reviews, and rollouts. Use for first releases and updates on Google Play.
license: MIT
---

# Google Play Release

Match the release to the user's requested stage. Local preparation, saving a Console draft, sending changes for review, publishing, and changing a rollout are distinct actions. Use the approved account, app, build, track, and markets. Ask for the smallest missing decision or account action when it changes the release outcome. Keep working on independent tasks while a blocker is pending.

## Identify the app and build

1. Read repository guidance, build configuration, and existing release tooling. Confirm the effective application ID, intended build variant, version name and code, enabled features, and supported devices. Match them to the exact app and developer account in Play Console before editing anything.
2. For updates, preserve the app record, application ID, app signing identity, and installed user data. Check the bundle history across production and testing tracks before choosing a version code. Promote the existing uploaded bundle when its build is the approved artifact. For a different build, use an unused code that supersedes the intended installed versions.
3. For new apps, verify whether a record or package registration already exists before creating one. Keep publication choices grounded in the owner’s direction, including app or game, free or paid download, and distribution markets. Let the owner resolve legal declarations or account verification that require their input.

## Build and verify

1. Use the repository's release workflow and authorized upload signing configuration. For a first release, confirm who controls the upload key and where it will be retained. Distinguish the upload certificate from the Play app signing certificate. Keep keys, passwords, and private configuration outside the repository, logs, and deliverables. Use the official Play recovery process if the registered upload key is unavailable.
2. Build the signed AAB for the intended variant. Validate its integrity and signer, and inspect the manifest in the bundle for application ID, version, SDK levels, permissions, and release configuration. Use the [build checks in the companion reference](references/build-and-console.md#build-checks) for command examples and current Android requirements.
3. Smoke-test a release build or APKs generated from the bundle. Cover launch, intended core flows, offline or network behavior as applicable, privacy access, and layout on supported phones and tablets. Exercise compact windows, rotation, and scrolling where relevant. For updates, test in-place upgrade and saved-state retention on a compatible signing path. For apps with native libraries, verify both bundle packaging and native library alignment, then test in a 16 KB environment when available.

## Prepare App content and the listing

- Align the screenshots, feature claims, and disclosures with the exact release variant. Use locale-specific copy and confirm the order of each screenshot group after saving and reopening the listing. Preserve existing localized assets outside the requested scope. The `localized-store-assets` skill can help if a new asset pack is needed.
- Check the public privacy-policy URL with an anonymous session and open the policy inside the installed app. Fill declarations from evidence about the build and variants in Play's disclosure scope. Use the [App content reference](references/build-and-console.md#app-content) for the privacy policy, Data safety, ads, Advertising ID, IARC, target audience, and other declarations.
- For a paid build, verify product availability, localized price, checkout, and restore. Use the companion `revenuecat-android` skill when installed for a RevenueCat app. For any restricted experience, follow [reviewer access](references/reviewer-access.md) and test the no-charge route on the exact Play-delivered build before submitting.

## Save a release draft

1. Go to the intended track and create or edit its draft. A bundle in Latest releases and bundles or the app bundle explorer can exist without being attached to the intended draft. Open the draft and confirm the actual track, version code, and release notes after saving.
2. Compare selected markets with the user's authorization. Open the track’s Countries / regions selection. Verify the named countries independently of any separate Rest of World option. Check whether testing tracks inherit production targeting and whether any change would affect an existing live release.
3. Compare the preview with the last release for device, Android version, and form-factor coverage. Resolve blocking errors. Reopen Publishing overview and check all queued tracks, the bundle version, territories, listing and App content. When replacing an older release, use the [replacement procedure](references/build-and-console.md#replace-a-release) before sending the batch. For draft-only work, verify the saved state after reopening it.

## Submit or publish when authorized

- Read the next button's effect and confirm it matches the authorized action. With managed publishing off, approval can publish changes automatically. Managed publishing may be unavailable for an app's first publication. If review-only authorization would automatically publish the app, obtain authorization for that outcome before sending it.
- A first production release has no staged rollout percentage. A first rollout can reach all eligible users in the approved markets. Increasing, halting, or resuming an existing rollout also changes distribution. Follow the current Console workflow in the [release reference](references/build-and-console.md#console-state-and-publication).
- Confirm the submission prompt and verify its record in Submission activity. Report the version, track, markets, submission ID, automated check progress and current review state. Verify public availability separately after publishing. Keep the signed artifact path and any remaining blocker in the handoff.
