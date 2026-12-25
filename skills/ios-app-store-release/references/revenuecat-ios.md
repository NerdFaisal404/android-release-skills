# RevenueCat on iOS

- [Store setup](#store-setup)
- [App code](#app-code)
- [Test in TestFlight](#test-in-testflight)
- [When something fails](#when-something-fails)

An app without RevenueCat uses the same App Store Connect product steps, its own purchase code, and App Store Connect evidence in place of the RevenueCat checks.

## Store setup

1. **App Store Connect → Monetization.** Reuse the existing product. Otherwise create it with the Android product ID when there is one; a product ID cannot be reused later, even after deletion. Set type, price, countries, and a name and description per language. A subscription also needs its group, duration and any trial.
2. **RevenueCat project.** Open this app's project, the one that already holds its Android app if there is one, or create one. Add an App Store app with the exact bundle ID.
3. **In-App Purchase key.** StoreKit 2 purchases are not recorded without it. One key serves every app in the same App Store Connect account, so reuse it when RevenueCat already has it. If a new key is needed, the user creates it and uploads the `.p8` file. RevenueCat must show **Valid credentials**. [Key setup](https://www.revenuecat.com/docs/service-credentials/itunesconnect-app-specific-shared-secret/in-app-purchase-key-configuration)
4. **Catalog.** Add the iOS product and attach it to the same entitlement and offering package as Android. Leave the Android product as it is. Check that a one-time unlock is marked non-consumable. [iOS products](https://www.revenuecat.com/docs/getting-started/entitlements/ios-products)
5. **Server notifications.** Copy RevenueCat's Apple notification URL into App Store Connect → App Information, for both Production and Sandbox. RevenueCat may ask the user for their password to reveal it. If a URL is already set, find out what uses it before replacing it. [Apple server notifications](https://www.revenuecat.com/docs/platform-resources/server-notifications/apple-server-notifications)

## App code

- Configure the SDK once, with this app's public `appl_` key on iOS. Fail the release build or disable purchases when the key is missing or has another prefix. Pass keys the way the project already does. A private `--dart-define-from-file` JSON outside the repository works for Flutter.
- Show the product's localized price from the store. Keep Buy unavailable until the product loads.
- Handle purchased, cancelled, pending, already owned, failed and restored separately. Unlock from the active entitlement.
- Call `restorePurchases` only from the Restore button, because it can open an Apple sign-in prompt. Use `syncPurchases` for checks the app starts itself. [Restoring purchases](https://www.revenuecat.com/docs/getting-started/restoring-purchases)
- Name the App Store, not Google Play, in iOS purchase and privacy text, in every language.
- A subscription paywall shows the price, the period, that it renews automatically, and links to the terms and privacy policy. [Subscription requirements](https://developer.apple.com/app-store/subscriptions/)
- If the app promises privacy, ask before the first connection to RevenueCat.

## Test in TestFlight

1. The user installs the exact build from TestFlight and buys with their normal Apple Account. TestFlight runs purchases in the sandbox, so nothing is charged and no sandbox account is needed for this check. Subscriptions renew daily there, up to 6 times in a week. [TestFlight purchases](https://developer.apple.com/help/app-store-connect/test-a-beta-version/testing-subscriptions-and-in-app-purchases-in-testflight)
2. In RevenueCat, turn on **Sandbox data**. Open the new transaction and check the store, product, offering and active entitlement. Record `purchase:test-buy`.
3. Ask the user to export anything they need, delete the app, reinstall it from TestFlight and tap Restore. Record `purchase:restore` after they confirm access returned.

## When something fails

| Symptom | Likely cause and next step |
| --- | --- |
| Empty product list or no price | A new product can take up to about an hour to appear. Then check the product ID, bundle ID, countries and Paid Apps agreement. |
| Simulator says "Authentication Failed", or the app sees "cancelled" after a correct password | Simulator sandbox limitation. Move the purchase test to TestFlight instead of retrying passwords. |
| Purchase succeeds but nothing appears in RevenueCat | Sandbox data is off, the In-App Purchase key is missing or invalid, or the build has another app's public key. |
| Entitlement inactive after a purchase | The iOS product is not attached to the entitlement the app reads. |
| Restore finds nothing | Another Apple Account, or RevenueCat's transfer setting. Check both before changing code. |

While the user is signing in on a simulator or device, pause automation there. Take a screenshot before resuming.
