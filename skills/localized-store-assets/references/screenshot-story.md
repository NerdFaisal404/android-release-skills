# Screenshot story and listing flow

Store screenshots are ads built from real screens. Each one sells one idea at thumbnail size, and the set follows the store's wording rules. This flow combines the slot strategy from Eronred's [aso-skills](https://github.com/Eronred/aso-skills) (`screenshot-optimization`) with the copy and layout rules from Parth Jadhav's [app-store-screenshots](https://github.com/ParthJadhav/app-store-screenshots), both MIT. Where they disagree with a store policy, the policy wins.

```mermaid
flowchart LR
    Copy["Listing copy and keywords<br>(rankwell-store-listing)"] --> Plan["screenshot-plan.json"]
    QA["Verified screens<br>(device QA)"] --> Capture["store_capture.sh"]
    Capture --> Plan
    Plan --> Check["shot_plan.py"]
    Check -->|FAIL| Plan
    Check --> Render["render_shots.py"]
    Render --> Review["Review/ sheets at thumbnail size"]
    Review -->|weak slide| Plan
    Review --> Pack["assets_check.py, then upload"]
```

## 1. Capture

Capture the screens the plan needs from the verified build on the intended device group. Run `scripts/store_capture.sh --demo on` once, navigate to each screen, and save it with `--name <id>`. End with `--demo off`. Capture each platform natively. Seed sample data locally, and keep paywalls, sign-in, permission prompts and personal data out of the frames. A widget or board still from the app's own test harness is acceptable for a close-up slide when the plan says where it came from. Set `"trim": true` on that slide to crop its empty margin.

## 2. Plan the story

Write `screenshot-plan.json` in the app repository, starting from [screenshot-plan.example.json](screenshot-plan.example.json). Paths are relative to the plan.

```json
{
  "app": "Mind Mix Arcade", "build": "1.4.0 (21), Pixel 8 emulator API 35", "category": "game",
  "locales": ["en-US"], "keywords": {"en-US": ["brain puzzles", "logic", "word"]},
  "font": "fonts/Display.ttf",
  "theme": {"background": ["#FFF4D9", "#FFCF5C"], "text": "#1D1A2C", "accent": "#5B3FD1", "matte": "#FFF9ED"},
  "stores": {"google-play": ["phone", "tablet-10in"], "app-store": ["iphone-6.9"]},
  "listing_copy": {"google-play": "listing/play/{locale}", "app-store": "listing/apple/{locale}"},
  "feature_graphic": {"headline": {"en-US": "Eight puzzle games"}, "emphasis": {"en-US": "puzzle"},
                      "art": "art/worlds.png", "alt": {"en-US": "Six illustrated puzzle worlds"}},
  "slides": [
    {"id": "journey", "kind": "journey", "layout": "hero", "capture": "captures/{group}/journey.png",
     "eyebrow": {"en-US": "8 GAMES · 6 WORLDS"}, "headline": {"en-US": "Brain puzzles\nfor every break"},
     "emphasis": {"en-US": "puzzles"}, "alt": {"en-US": "Journey map with numbered puzzle stops"}}
  ]
}
```

`capture` accepts `{group}`, `{locale}` and `{store}`, or an object keyed by device group. `kind` describes the screen (`gameplay`, `journey`, `reward`, `paywall`, `login`, and so on). `layout` is `hero` (a tall capture bleeds off the bottom), `caption-top`, `caption-bottom` or `split`. Landscape canvases always use `split`. Optional per-slide keys are `background`, `matte`, `trim` and `stores`. Add `"sizes": {"group": [w, h]}` for a group or orientation the defaults lack. The default sizes are Play phone 1080 × 1920, Play tablets 1920 × 1080, iPhone 6.9" 1320 × 2868, iPhone 6.3" 1206 × 2622 and iPad 13" 2064 × 2752.

| Slot | Job | Rule |
| --- | --- | --- |
| 1 | The hook: what the app does and why it matters | Show the core experience. Never a splash, sign-in, settings, onboarding or paywall screen. |
| 2–3 | Core value | The two strongest benefits. Together with slot 1, these slots appear in search results and decide most installs. |
| 4+ | One feature per slide | Order by importance. A game shows real gameplay on at least three slides. |
| Last | Range or reward | A collection, progress or the variety of content. Not another single-feature slide. |

**Copy.** One idea per headline. Use 3–6 short, common words on one or two lines, with up to five words a line. Write the benefit, not the feature name. Pick one emphasis word for the accent color. For each slide, consider three options: picture the moment, state the outcome, or name the pain the app removes. Localize the meaning rather than translating literally, and recheck line breaks in every locale.

**Look.** Use the app's own display font and palette. Choose a designed background, never plain white. Vary the layout from slide to slide and switch backgrounds once or twice for rhythm. Keep the capture dense and the space around it sparse.

## 3. Store rules the checker applies

| | Google Play | App Store |
| --- | --- | --- |
| Count | Phone 2–8. Tablets up to 8, at least 4 recommended. To qualify for recommendations, apps need at least 4 slides at 1080 px or more, and games need at least 3 that show gameplay. | 1–10 per size |
| Caption area | Taglines take up no more than 20% of the image. The renderer measures this per image. | No fixed limit. Large, high-contrast plain text reads best in search results. |
| Wording | No ranking, award, popularity or price claims ("best", "#1", "top", "new", "free", "sale", "million downloads"), calls to action ("download now", "play now"), store badges or names, or time-sensitive text | Avoid pricing and other platforms' names. Show the app in use. |
| Frames | Device imagery is discouraged, so the renderer uses a bezel-free rounded card. | Apple's bezels are licensed for Apple platforms only, and the renderer does not use them. |
| Search | Screenshots are not a search field. Put keywords in the title, short description and full description, and keep alt text descriptive (140 characters or fewer). | Industry tests since June 2025 suggest caption text in the first slots is read as keyword metadata. Apple has not confirmed this. Put one target phrase per caption in slots 1–3 without stuffing. |

Sources: [Play preview assets](https://support.google.com/googleplay/android-developer/answer/9866151) · [Play metadata policy](https://support.google.com/googleplay/android-developer/answer/9898842) · [App Store screenshot specifications](https://developer.apple.com/help/app-store-connect/reference/app-information/screenshot-specifications/) · [Appfigures on caption indexing](https://appfigures.com/resources/guides/app-store-algorithm-update-2025). Wording rules are checked in English. Review other locales by hand.

## 4. Check, render and review

```sh
python3 scripts/shot_plan.py screenshot-plan.json
python3 scripts/render_shots.py screenshot-plan.json --out store-pack
python3 scripts/assets_check.py store-pack
```

`render_shots.py` needs Pillow and stops on any plan `FAIL`. It writes numbered PNGs without alpha, Play alt text, the feature graphic, the listing copy named in the plan, a `START-HERE.md` when none exists, and `Review/<store>-<locale>-<group>.png`. Open each review sheet at search-result size. Can you read every headline and tell what the app does within a second? If not, shorten the headline, pick a larger capture or change the layout, then render again. Keep `Review/` out of the upload ZIP. Right-to-left locales need Pillow built with libraqm, and the renderer fails those locales without it.
