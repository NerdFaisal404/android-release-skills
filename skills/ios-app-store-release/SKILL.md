---
name: ios-app-store-release
description: Run a whole iOS App Store release, from RevenueCat setup through TestFlight to App Review. Use when the user says "start iOS release", asks what is pending for an App Store launch or update, resumes one, or wants App Store Connect filled in and submitted through Chrome.
license: MIT
---

# iOS App Store Release

Find what is pending, show the list, then finish it one step at a time in the project and in the user's signed-in Chrome. For only a local build, device install or TestFlight upload, use `ios-testflight-release`.

Run commands from the app repository, with the full path to this skill's script in place of `<skill>`:

```sh
python3 <skill>/scripts/ios_release.py plan
```

`scan`, `start`, `plan`, `record` and `ipa` below are its subcommands; `--help` lists the options.

## Start: show the pending list

1. Read the project's agent instructions and release notes. Run `scan`, then `plan`. The plan reads `.release/ios-state.json`, so a resumed release continues where it stopped.
2. Connect to Chrome and read the live state, changing nothing. Follow [Connect to Chrome](references/app-store-connect.md#connect-to-chrome) and [Read the live state](references/app-store-connect.md#read-the-live-state). If Chrome is not connected yet, send the list anyway from the project alone, ask for the connection in it, and read the live state as soon as it works.
3. Run `start --bundle-id … --version …`. Add `--build` once you have seen the uploaded builds: the next number is the highest + 1. Record every step the live pages prove finished. The live page wins when it disagrees with the ledger.
4. Show the user the list in this shape, in their language:

```text
<App> <version> (<build>): iOS release

Finished: <short list>
I will do now:
 1. …
Next, after <Chrome, your answer or TestFlight>:
 2. …
You will do:
 • <step>: <when it comes up>
I need from you: <only what you could not find>
```

Use one line per stage, and name single steps only where the user acts or something is wrong.

Put every question you can foresee in this message, each with your recommendation. Skip what the project and accounts already answer:

- What the app sells, the price, and what it unlocks.
- Countries to leave out. Recommend leaving out mainland China for a first release, because it asks for extra documents, and France when the app bundles its own encryption and has no French declaration.
- For a new app record: store name, primary language, bundle ID and SKU. The last two are permanent, so question a placeholder such as `com.example.…`.
- Signing team, Git remote, or a public place for the privacy policy, when missing.

Then start on everything that does not depend on an answer.

**Done when** every step in `plan` is recorded or on the list, and the user has seen it.

## Who does what

Starting the release covers: work on a release branch, commits and pushes to it, creating the app record once the user has confirmed its permanent values, creating the agreed product in App Store Connect and RevenueCat, building, signing, uploading to the existing internal TestFlight group, and saving drafts.

Stop and hand over at these points. Continue with independent work while you wait, and record the step as `waiting`.

| Moment | The user |
| --- | --- |
| Password, two-step code, captcha | Types it |
| Agreements, tax, banking, EU trader status | Decides and completes it |
| Encryption answer | Confirms it, after you recommend one with the reason |
| New testers or groups | Approves them |
| TestFlight purchase and Restore | Does it on their phone |
| Publishing App Privacy, submitting to App Review, releasing | Says yes to the final summary |

Keep `.p8` files, `sk_` keys, passwords and webhook URLs out of chat, logs and Git. Use other apps in the account as read-only references.

## Work through the stages

Take the `NEXT` step from `plan`, verify its result, and `record` it with a date-stamped page or file as evidence. Report progress in one line per finished stage. Run independent work, such as listing copy and screenshots, in parallel when subagents are available. Keep one agent in charge of the browser and one of the simulator.

### 1. Audit

Create a release branch from the up-to-date main branch. Look at uncommitted work before touching it. Confirm the agreements: a paid app or any in-app purchase needs the Paid Apps agreement **Active**.

### 2. Purchases and RevenueCat

Inspect what the build really sells and record `purchase:model`. For a free app, record it as `not_applicable` with the reason; the purchase steps then close themselves. Otherwise follow [Store setup](references/revenuecat-ios.md#store-setup). Create the product early, because a new one takes time to return a price.

### 3. App code

Follow [App code](references/revenuecat-ios.md#app-code) for purchases. Publish a privacy policy that describes what this build sends, to whom, and how to request deletion. Run the analyzer and the tests the change can affect, scan the diff for secrets, commit and push. Run the full suite once before the release build.

### 4. Simulator

Check first launch, main flow, Home Screen icon, and each shipped language. With purchases, also check the paywall, price, Restore with nothing to restore, and that Buy opens Apple's sign-in window. A sandbox purchase may fail in the simulator after a correct password, so test the purchase itself in TestFlight.

### 5. TestFlight

1. Build, export and upload with `ios-testflight-release`. Between export and upload, run `ipa <file> --team <id> --record`, adding `--revenuecat` when the app uses it. Resolve every `FAIL` and read every `WARN`.
2. Settle the [encryption question](references/app-store-connect.md#encryption).
3. Have the user complete [the TestFlight purchase and Restore](references/revenuecat-ios.md#test-in-testflight).

### 6. Store assets

Use `rankwell-store-listing` for copy and `localized-store-assets` for screenshots when installed. Reuse assets that still match this build. Every claim must be true in this build, and paid features are marked as paid. Look at each image at full size. Capture the paywall, with price and Buy button, for the purchase review.

### 7. App Store Connect draft

Fill in each page in [Complete the draft](references/app-store-connect.md#complete-the-draft). After each save, reload and read the values back. A step is done when the reloaded page shows it.

### 8. Submit and release

1. Send one summary: version and build, price, countries, languages, App Privacy answers, encryption answer, review contact, release option, tests passed, and what was not tested. Name each declaration made in the user's name. Ask whether to publish the privacy answers and submit.
2. After a yes, follow [Submit](references/app-store-connect.md#submit). Confirm the version **and** the first purchase are in the same submission and show **Waiting for Review**.
3. After Apple's decision: on approval, release when the user says so, then check the store page and a real purchase. On rejection, read Apple's message, fix the cause, and run `start` with a new build number if the binary changes.

## Handoff

Run `plan` and report from it: the live status, build, product and price, what the user must do next, and what was not tested. Close the browser tabs you opened. Ask before committing `.release/`.
