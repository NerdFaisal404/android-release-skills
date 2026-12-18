# First-release prompt

Copy the block into a session in your app repository. Replace bracketed items with your release decisions or ask the agent to recommend options when you are unsure.

```text
Prepare this Android app for its first Google Play release. Use the google-play-release, localized-store-assets, and revenuecat-android skills as applicable. Inspect the repository and work through the phases you can complete with the available tools and authorized access.

Release brief
- App record and package ID: [use the repository or specify the exact ID]
- Release features: [free-only / one-time unlock / subscriptions / mix]
- Monetization: [local integration only / configure Play and RevenueCat test products / existing products and entitlements]
- Listing languages: [for example, English (U.S.), Turkish, and Modern Standard Arabic]
- Target audience: [intended age groups]
- Track and markets: [for example, production draft in the United States and Canada]
- Highest authorized action: [local preparation / save Console drafts / submit for review / start the specified rollout]

Verify the real release configuration, including the app ID, minimum Android version, supported devices, build number, signing, and the features actually available to users. Check phones and supported tablet layouts before capture. Use representative data and one simulator or emulator at a time. Prepare a signed Android App Bundle and a localized store asset ZIP. Use actual localized UI where available, preserve Arabic right-to-left layout when supported, and disclose any English UI shown in localized assets. Match the listings and screenshots to the free or paid build.

Prepare the privacy policy from the app's actual data flows and use the approved public URL. For RevenueCat, map Play products and base plans to offerings and entitlements, verify the environment and credentials, and test purchase and restore with authorized test accounts. Keep credentials and signing material out of artifacts and reports.

Once authorized, use the existing signed-in browser session or configured publishing tools to save the matching Play changes. Check current requirements, required declarations, screenshot order, and automated validation. Confirm how the first release would go live after approval before taking any action beyond the scope above.

Report the artifact paths, locale and device coverage, test results, and current store status. Ask me only for required decisions or actions that need my account access or authorization.
```

## Continue from a verified draft

```text
Resume the Google Play release for [exact package ID] on the [track] track. Verify the existing draft and build [version name and version code] against the agreed markets and declarations. I authorize [specific action] for this build. Confirm the resulting Play Console status and report any checks, review, or rollout work that remains.
```
