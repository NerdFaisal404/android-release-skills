# App Store Connect through Chrome

- [Connect to Chrome](#connect-to-chrome)
- [Read the live state](#read-the-live-state)
- [Encryption](#encryption)
- [Complete the draft](#complete-the-draft)
- [Submit](#submit)

Page names below were checked in December 2026. If a page has moved, follow the live labels.

## Connect to Chrome

Use the browser tool that controls the user's own Chrome, so their sign-ins work.

- **Claude Code:** the Claude in Chrome tools. If they are missing, ask the user to run `/chrome`, or to restart with `claude --chrome`. Do local steps meanwhile.
- **Codex:** its Chrome or browser control tool. If the tool opens a separate browser, open App Store Connect and RevenueCat there and let the user sign in.
- **No browser tool at all:** do the local steps, record `audit:store` as `waiting`, and give the user the exact page, field and value for each store step.

Work in a tab you opened, and leave the user's tabs alone. Confirm the account and team name first. At a sign-in page, stop and let the user sign in.

**Editing:** App Store Connect text boxes can drop values set by script. Click in, type, save, reload, then read the value back. Buttons near each other can have very different effects, so read a dialog before confirming it.

## Read the live state

`APP` is the numeric Apple ID in the app's URL: `https://appstoreconnect.apple.com/apps/APP/…`

| Page | Path | Read |
| --- | --- | --- |
| Business | `/business` | Agreement status |
| Apps | `/apps` | Record for the exact bundle ID |
| Version | `/distribution/ios/version/inflight` | Status, attached build, copy, release option |
| App Information | `/distribution/info` | Category, age rating, content rights, notification URLs |
| App Compliance | `/distribution/compliance` | Items missing for the chosen countries, trader status |
| Pricing and Availability | `/distribution/pricing` | Price and countries |
| App Privacy | `/distribution/privacy` | Policy URL, answers, published or draft |
| In-App Purchases, Subscriptions | sidebar, Monetization | Products, status, price, countries |
| App Review | `/distribution/reviewsubmissions` | Earlier submissions and Apple's messages |
| TestFlight | app's TestFlight tab | Builds, **Build Uploads** still processing, groups |

In RevenueCat, read the apps, credential status, products, entitlements and offerings.

If the app record is missing, creating it needs the store name, primary language, bundle ID and SKU. The bundle ID and SKU are permanent, so create it only after the user confirms all four. Then record `audit:app-record`.

## Encryption

Read which encryption the code and its libraries use, then recommend an answer.

- Only Apple's own encryption, such as HTTPS through the system: "None of the algorithms mentioned above".
- A bundled standard algorithm, such as SQLCipher or AES in a package: "Standard encryption algorithms instead of, or in addition to…".

Apple's form says whether documents are needed. France controls some encryption apps, so bundled encryption with France selected can require a French declaration. Offer to leave France out of the first release if that document is not ready, and use the same country choice everywhere. [Export compliance](https://developer.apple.com/help/app-store-connect/manage-app-information/overview-of-export-compliance)

This is a legal declaration. The user confirms it.

## Complete the draft

- **Listing:** name, subtitle, promotional text, description, keywords, support URL, copyright, and What's New for an update. A subscription also needs a terms of use link.
- **Screenshots:** open Media Manager and fill what it marks **Required**. A 6.9-inch iPhone set can fill smaller iPhone slots by scaling. An app that runs on iPad needs a 13-inch set. Use the exact pixel sizes the page lists, without transparency. [Screenshot sizes](https://developer.apple.com/help/app-store-connect/reference/app-information/screenshot-specifications)
- **Build:** attach the build that passed TestFlight.
- **App Information:** category, age rating, content rights. Base each on what the app contains.
- **App Compliance:** resolve items for the selected countries. Mainland China asks for extra documents; recommend leaving it out of a first release.
- **Price and countries:** the app's countries, the purchase's countries and the encryption answer must agree.
- **App Privacy:** answer from the code, the SDKs and the privacy policy, and compare all three. Save without publishing. For RevenueCat:
  - Purchase History, for App Functionality and Analytics.
  - Coarse Location "may apply", because RevenueCat derives a country from the IP address. If the privacy policy mentions it, recommend declaring it. The user decides.
  - User ID when the app sets its own user ID. With anonymous IDs only, the data is not linked to the user.
  - Read the current table each time. [RevenueCat App Privacy](https://www.revenuecat.com/docs/platform-resources/apple-platform-resources/apple-app-privacy)
- **Purchase:** review screenshot, review notes, price, countries and one complete language.
- **Review information:** company contact, taken from the user's other apps if this one has none; say which you used. In the notes, explain how to reach the main features, the paywall and Restore, using the exact labels in the app. If a login is needed, the user enters the demo password.
- **Release option:** manual, unless the user wants the app to go live as soon as Apple approves it.

## Submit

Only after the user's yes to the final summary.

1. **App Privacy → Publish.** Reload and confirm it says Published.
2. **Version page → Add for Review.** This opens a draft submission. If Apple lists missing items, fix them first.
3. **Product page → Add for Review**, and choose the existing draft submission, not a new one. The first purchase of each type must go in with a new app version. [Submit an in-app purchase](https://developer.apple.com/help/app-store-connect/manage-submissions-to-app-review/submit-an-in-app-purchase)
4. Check that the draft lists the version, the right build and the product. Then **Submit for Review**.
5. Open **App Review** and confirm **Waiting for Review**. Record `submit:review` with the date.
