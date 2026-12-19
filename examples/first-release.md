# First Google Play release

Copy this prompt into Codex or Claude Code from your app repository. Replace the bracketed fields with your release details.

```text
Prepare this app for its first Google Play release using google-play-release.

Release brief
- Package and variant: [read from the repo, or specify]
- Phone emulator and Android tablet: [available devices or AVD profiles]
- Intended app UI languages: [English, Turkish]
- Store listing locales: [en-US, tr-TR, ar]
- Expected purchase model: [infer from this build / no IAP / one-time unlock / subscriptions]
- Developer account, track, and markets: [account name, Internal testing, intended production markets]
- Authorized actions: [local QA only / create the Play app if missing and save drafts / distribute to named internal testers and configure specified test products / submit specified release]

Install the release variant and run it on the phone emulator first, then the tablet. Verify onboarding, home and the primary flow, actual language coverage, and the launcher icon. Record the build, device, locale, and outcome. If a required check fails, fix it if it is in scope and rerun the affected checks before preparing store screenshots.

Identify whether this build offers in-app purchases. After device QA passes, check Play Console for the exact package and create the app only if it is missing and creation is authorized. If the app sells purchases, use its current billing provider, verify the catalog, and test no-charge checkout and access on the exact signed build from Play before capture. For RevenueCat, use revenuecat-android and reuse approved credentials and tester accounts. Skip new billing setup for a free build without purchases.

Then use localized-store-assets to prepare the requested listing assets. Report any difference between the displayed UI language and listing language. Complete the authorized App content, reviewer access, and release steps. Report the verified device and billing results, artifact paths, actual Play status, and any action still needed.
```

## Example handoffs

These two scenarios show how to report the decision at a checkpoint. The app, version numbers, and outcomes are illustrative.

### Free app with a tablet blocker

> **Pocket Notes 1.0.0 (12) · local release APK**
>
> Phone emulator, API 35, English and Turkish. Fresh onboarding, home, creating a note, language switch, and launcher icon passed.
>
> 10-inch Android tablet, API 35, Turkish. The onboarding Continue button is unreachable in landscape. Reproduced after a fresh install at 1.3× font size.
>
> **Next:** Fix the tablet layout and rerun onboarding on both devices. The Play record check and store screenshots are pending. The brief says free-only. Purchase discovery is next once device QA passes.

### RevenueCat unlock with checkout evidence from an earlier build

> **Pocket Notes 1.0.1 (14) · Play Internal testing**
>
> Phone emulator and Android tablet passed fresh onboarding, home, English and Turkish UI, and the launcher icon on build 14. The package matches the existing Play and RevenueCat app records. The one-time unlock shows the expected local price.
>
> Restore passed on build 14. The only successful purchase used build 13.
>
> **Next:** Use an eligible license tester with no prior ownership to run a no-charge checkout on build 14 and verify the paid feature opens. Store screenshot production is pending. The requested Arabic listing will use English UI captures unless Arabic ships in the app.

## Continue from a verified draft

```text
Resume the Google Play release for [exact package ID] on the [track] track. Verify the existing draft and build [version name and version code] against the agreed markets and declarations. I authorize [specific action] for this build. Confirm the resulting Play Console status and report any checks, review, or rollout work that remains.
```

## Replace a superseded draft

```text
Replace the Google Play draft for [package ID] on [track]. I authorize discarding the superseded draft [old version code] and submitting the verified signed candidate [new version code] for [specified markets and rollout]. Before submitting, verify that Publishing overview lists the replacement bundle and the matching listing, policies, and reviewer instructions. Check any other pending track changes against the release scope. Confirm whether the new submission is waiting for automated checks, in review, ready to publish, or live.
```
