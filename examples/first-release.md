# First-release prompt

Copy the block into a session in your app repository. Replace bracketed items with your release decisions or ask the agent to recommend options when you are unsure.

```text
Prepare this Android app for its first Google Play release. Use the google-play-release, localized-store-assets, and revenuecat-android skills as applicable. Inspect the repository and work through the phases you can complete with the available tools and authorized access.

Release brief
- App record and package ID: [use the repository or specify the exact ID]
- Release features: [free-only / one-time unlock / subscriptions / mix]
- Monetization: [local integration only / configure Play and RevenueCat test products / existing products and entitlements]
- Test environment: [reuse the specified signed-in emulator or device and license tester / ask if access is missing]
- Reviewer access, if needed: [existing demo account / provider-supported test access / propose a reusable demo]
- Listing languages: [for example, English (U.S.), Turkish, and Modern Standard Arabic]
- Target audience: [intended age groups]
- Track and markets: [for example, Internal testing and Production in the United States and Canada]
- Authorized Play actions: [local preparation / save a draft / distribute to the named testers / submit for review / start the specified rollout]

Verify the real release configuration, including the app ID, minimum Android version, supported devices, build number, signing, and the features actually available to users. Check phones and supported tablet layouts before capture. Use representative data and one simulator or emulator at a time. Prepare a signed Android App Bundle and a localized store asset ZIP. Use actual localized UI where available, preserve Arabic right-to-left layout when supported, and disclose any English UI shown in localized assets. Match the listings and screenshots to the free or paid build.

Prepare the privacy policy from the app's actual data flows and use the approved public URL. For RevenueCat, map Play products and their purchase options or base plans to packages, offerings, and entitlements. Verify the credentials and product availability for the tester's Play country. Confirm track opt-in and license tester enrollment. Install the exact signed candidate from the authorized test track. Test checkout with a no-charge license test payment method and verify restore. Reuse the existing signed-in test device when specified. Record the build used for each result. Keep credentials and signing material out of artifacts and reports.

When review needs restricted features, verify a reusable no-charge reviewer path on the same candidate before submission. Confirm that the provided route opens the restricted features and returns to regular use. Put the instructions and any access details in the private Play Console review fields.

Once authorized, use the existing signed-in browser session or configured publishing tools to save the matching Play changes. Check current requirements, required declarations, screenshot order, and automated validation. Before submission, read every pending item in Publishing overview, including other tracks, and verify which changes will be included. Confirm the markets, rollout scope, and publishing mode against the authorized outcome. After submission, verify the resulting status and any automated checks still running. Report whether Google review or rollout is still pending.

Report the artifact paths, locale and device coverage, test results, and current store status. Ask me only for required decisions or actions that need my account access or authorization.
```

## Continue from a verified draft

```text
Resume the Google Play release for [exact package ID] on the [track] track. Verify the existing draft and build [version name and version code] against the agreed markets and declarations. I authorize [specific action] for this build. Confirm the resulting Play Console status and report any checks, review, or rollout work that remains.
```

## Replace a superseded draft

```text
Replace the Google Play draft for [package ID] on [track]. I authorize discarding the superseded draft [old version code] and submitting the verified signed candidate [new version code] for [specified markets and rollout]. Before submitting, verify that Publishing overview lists the replacement bundle and the matching listing, policies, and reviewer instructions. Check any other pending track changes against the release scope. Confirm whether the new submission is waiting for automated checks, in review, ready to publish, or live.
```
