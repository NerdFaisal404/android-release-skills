# Purchase verification

## Select the environment

| Purpose | Environment | What it verifies |
| --- | --- | --- |
| Develop or rehearse the UI | RevenueCat Test Store in a debuggable build with its Test Store SDK key | UI, catalog display, SDK callbacks, and RevenueCat test entitlements |
| Iterate on an actual Play purchase | License tester with a matching Play package and Android public SDK key | Play checkout and receipt processing. Eligible license testers may sideload a matching debug build. |
| Verify the release candidate | Play-distributed signed build on the authorized test track with the Android public SDK key | Opt-in, Play installation and signing, real Play test flows, and RevenueCat integration |

Test Store simulates the store and cannot validate Play service credentials, track eligibility, Play checkout, or real notification delivery. A non-debuggable build configured with a Test Store key can crash, including a build distributed on a Play testing track. Use the official Play sandbox for release candidates. [RevenueCat Test Store](https://www.revenuecat.com/docs/test-and-launch/sandbox/test-store) · [Google Play Billing testing](https://developer.android.com/google/play/billing/test)

## Run an actual Play test

1. Confirm the product and its intended option or base plan are available for the authorized tester. Use a Google Play-enabled device and a dedicated test account where possible. Add the account to the selected **License testing** list. For Play distribution, also add and opt the tester into the authorized track, then install the matching build from Play. These are separate settings. If an internal-track integration remains unverified, check the RevenueCat guide's closed-track workflow and use it when authorized.
2. Verify which Google account Play is using on the device. Check for a test payment method or test-order indicator before confirming any charge. If Play presents a real payment method, stop checkout and fix tester enrollment or account selection. Use Play Billing Lab and test instruments to trigger supported edge cases, and keep test purchase data outside production analytics where appropriate. [Google Play Billing testing](https://developer.android.com/google/play/billing/test) · [RevenueCat Play license testing](https://www.revenuecat.com/docs/test-and-launch/sandbox/google-play-store)
3. Inspect access both in the app and on the verified RevenueCat sandbox customer. Check clean install, free access, missing product, successful checkout, canceled or declined checkout, and a pending transaction that later completes. Check that the grant appears only after completion and that the app handles store return and resume.
4. Test according to the product type. For a durable unlock, verify duplicate purchase prevention, restore after reinstall with the purchasing account, and refund or revoke behavior. For a subscription, verify renewal, cancellation with remaining paid access, expiration, and any grace period or account hold relevant to the product. Also test a second app account or store account when ownership could change. Check notification delivery and keep a sandbox and production customer distinct in evidence. [RevenueCat sandbox tests](https://www.revenuecat.com/docs/test-and-launch/sandbox) · [Google subscription lifecycle](https://developer.android.com/google/play/billing/lifecycle/subscriptions)

## Diagnose and hand off

- **Empty offering or packages:** Confirm the exact package, public key, expected offering and package mapping, option or base plan status, region, storefront eligibility, and whether the tester opted into the build. For an existing live catalog, check the SDK compatibility of the installed build before altering its offerings.
- **Purchase succeeds with access missing:** Compare the store product ID and plan, RevenueCat transaction or event, active Entitlement, App User ID, and app's refresh path. Check receipt credential validation and whether notifications arrive. For restore errors, confirm the original account and the project transfer policy before making any customer-level changes.
- **Release status:** Record the verified application ID, variant, version, Play track and distribution state, signing verification, catalog and credential state, test scenarios and exact failures, and any approved next action. For a free-only binary, verify the free flows and intended treatment of existing buyers. For a paid release, report sandbox results separately from production activation. Distinguish a local artifact, uploaded draft, tester availability, review submission, and public rollout. [Google Play release and rollout states](https://support.google.com/googleplay/android-developer/answer/9859348)
