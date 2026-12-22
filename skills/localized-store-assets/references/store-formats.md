# Store formats and handoff

Recheck the current official pages and the destination upload controls for each release. The dimensions below are practical exports for phone and tablet listings. Special device categories and future console versions can have different requirements.

## Google Play

| Asset | Current requirements and practical export |
| --- | --- |
| App icon | 512 × 512, 32-bit PNG with alpha, sRGB, up to 1024 KB. Supply the full square for Play masking and shadows. This is a listing asset separate from the installed launcher icon. |
| Feature graphic | 1024 × 500, JPEG or 24-bit PNG without alpha. |
| Phone screenshots | 2–8 screenshots in the phone section, each up to 8 MB. JPEG or 24-bit PNG without alpha. Google lists 320–3840 pixels per side and a maximum standard phone/tablet aspect ratio of 2.3:1. Prefer 1080 × 1920 portrait or 1920 × 1080 landscape when they fit the actual UI. |
| 7-inch and 10-inch tablet screenshots | Up to 8 per device group. Google’s large-screen guidance calls for at least 4, 16:9 or 9:16, and dimensions in the documented 1080–7680 range. The same page also lists a 3840-pixel general maximum, so 1920 × 1080 landscape or 1080 × 1920 portrait avoids the overlapping thresholds. Use the matching upload section and keep text away from clipping zones. |
| Alt text | Write concise localized descriptions of what each icon, feature graphic, and numbered screenshot conveys. Keep each to 140 characters or fewer and paste where supported. |
| Screenshot content | Taglines take up no more than 20% of the image. Avoid ranking, award, popularity, or price claims, calls to action, store badges, and time-sensitive text. Device imagery is discouraged. Games show the in-game experience. For recommendations, apps need at least four 1080 px screenshots and games at least three. [screenshot-story.md](screenshot-story.md) covers the checks. |

Use the official [Play preview asset requirements](https://support.google.com/googleplay/android-developer/answer/9866151) and [Play icon design specifications](https://developer.android.com/distribute/google-play/resources/icon-design-specifications).

When the native tablet capture and upload slot have different aspect ratios, fit the complete native frame into the approved canvas with padding. Keep the real UI visible and undistorted.

List the app name, short description, and full description separately. The respective limits are 30, 80, and 4000 characters. Review claims, copy, and artwork against the metadata policy, including pricing, testimonials, ranking, and unauthorized branding. [Play listing setup and text limits](https://support.google.com/googleplay/android-developer/answer/9859152) · [Play metadata policy](https://support.google.com/googleplay/android-developer/answer/9898842)

For requested US English, Turkish, and Arabic additions, Play uses `en-US`, `tr-TR`, and `ar`. Store metadata locales and languages available inside an app are independent. Play may show default-language graphics when only the listing text is translated. [Play translations and supported locales](https://support.google.com/googleplay/android-developer/answer/9844778?hl=en-GB)

## Apple App Store, when requested

- Screenshots use JPEG or PNG without transparency or an alpha channel. App Store Connect permits 1–10 per device size. Match an exact accepted size and orientation. Examples include 1206 × 2622 for iPhone with Dynamic Island medium, 1320 × 2868 for Dynamic Island large, and 2064 × 2752 for 13-inch iPad portrait. Reverse the dimensions for the corresponding landscape slot. Check mandatory slots for the app’s device support and SDK. When the UI is consistent, confirm which sizes App Store Connect can scale automatically. [Apple screenshot sizes](https://developer.apple.com/help/app-store-connect/reference/app-information/screenshot-specifications/) · [Screenshot upload and sizing](https://developer.apple.com/help/app-store-connect/manage-app-information/upload-app-previews-and-screenshots/)
- Use original branding for the 1024 × 1024 iOS/iPadOS icon design. If preparing a standalone artwork master for a conventional flat asset catalog, a square opaque sRGB PNG is a practical export. Follow the project’s actual asset catalog or layered Icon Composer workflow for the built icon. The artwork in the pack supports that build workflow. [Apple app icon specifications](https://developer.apple.com/design/human-interface-guidelines/app-icons)
- App name 2–30 characters, subtitle up to 30, promotional text up to 170, full description up to 4000, and keywords up to **100 UTF-8 bytes**. Use comma-separated search terms of at least three characters, including spaces within a phrase if needed. Avoid unrelated keywords and third-party app or company names. Measure the final keyword string with `len(value.encode("utf-8"))`, including commas and spaces. [App information](https://developer.apple.com/help/app-store-connect/reference/app-information/app-and-compliance-information/) · [Version metadata](https://developer.apple.com/help/app-store-connect/reference/app-information/platform-version-information/)
- For the US English, Turkish, and Arabic Apple metadata mentioned above, the App Store Connect API locale codes are `en-US`, `tr`, and `ar-SA`. Verify the actual language picker if using the UI. [App Store locale codes](https://developer.apple.com/documentation/appstoreconnectapi/managing-metadata-in-your-app-by-using-locale-shortcodes)

## Pack layout

Use the same naming in an extracted upload folder and the ZIP. Include only the requested stores and locales. Keep a single numbered sequence per device group. The following example uses PNG, which makes the intended alpha and color checks straightforward.

```text
START-HERE.md
Google-Play/
  Shared/App-Icon.png
  <locale>/
    Feature-Graphic.png
    Feature-Graphic-Alt-Text.txt
    App-Icon-Alt-Text.txt
    Listing-Copy/{App-Name,Short-Description,Full-Description}.txt
    Screenshots/<device-group>/{01,02,...}.png
    Screenshot-Alt-Text/<device-group>/{01,02,...}-Alt-Text.txt
App-Store/
  Shared/App-Icon.png
  <locale>/
    Listing-Copy/{App-Name,Subtitle,Promotional-Text,Full-Description,Keywords}.txt
    Screenshots/<device-group>/{01,02,...}.png
```

For multiple build variants, place a complete, separately identified store tree under each variant directory. Include optional Apple fields or other requested deliverables only when applicable. State which set goes with which build, the real device/view used for each group, and any UI locale fallback. Keep screenshot upload folders image-only even when adjacent alt files are provided. If console assets with generic names are hard to distinguish, use a locale and device prefix such as `ar-10in-01.png` on the upload copies.

Record the date and source for limits in the handoff. Run `python3 scripts/check_listing_copy.py google-play <path-to-Listing-Copy>` or `python3 scripts/check_listing_copy.py app-store <path-to-Listing-Copy>` from the skill directory for each locale. The helper reads exact UTF-8 text and checks lengths. Review required localizations against the user’s scope and the destination UI. Use a decoder or image inspection tool for file format, dimensions, color profile, alpha, and byte size. Inspect every locale at thumbnail scale. Check the ZIP with `python3 -m zipfile -t <archive.zip>` and compare paths and counts to the staged package. Keep signing keys, test data, and intermediate captures outside the ZIP.
