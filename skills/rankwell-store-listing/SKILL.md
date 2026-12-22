---
name: rankwell-store-listing
description: Research, draft, validate, or update Apple App Store and Google Play listing copy with Rankwell. Use for app titles, subtitles, descriptions, App Store keywords, Play Console tags, and localized store metadata.
license: MIT
---

# Store listings with Rankwell

Use Rankwell first when its MCP tools are available. Drafting produces copy for review. Apply a store change only when the user approves the exact plan for the intended listing.

## 1. Confirm the listing and the build

- Identify the store, bundle ID or package name, build or variant, target markets, listing locales, and the requested fields. For Google Play, identify the main or named custom listing. A storefront country for research can differ from the listing language.
- Read the app's release notes, verified QA evidence, or shipped feature set. Base the copy on the actual first-use experience, supported languages, and purchase access for that build. Verify claims that affect the copy before using them.
- Reuse existing project metadata as the working draft. When file updates are requested, follow the project's existing listing folders and naming.
- Use Rankwell's `list_apps` to match the exact app, then `listing_live` for Apple or `play_listing_live` for the Google Play main listing when credentials are configured. Otherwise use the user-supplied or public listing for the correct locale and identify any draft fields you could not read. For a new listing, start from the release brief.

## 2. Research and write for each store

| Store | Research | Deliverable |
| --- | --- | --- |
| Apple App Store | Use `keyword_ideas`, `keyword_score`, and `market_check` for the target storefront. For a tracked app, check `keyword_ranks` before replacing terms that already perform well. Label autocomplete popularity as a proxy and observed positions with their source, storefront, and date. | Name 2–30 characters, subtitle up to 30, description up to 4,000, and comma-separated keywords up to 100 UTF-8 bytes. Choose relevant search terms for the name or subtitle and use the keyword field for additional terms of at least three characters. Write the description for customers. |
| Google Play | Use the verified app experience and relevant Play listings in the target market. Rankwell's Google demand signal comes from web search. Record a Play keyword position only when a separate source provides it with a market and observation date. | Title up to 30 characters, short description up to 80, and full description up to 4,000. Place relevant terms naturally. When tags are requested, propose up to five available Play Console tags that describe the core experience and give the reason for each. |

Localize search terms and copy for each market. Preserve the product meaning and brand, and keep claims consistent with the features available in the target build. Explain which evidence influenced the draft and which decisions relied on editorial judgment. [Apple app information](https://developer.apple.com/help/app-store-connect/reference/app-information/app-and-compliance-information/) · [Apple version metadata](https://developer.apple.com/help/app-store-connect/reference/app-information/platform-version-information/) · [Google Play listing setup](https://support.google.com/googleplay/android-developer/answer/9859152) · [Google Play metadata policy](https://support.google.com/googleplay/android-developer/answer/9898842)

Play tags are selected in **Store settings → App category → Manage tags**. Treat suggestions as provisional until the exact labels are confirmed in the console for that app. [Google Play categories and tags](https://support.google.com/googleplay/android-developer/answer/9859673)

## 3. Validate and hand off

- For a registered app, use `listing_check` with the Apple fields `name`, `subtitle`, `description`, and `keywords`, or `play_listing_check` with `title`, `short_description`, and `full_description`. Send only the requested fields and verify that the check used the intended baseline when editing existing copy. Fix issues and recheck the exact text to be pasted.
- If Rankwell or the app record is unavailable, finish the draft using the facts and public evidence available. Check the final character counts and Apple keyword UTF-8 byte count locally. For a full upload pack, use the copy checker and file layout in the `localized-store-assets` skill if installed. Mark unavailable ranking, private listing data, and unverified tags in the handoff.
- Deliver the approved or proposed text by store and locale with field counts, tag status, and any missing evidence. When screenshots are in scope, pass the chosen target keywords per locale to the `keywords` field of `localized-store-assets`' screenshot plan, and pass the saved copy folders to its `listing_copy` field. For updates, include the current and proposed values for changed fields when the current copy is available.

## 4. Apply and verify when authorized

1. For Apple, use `plan_listing` for one locale or `plan_listing_languages` for several. If the fields need an editable version and none exists, use the separate `plan_create_version` flow when authorized. For the Google Play main listing, use `play_plan_listing` per locale. Pass the exact requested fields so a saved draft cannot add unrelated changes.
2. Show the plan and obtain approval before `apply_plan`. If the store state changed, present the refreshed plan for approval. For tag changes and custom listings, show the proposed changes and use the authorized Play Console workflow. Reopen the intended destination and verify the saved values, locale, and review or publication state.
3. When measurement is requested, capture a baseline before the change and start the comparison once it is live. Use comparable Rankwell iOS ranking or conversion data, or Play Console listing performance for Google Play. Report the market, date windows, and metric so the result can be checked. [Play listing performance](https://support.google.com/googleplay/android-developer/answer/9859173)
