---
name: ios-testflight-release
description: Build, verify, and distribute an iOS or iPadOS app with Xcode. Use for iOS release preparation, app icons and signing, installing an app on an iPhone or iPad, or uploading and distributing a TestFlight build.
license: MIT
---

# iOS and TestFlight Release

Match the work to the requested destination. For an iOS build or release-readiness request, start with local build and QA. For a direct phone or tablet install, add the registered-device flow. For a TestFlight request, follow the App Store Connect flow through the requested upload or beta distribution. A request to prepare for TestFlight ends at the verified local candidate.

## 1. Identify the release target

- Read the project's release instructions. Reuse its Xcode project or workspace, shared scheme, project generator, build scripts, Fastlane lanes, and any verified release artifacts for the same source and destination.
- Determine the app target, platform, bundle ID, marketing version, build number, deployment target, SDK, and signing configuration from the effective build settings. On a cross-platform project, use the requested iOS target and its established build tooling.
- For signing or store work, verify the selected Apple Developer team and the matching App Store Connect provider. Reuse the existing team and app record. Ask only if account ownership, the intended team, or the requested audience is ambiguous. Keep credentials, provisioning profiles, signing keys, and local signing settings out of Git and shared logs.

## 2. Verify the app and icon

- Run the project's build and tests. Install and launch on a supported simulator. Check onboarding, the main flow, and the Home Screen icon. Test supported layouts and appearances affected by the change. Use a physical device to verify features that depend on hardware or device behavior.
- Use the approved icon if present. If the icon is missing, create one from the project's brand assets or confirmed design direction. Add it to the app target's asset catalog or existing Icon Composer configuration. Check the actual Release configuration, the 1024 × 1024 image for a standard asset catalog icon, and the rendered icon at Home Screen size.
- For distribution, check bundled entitlements, required-reason APIs, applicable privacy manifests, usage descriptions, and export compliance against the app and its dependencies. Resolve release blockers before upload. Report missing hardware or incomplete checks with their impact.

## 3. Choose how to deliver the build

### Direct device install

Use the selected team to development-sign the target, confirm device trust and registration, and run through Xcode or `devicectl` when supported. If Xcode cannot debug the connected OS, use its registered-device export and Apple Configurator where supported. Verify the installed build number and icon, and confirm launch separately. See [registered-device export and integrity checks](references/xcode-and-testflight.md#install-on-a-registered-device).

### TestFlight

1. Match the production bundle ID to the app record on the authorized provider. Create a record or register a missing identifier when authorized. Preserve the production identity used by existing installs. Check build uploads, including builds being processed, before selecting a new build number.
2. Create a Release archive for generic iOS. Export and verify the signed distribution IPA, its bundle ID and version, the compiled icon, and applicable privacy resources. Follow [archive, export, and verification commands](references/xcode-and-testflight.md#archive-and-export-for-testflight).
3. Before uploading, check which groups would receive the build automatically. Confirm that every such group is within the authorized audience. Upload the verified candidate when requested, then follow its processing status, inspect the icon beside the processed build, and verify the requested tester access. Confirm authorization before creating a group, inviting additional people, or distributing to a new audience. Treat App Store review and production release as separate requests, handled by `ios-app-store-release` when installed. See [upload and confirm availability](references/xcode-and-testflight.md#upload-and-confirm-availability).

## Handoff

Report the bundle ID, version and build number, artifact and icon evidence, test commands and results, and the exact App Store Connect status and link when applicable. Distinguish upload accepted, processing complete, access assigned, and device installation or launch verified. State any remaining action the user needs to take, including Apple sign-in, an agreement, or testing on a device they control.
