---
name: localized-store-assets
description: Prepare, localize, and verify Google Play listing copy, icons, feature graphics, and real phone or tablet screenshots. Use for store asset packs and authorized Play Console listing updates, with optional Apple App Store assets when requested.
license: MIT
---

# Localized store assets

Prepare assets for the app, build, stores, languages, and device groups the user requested. For current rules, choose the relevant official references before export. Use the format tables and ZIP layout in [store-formats.md](references/store-formats.md).

## Match the build and capture the app

1. Identify the release build or variant, its package or bundle ID, the features actually reachable, the configured in-app products, the shipped UI languages, and supported device groups. State the intended build in the handoff. Keep promotional claims consistent with the distribution build. If checkout or entitlement is unavailable in that build, feature the experience users can actually access. When both free and paid asset sets are requested, identify the matching build and mark paid content clearly where the store permits it.
2. Use the supplied screenshot and localization tools or the project’s existing capture workflow when suitable. Run one active capture device or simulator at a time. Capture real screens with the app’s own branding and locally seeded or approved sample data. Check frames for personal information, notifications, debug overlays, and sandbox purchase UI before export.
3. Verify the actual window and layout for each supported device group. On tablets, try supported portrait and landscape states and a narrow or resized window when applicable. If the layout clips or wastes space, compare window dimensions in logical units, insets, orientation declarations, and breakpoint decisions. Check scroll reachability, focus, and large text where relevant. Distinguish app layout from platform letterboxing and a mismatched export artboard. If UI fixes are in scope, fix the affected layout in the app and repeat the capture there. Otherwise report the gap before advertising the device experience.
4. Use an export orientation that fits the native capture. Keep the UI large enough to read at listing size and preserve aspect ratio. Review the rendered images upright even when the source image carries rotation metadata. Put the most representative actions first and keep marketing overlays short. Use only artwork the user owns or is authorized to use.

## Localize the listing and verify the deliverable

- Translate listing fields, benefit headlines, and Play alt text for the requested languages. Use actual localized UI where the app supports it. For missing UI translations, leave the real capture in its supported language and record the fallback in the listing handoff. In Arabic, check shaping, alignment, bidirectional punctuation, and mixed-script names or numbers. Verify RTL layout on a device with that language when the app supports it.
- Save final text in separate UTF-8 files. Measure exactly what will be pasted, including whitespace. Use the optional local [listing copy checker](scripts/check_listing_copy.py) for character and byte limits. Confirm any borderline field against the current console rules.
- Verify images through decoded format, dimensions, opacity or alpha as required, color profile, byte size, group count, ordering, and a visual review at thumbnail scale. Match alt text to the final image numbers. Write a `START-HERE.md` with the build/locale/device mapping, any capture fallbacks, upload order, and outstanding requirements. Test ZIP integrity and compare its inventory with the intended deliverables before handing it off.

## Save in Play Console only when authorized

1. Confirm the developer account, app record, destination listing, and locale. The main listing can appear across tracks. Check existing localizations and preserve any content outside the authorized update.
2. Enter the listing fields for one locale, then upload its icon and feature graphic as appropriate. Upload one screenshot device group at a time from an image-only folder. Wait for its images to finish processing and attach to the listing before moving to the next group. Inspect thumbnails and verify the displayed order. If the Asset Library inserts images in processing order and direct reordering is unavailable, identify the exact locale and device assets by filename. Detach and reattach them in sequence within the authorized draft while preserving the shared library entries. Fill alt text where the console exposes a field.
3. Save the authorized listing draft and reopen it. Verify the locale, field values, screenshot count and order, and any remaining processing or fallback. Diagnose stuck uploads from the live state and retry only the missing or failed assets. Record the observed state and anything blocked. Submitting changes for review, publishing, or changing release tracks needs separate authorization.

Apple asset preparation follows the Apple section in [store-formats.md](references/store-formats.md). For Apple signing, uploads, or console edits, follow the user’s separate release workflow.
