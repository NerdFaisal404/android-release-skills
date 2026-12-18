# Android Release Skills

Three [Agent Skills](https://agentskills.io/specification) for preparing a new Android app for Google Play with Codex or Claude Code. Use them together for a first launch or install only the skills you need.

| Skill | What it covers |
| --- | --- |
| [`google-play-release`](skills/google-play-release/SKILL.md) | Verify the signed Android App Bundle, prepare Play declarations and reviewer access, and stage or replace a production release. Submit it and verify its status when authorized. |
| [`localized-store-assets`](skills/localized-store-assets/SKILL.md) | Check the phone and tablet layouts, capture real app screens, localize listing copy and artwork, and verify the export. Includes optional App Store asset preparation. |
| [`revenuecat-android`](skills/revenuecat-android/SKILL.md) | Connect Google Play to RevenueCat, map subscriptions or one-time purchases to entitlements, and verify checkout and restore on a Play-installed test build. |

## Example from a Google Play release

These listing assets were prepared for the first Android release of **Purrwheel Express**. The phone and tablet captures show the app’s English UI. Localized store headlines appear in English (U.S.), Turkish, and Modern Standard Arabic.

| Phone | Tablets |
| :---: | :---: |
| <a href="examples/screenshots/purrwheel-phone-en-us.png"><img src="examples/screenshots/purrwheel-phone-en-us.png" width="192" alt="Purrwheel Express phone screenshot showing the first cat puzzle and its rotating seats"></a><br>English (U.S.) · Phone | <a href="examples/screenshots/purrwheel-tablet-7in-tr.png"><img src="examples/screenshots/purrwheel-tablet-7in-tr.png" width="300" alt="Turkish Google Play artwork showing a completed cat puzzle on a 7-inch tablet"></a><br>Turkish · 7-inch tablet<br><a href="examples/screenshots/purrwheel-tablet-10in-ar.png"><img src="examples/screenshots/purrwheel-tablet-10in-ar.png" width="300" alt="Arabic Google Play artwork showing the daily cat puzzle on a 10-inch tablet"></a><br>Arabic · 10-inch tablet |

The release added a one-time ticket for the paid stations. A no-charge purchase succeeded on an earlier internal build. Signed build 1.0.1 (4) was installed from the internal track on the existing signed-in emulator and restored that test purchase. [Google Play Billing testing](https://developer.android.com/google/play/billing/test)

The submission included private instructions for a demo with separate progress and access to the paid stations. On the Play-installed candidate, an invalid credential was rejected, a valid credential opened a paid Mirror Lake puzzle, and ending the demo returned the app to regular play. The release used no promo codes. [Google Play reviewer access requirements](https://support.google.com/googleplay/android-developer/answer/15748846)

The older closed-test draft was discarded before build 4 was submitted to Production. The recorded status at handoff was **In review**, with automated checks still running. A full rollout was selected for 177 named markets plus Rest of World. Managed publishing was off, so approval would trigger publishing automatically. [Pre-review checks](https://support.google.com/googleplay/android-developer/answer/14807773) · [Review and publishing](https://support.google.com/googleplay/android-developer/answer/9859654)

## Install

Run these commands from your app repository with a version of GitHub CLI that includes `gh skill install`.

**Codex**

```sh
for skill in google-play-release localized-store-assets revenuecat-android; do
  gh skill install NerdFaisal404/android-release-skills "$skill" --agent codex --scope project || break
done
```

**Claude Code**

```sh
for skill in google-play-release localized-store-assets revenuecat-android; do
  gh skill install NerdFaisal404/android-release-skills "$skill" --agent claude-code --scope project || break
done
```

For manual installation, clone this repository and copy each complete folder from `skills/` into your app’s `.agents/skills/` for Codex or `.claude/skills/` for Claude Code. Keep the supporting files beside each `SKILL.md`. For installation across projects, use `--scope user` with GitHub CLI. [GitHub CLI install reference](https://cli.github.com/manual/gh_skill_install) · [Codex skills](https://developers.openai.com/codex/skills) · [Claude Code skills](https://code.claude.com/docs/en/skills)

## Run a first release

Start a session in the app repository. In Codex, invoke `$google-play-release`. In Claude Code, invoke `/google-play-release`. Start with the [first-release prompt](examples/first-release.md) to coordinate all three skills.

The release skill can prepare local artifacts, save a Play Console draft, or submit an authorized release. Specify the track, markets, and highest action you authorize. If the current app is already published, give the agent enough context to identify its existing store record and signing identity.

The RevenueCat skill supports both an app shipping monetization and an initial free build with purchases disabled. Provide product and entitlement IDs when they already exist. Use your authorized credential storage and signed-in tools for store account work.

The handoff includes the bundle and asset paths, supported devices, localization gaps, tested features, and the observed Play Console status. For a first production release, the handoff also identifies whether approval can trigger publishing automatically.

## License

The skills and supporting code use the [MIT license](LICENSE). The Purrwheel Express artwork remains the app publisher’s property.
