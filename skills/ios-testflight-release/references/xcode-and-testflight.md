# Xcode builds and TestFlight delivery

- [Resolve Xcode settings](#resolve-xcode-settings)
- [Check the icon and privacy resources](#check-the-icon-and-privacy-resources)
- [Install on a registered device](#install-on-a-registered-device)
- [Archive and export for TestFlight](#archive-and-export-for-testflight)
- [Upload and confirm availability](#upload-and-confirm-availability)

## Resolve Xcode settings

Run on macOS with a full Xcode installation. Check `xcodebuild -version`, `xcodebuild -showsdks`, and Apple's current SDK requirements. Set up the simulator runtime, dependencies, and project generator only when the project needs them. Use the app scheme's `-showdestinations` and `xcrun simctl list devices booted` to choose a supported simulator. [Apple upload requirements](https://developer.apple.com/help/app-store-connect/manage-builds/upload-builds) · [Upcoming SDK requirements](https://developer.apple.com/support/upcoming-requirements/)

Use the actual project path and scheme, or substitute `-workspace "$ios_workspace"` for a workspace. Take the settings from the app target, including the effective bundle ID, version settings, team, and icon name. Confirm how those settings get written to `Info.plist`.

```sh
xcodebuild -project "$ios_project" -scheme "$ios_scheme" \
  -configuration Release -destination 'generic/platform=iOS' -showBuildSettings

xcodebuild -project "$ios_project" -scheme "$ios_scheme" \
  -destination "id=$ios_simulator_id" -resultBundlePath "$ios_result_bundle" test
```

Use a fresh result bundle path for each test run. Start with the project's own test command when it selects fixtures, flavors, or simulator settings. Keep the unit, UI, simulator install, and on-device results separate.

## Check the icon and privacy resources

- Confirm the selected asset in the Release target. For a single PNG in an iOS app icon set, inspect the source with `sips -g pixelWidth -g pixelHeight -g hasAlpha "$ios_icon"`. Use an opaque 1024 × 1024 PNG for that workflow. With layered assets or Icon Composer, use Xcode's preview and the configured light, dark, and tinted appearances. Keep the app's existing design when the icon already passes. [Apple icon setup](https://developer.apple.com/documentation/xcode/configuring-your-app-icon) · [TestFlight icon behavior](https://developer.apple.com/help/app-store-connect/manage-app-information/add-an-app-icon)
- Check required-reason APIs in the app and bundled SDKs. For example, `CA92.1` applies to UserDefaults restricted to the app itself. Confirm the applicable reason for the actual use, add `PrivacyInfo.xcprivacy` to the target resources when required, and confirm it survives archiving. Check the app's actual data collection and encryption use before setting export-compliance answers. [Required-reason APIs](https://developer.apple.com/documentation/bundleresources/describing-use-of-required-reason-api)

## Install on a registered device

1. Confirm that the iPhone or iPad is paired and trusted. Check Developer Mode when needed for development builds, and verify device registration in the selected team. Confirm that its provisioning profile covers the device, bundle ID, and required entitlements. Prefer Xcode Run or use `xcrun devicectl device install app --device "$ios_device_id" "$ios_device_app"` for a built and signed device app when supported.
2. If the OS and Xcode pairing prevents debugging, check the installed Xcode's device support. For an install-only check, use Xcode Organizer to export **Debugging** or **Release Testing**, depending on the signed distribution needed. Xcode CLI uses `method=debugging` or `method=release-testing` with `destination=export` on versions that expose those options. Install the exported IPA using Apple Configurator or Xcode's device management. [Apple registered-device distribution](https://developer.apple.com/documentation/xcode/distributing-apps-to-your-development-devices)
3. For an integrity error, inspect the exact IPA being installed. Extract to a temporary directory and run `codesign --verify --deep --strict` on the extracted app. If a profile is embedded, read it locally with `security cms -D -i "$ios_exported_app/embedded.mobileprovision"` and compare the allowed device, expiration, application identifier and entitlements with the build. Check the signed bundle for unexpected packaging files such as AppleDouble metadata. Re-export through Xcode if packaging changed after signing. Record install, launch, and hardware behavior from their respective checks.
4. If the tooling can install the app but lacks launch support, verify the installed version through the device tooling and ask the user to open it from the Home Screen. Keep launch pending until the app actually opens.

## Archive and export for TestFlight

In App Store Connect, open the intended provider and look up the exact bundle ID before creating anything. A first upload needs an app record and the applicable program agreements. Verify the existing version and all recent build upload states. Use the next accepted build number in the intended version train, or let the project's release tooling manage it and confirm what it submits. [Create an app record](https://developer.apple.com/help/app-store-connect/create-an-app-record/add-a-new-app) · [Build upload status](https://developer.apple.com/help/app-store-connect/manage-builds/view-builds-and-metadata#view-build-upload-status)

Example for an app that uses automatic signing and `CURRENT_PROJECT_VERSION`. Set the variables from the verified target and use a fresh archive path. Pass `-allowProvisioningUpdates` when Xcode is authorized to manage signing resources for the selected team. Use the project's established version and manual signing configuration when it uses different settings.

```sh
xcodebuild -project "$ios_project" -scheme "$ios_scheme" \
  -configuration Release -destination 'generic/platform=iOS' \
  -archivePath "$ios_archive" DEVELOPMENT_TEAM="$ios_team_id" \
  CURRENT_PROJECT_VERSION="$ios_build_number" -allowProvisioningUpdates archive

xcodebuild -exportArchive -archivePath "$ios_archive" \
  -exportOptionsPlist "$ios_export_options" -exportPath "$ios_export_dir" \
  -allowProvisioningUpdates
```

For the local distribution export, use the App Store Connect method and an export destination. Confirm supported keys with `xcodebuild -help`. For current Xcode versions, an automatic signing export uses these settings.

| Key | Value |
| --- | --- |
| `method` | `app-store-connect` |
| `destination` | `export` |
| `signingStyle` | `automatic` if the project uses automatic signing |
| `teamID` | The verified team, supplied locally if needed |
| `manageAppVersionAndBuildNumber` | Boolean `false` if setting the exact build number yourself |

Use `testFlightInternalTestingOnly` only when the intended build must be restricted to internal testing. The flag prevents reuse for external testing or App Store submission. [Apple distribution options](https://developer.apple.com/documentation/xcode/distributing-your-app-for-beta-testing-and-releases)

Extract the exported IPA to a fresh temporary directory. Set `ios_exported_app` to the app in `Payload`, then check the signed artifact.

```sh
codesign --verify --deep --strict "$ios_exported_app"
/usr/libexec/PlistBuddy \
  -c 'Print :CFBundleIdentifier' \
  -c 'Print :CFBundleShortVersionString' \
  -c 'Print :CFBundleVersion' \
  -c 'Print :DTSDKName' "$ios_exported_app/Info.plist"
```

Compare those values with the intended build and check the signing team and entitlements locally. For an asset catalog icon, inspect `CFBundleIcons:CFBundlePrimaryIcon`, the compiled `Assets.car` with `assetutil --info`, and the rendered phone or tablet icon. Check the bundled privacy manifest where needed. Compare the exported app with the archive if anything differs unexpectedly.

## Upload and confirm availability

1. Check which TestFlight groups automatically receive builds from the chosen upload method. If any recipients fall outside the requested audience, resolve the distribution scope before uploading. Use the project's release lane, Xcode Organizer, or `xcodebuild -exportArchive` on the same verified archive with an App Store Connect export-options plist that sets `destination=upload`. Keep the selected team, signing method, and version policy consistent with the verification export. Use existing authorized Xcode credentials or release secrets. Ask the user to complete Apple sign-in or an agreement if Apple requires it.
2. Wait for the exact app, version, and build to appear in App Store Connect. Check **Build Uploads** for processing errors and inspect the icon beside the processed build. If an upload times out, check that build's server status before retrying or advancing the number.
3. Check the intended internal group. Automatic distribution may assign the build after processing. For manual distribution, add the build to the existing authorized group and verify the assignment. External testing involves its own audience and Beta App Review requirements. Use any registered-device or tester-installed candidate to verify the exact version and distinguish that result from App Store Connect availability. [Internal testing](https://developer.apple.com/help/app-store-connect/test-a-beta-version/add-internal-testers) · [Assign builds to testers](https://developer.apple.com/help/app-store-connect/test-a-beta-version/add-testers-to-builds)
