# Android device QA

Use the repo's install and test workflow. Start with an Android phone emulator on a supported API level. Repeat on an Android tablet that represents the supported large screen experience. Record its model or AVD profile, API level, and whether it is physical or emulated. Use separate tablet sizes when required for the listing or when they use different layouts. If the release intentionally excludes tablets, verify the restriction in the Play device catalog once available and record why tablet QA is inapplicable.

Select the device explicitly and reuse an authorized signed-in Play device for later checkout. For first launch or restore tests, use a clean test profile or dedicated install. Get the operator's permission before resetting a device or erasing an existing install's data.

```sh
adb devices -l
adb -s "$SERIAL" install -r "$APK"
adb -s "$SERIAL" shell dumpsys package "$PACKAGE"
adb -s "$SERIAL" exec-out screencap -p > qa-screen.png
```

`install -r` preserves state and requires compatible signing. For fresh install QA, start from a device or profile without the app. Use the repo's task or [bundletool](https://developer.android.com/tools/bundletool) to install the matching APK set if the artifact is an AAB. Record the build and install source. Inspect QA captures before sharing them. Use interaction, screen state, and targeted logs to verify behavior.

| Check | What to exercise on both devices |
| --- | --- |
| Onboarding | Launch from a fresh install. Proceed through first run, permissions if prompted, and any skip path the app offers. Reach home and relaunch to check whether completion persists as designed. Record when onboarding is intentionally absent. |
| Home and primary flow | Inspect layout, spacing, text, and navigation. Tap the main action and finish one representative task. Check Android Back, app resume, and offline or error handling where relevant. Look for clipped controls, inaccessible content, crashes, and stalled loading. |
| Tablet layout | Use supported orientations and try a narrower window when applicable. Check insets, letterboxing, spacing, scroll reachability, focus, and larger text. Compare any reported defect against the actual device window rather than the screenshot export. |
| In-app localization | Compare requested UI languages, declared resources, and languages that actually load. Run the default and each intended locale through onboarding, home, and the primary flow. Use the app picker, Android per-app setting, or system locale as appropriate. Check fallback, truncation, mixed-language strings, plural and number formatting, and RTL text and navigation where applicable. Record a deliberate single-language release or an agreed scope adjustment explicitly. |
| Launcher icon | Find the installed icon and label in the launcher or app drawer. Check for stale or placeholder artwork, cropping under the device's icon mask, and themed appearance where the launcher supports it. Check the Play listing icon during asset preparation. |
| Upgrade, for updates | Install the previous supported build with compatible signing and create representative state. Upgrade without clearing data. Check onboarding, preferences, saved work, and paid access where applicable. Use a Play-delivered upgrade if signing or delivery behavior requires it. |

Record each important result with `package/build + install source | device/API | locale | check | Passed / Blocked / Not run / Not applicable | evidence or next action`. Link to a useful QA capture, test log, or reproducible steps. A defect that breaks onboarding, the core flow, a supported device layout, an agreed UI language, or the launcher asset pauses downstream release work. After a fix, recheck the affected combinations and update the build in the record. Repeat affected checks on the signed candidate whenever behavior, signing, or delivery differs.

[ADB](https://developer.android.com/tools/adb) · [Adaptive app quality](https://developer.android.com/docs/quality-guidelines/adaptive-app-quality) · [Per-app language preferences](https://developer.android.com/guide/topics/resources/app-languages) · [Adaptive icons](https://developer.android.com/develop/ui/views/launch/icon_design_adaptive)
