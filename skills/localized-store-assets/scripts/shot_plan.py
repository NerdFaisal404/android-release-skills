#!/usr/bin/env python3
"""Check a screenshot plan before rendering it. See references/screenshot-story.md.

  shot_plan.py <screenshot-plan.json> [--json]

Standard library only. Checks the story (slot 1, layout rhythm, gameplay count),
the copy (one idea, short lines, emphasis word, store wording rules, alt text),
App Store caption keywords, and that every capture exists and is large enough.
Prints one PASS/FAIL/WARN line per finding and a summary; exit 1 on any FAIL.
Wording rules are checked in English only; other locales get a WARN to review.
"""

import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from assets_check import Report, image_info  # noqa: E402

GROUPS = {
    "google-play": {"phone": (1080, 1920), "tablet-7in": (1920, 1080), "tablet-10in": (1920, 1080)},
    "app-store": {"iphone-6.9": (1320, 2868), "iphone-6.3": (1206, 2622), "ipad-13": (2064, 2752)},
}
LAYOUTS = {"hero", "caption-top", "caption-bottom", "split"}
NOT_A_HOOK = {"login", "signup", "splash", "settings", "paywall", "onboarding", "permission"}
PLAY_BANNED = [
    (r"\b(best|top|new|#\s?1|no\.?\s?1|number one)\b", "ranking or novelty claim"),
    (r"\b(free|discount|sale|\d+\s?% off|price)\b|[$€£₹৳]", "price claim"),
    (r"\b(award|winner|rated|\d+\s?(k|m|million|thousand)\+?\s+(downloads|players|users))\b", "award or popularity claim"),
    (r"\b(download|install|play|try|get it)\s+(it\s+)?now\b", "call to action"),
    (r"\b(google play|play store|app store)\b", "store badge or name"),
]
TIME_SENSITIVE = r"\b(20\d\d|today only|limited time|this week|ends soon)\b"
APPLE_WARN = [(r"\b(free|discount|sale|price)\b|[$€£₹৳]", "pricing in a caption"),
              (r"\b(google play|play store|android)\b", "another platform's name")]


def text_for(field, locale, fallback=""):
    if isinstance(field, dict):
        return field.get(locale, fallback)
    return field if isinstance(field, str) else fallback


def words(text):
    return [w for w in re.split(r"\s+", text.strip()) if re.search(r"\w", w)]


def capture_path(slide, store, group, locale, base):
    raw = slide.get("capture")
    if isinstance(raw, dict):
        raw = raw.get(group) or raw.get(store)
    if not raw:
        return None
    return base / raw.replace("{group}", group).replace("{locale}", locale).replace("{store}", store)


def slides_for(plan, store):
    return [s for s in plan.get("slides", []) if store in s.get("stores", [store])]


def check(plan, base, report):
    locales = plan.get("locales") or []
    stores = plan.get("stores") or {}
    category = plan.get("category", "app")
    if not locales:
        report.add("FAIL", "plan", "no locales")
    if not stores:
        report.add("FAIL", "plan", "no stores; add google-play and/or app-store device groups")
    for store, groups in stores.items():
        for group in groups:
            if group not in GROUPS.get(store, {}) and group not in plan.get("sizes", {}):
                report.add("FAIL", f"{store}/{group}", "unknown device group; add its size under \"sizes\"")
    ids = [s.get("id", "") for s in plan.get("slides", [])]
    if len(set(ids)) != len(ids) or "" in ids:
        report.add("FAIL", "slides", "every slide needs a unique id")

    for store, groups in stores.items():
        slides = slides_for(plan, store)
        n = len(slides)
        if store == "google-play":
            if "phone" in groups and not 2 <= n <= 8:
                report.add("FAIL", store, f"{n} slides; Play phone needs 2-8")
            if any(g.startswith("tablet") for g in groups) and n > 8:
                report.add("FAIL", store, f"{n} slides; Play tablets allow up to 8")
            need = 3 if category == "game" else 4
            shown = sum(s.get("kind") == "gameplay" for s in slides) if category == "game" else n
            if shown < need:
                what = "gameplay slides" if category == "game" else "slides"
                report.add("WARN", store, f"{shown} {what}; Play recommendations ask for at least {need}")
        elif store == "app-store" and not 1 <= n <= 10:
            report.add("FAIL", store, f"{n} slides; App Store allows 1-10")
        if slides and slides[0].get("kind") in NOT_A_HOOK:
            report.add("FAIL", f"{store}/01", f"slot 1 shows a {slides[0]['kind']} screen; lead with the core experience")
        for i, s in enumerate(slides):
            if s.get("kind") == "paywall":
                report.add("WARN", f"{store}/{i + 1:02d}", "paywall screen; show what buyers get instead")
            if i and s.get("layout") == slides[i - 1].get("layout"):
                report.add("WARN", f"{store}/{i + 1:02d}", "same layout as the previous slide; vary the rhythm")

    english = [loc for loc in locales if loc.lower().startswith("en")]
    for loc in locales:
        if loc not in english:
            report.add("WARN", loc, "store wording rules are checked in English only; review this locale by hand")

    for i, s in enumerate(plan.get("slides", [])):
        where = f"slide {i + 1:02d} {s.get('id', '')}".strip()
        if s.get("layout", "caption-top") not in LAYOUTS:
            report.add("FAIL", where, f"layout must be one of {', '.join(sorted(LAYOUTS))}")
        slide_stores = [st for st in stores if st in s.get("stores", [st])]
        for loc in locales:
            head = text_for(s.get("headline"), loc)
            if not head.strip():
                report.add("FAIL", f"{where} {loc}", "missing headline")
                continue
            check_copy(head, text_for(s.get("eyebrow"), loc), text_for(s.get("emphasis"), loc),
                       slide_stores, loc in english, f"{where} {loc}", report)
            if "google-play" in slide_stores:
                alt = text_for(s.get("alt"), loc).strip()
                if not alt:
                    report.add("WARN", f"{where} {loc}", "missing Play alt text")
                elif len(alt) > 140:
                    report.add("FAIL", f"{where} {loc}", f"alt text {len(alt)}/140 characters")
        check_captures(s, slide_stores, stores, locales, plan, base, where, report)

    fg = plan.get("feature_graphic")
    if "google-play" in stores:
        if not fg:
            report.add("WARN", "feature_graphic", "no Play feature graphic planned")
        else:
            for loc in locales:
                head = text_for(fg.get("headline"), loc)
                check_copy(head, "", text_for(fg.get("emphasis"), loc), ["google-play"],
                           loc in english, f"feature graphic {loc}", report, lines=2)
            art = fg.get("art")
            if art and not (base / art).exists():
                report.add("FAIL", "feature graphic", f"art not found: {art}")
    check_keywords(plan, report)


def check_copy(head, eyebrow, emphasis, stores, english, where, report, lines=3):
    rows = [r for r in head.split("\n") if r.strip()]
    total = words(head)
    if len(rows) > lines:
        report.add("WARN", where, f"{len(rows)} lines; keep headlines to {lines - 1}-{lines}")
    if any(len(words(r)) > 5 for r in rows):
        report.add("WARN", where, "a line has more than 5 words; it will not read at thumbnail size")
    if len(total) > 8:
        report.add("WARN", where, f"{len(total)} words; aim for 3-6")
    if english and re.search(r"\s(and|&|\+)\s", head, re.I):
        report.add("WARN", where, "joins two ideas; sell one idea per slide")
    if emphasis and emphasis.lower() not in head.lower():
        report.add("FAIL", where, f"emphasis '{emphasis}' is not in the headline")
    if not english:
        return
    text = f"{eyebrow} {head}"
    if "google-play" in stores:
        for pattern, why in PLAY_BANNED:
            hit = re.search(pattern, text, re.I)
            if hit:
                report.add("FAIL", where, f"'{hit.group(0)}' is a {why}; Play preview assets prohibit it")
        hit = re.search(TIME_SENSITIVE, text, re.I)
        if hit:
            report.add("WARN", where, f"'{hit.group(0)}' is time-sensitive and goes stale")
    if "app-store" in stores:
        for pattern, why in APPLE_WARN:
            hit = re.search(pattern, text, re.I)
            if hit:
                report.add("WARN", where, f"'{hit.group(0)}': {why}")


def check_captures(slide, slide_stores, stores, locales, plan, base, where, report):
    used = {}
    for store in slide_stores:
        for group in stores[store]:
            size = tuple(plan.get("sizes", {}).get(group, GROUPS.get(store, {}).get(group, (0, 0))))
            for loc in locales:
                path = capture_path(slide, store, group, loc, base)
                if path is None:
                    report.add("FAIL", f"{where} {group}", "no capture")
                    continue
                used.setdefault(path.resolve(), set()).add(store)
                if not path.exists():
                    report.add("FAIL", f"{where} {group} {loc}", f"capture not found: {path}")
                    continue
                info = image_info(path)
                if not info:
                    report.add("FAIL", f"{where} {group} {loc}", "capture is not a readable PNG/JPEG")
                    continue
                short = min(info["width"], info["height"])
                if size[0] and short * 3 < min(size):
                    report.add("WARN", f"{where} {group} {loc}",
                               f"capture is {info['width']}x{info['height']}; it will be upscaled more than 2x. "
                               "Capture at the device's native size")
    if any(len(v) > 1 for v in used.values()):
        report.add("WARN", where, "one capture feeds both stores; capture each platform natively when the UI differs")


def check_keywords(plan, report):
    if "app-store" not in plan.get("stores", {}):
        return
    slides = slides_for(plan, "app-store")[:3]
    for loc, terms in (plan.get("keywords") or {}).items():
        if not terms:
            continue
        hits = []
        for n, s in enumerate(slides, 1):
            head = text_for(s.get("headline"), loc).lower().replace("\n", " ")
            found = [t for t in terms if re.search(rf"\b{re.escape(t.lower())}s?\b", head)]
            if len(found) > 2:
                report.add("WARN", f"app-store/{n:02d} {loc}", "more than two target keywords; one theme per caption reads better")
            hits += [f"{t} ({n:02d})" for t in found]
        if hits:
            report.add("PASS", f"keywords {loc}", ", ".join(hits))
        else:
            report.add("WARN", f"keywords {loc}",
                       "slots 1-3 use none of the target keywords; App Store captions appear to be read for search")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("plan", type=Path)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    report = Report()
    try:
        plan = json.loads(args.plan.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        print(f"FAIL plan: {exc}")
        return 1
    check(plan, args.plan.resolve().parent, report)
    fails, warns = report.count("FAIL"), report.count("WARN")
    if args.json:
        print(json.dumps({"problems": report.rows, "fail": fails, "warn": warns}))
    else:
        for row in report.rows:
            print(f"{row['status']} {row['path']}: {row['message']}")
        slides = len(plan.get("slides", []))
        print(f"{'FAIL' if fails else 'PASS'} plan: {fails} fail, {warns} warn | {slides} slides, "
              f"locales {', '.join(plan.get('locales', [])) or 'none'}")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
