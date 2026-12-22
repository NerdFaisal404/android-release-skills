#!/usr/bin/env python3
"""Render store screenshots from a checked plan. See references/screenshot-story.md.

  render_shots.py <screenshot-plan.json> --out <pack-dir> [--force]

Needs Pillow (pip install pillow); reports SKIP without it. Runs shot_plan.py first
and stops on any FAIL unless --force. Writes the pack layout from store-formats.md:
numbered screenshots, Play alt text, the Play feature graphic, listing copy copied
from the plan's "listing_copy" folders, a START-HERE.md when none exists, and
Review/ contact sheets at search-result size. Real captures are placed on a
rounded card without device bezels and never stretched. Prints one line per image
with its size and how much of it the caption covers (Play caps taglines at 20%).
"""

import argparse
import json
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import shot_plan  # noqa: E402
from assets_check import Report  # noqa: E402

try:
    from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont, features
except ImportError:  # pragma: no cover - exercised only without Pillow
    Image = None

STORE_DIRS = {"google-play": "Google-Play", "app-store": "App-Store"}
RTL = ("ar", "he", "fa", "ur")
DEFAULT_THEME = {"background": ["#FFF3D6", "#FFD27A"], "text": "#1D1A2C", "accent": "#5B3FD1",
                 "matte": "#FFFFFF"}


def rgb(value):
    value = value.lstrip("#")
    return tuple(int(value[i:i + 2], 16) for i in (0, 2, 4))


def luminance(color):
    def channel(c):
        c /= 255
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
    r, g, b = (channel(c) for c in color)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast(a, b):
    la, lb = sorted((luminance(a), luminance(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


def gradient(size, top, bottom):
    w, h = size
    column = Image.new("RGB", (1, h))
    for y in range(h):
        t = y / max(1, h - 1)
        column.putpixel((0, y), tuple(round(a + (b - a) * t) for a, b in zip(top, bottom)))
    return column.resize((w, h))


class Fonts:
    def __init__(self, path):
        self.path = path
        self.cache = {}

    def get(self, size):
        if size not in self.cache:
            try:
                font = ImageFont.truetype(str(self.path), size) if self.path else ImageFont.load_default(size)
            except OSError:
                font = ImageFont.load_default(size)
            try:  # variable fonts open at their lightest weight; headlines need a bold cut
                axes = font.get_variation_axes()
                font.set_variation_by_axes([min(700, a["maximum"]) if b"Weight" in bytes(a.get("name", b""))
                                            else a["default"] for a in axes])
            except (OSError, AttributeError, KeyError):
                pass
            self.cache[size] = font
        return self.cache[size]


def layout_text(lines, fonts, size, max_width, rtl):
    """Return (line metrics, block height) for one font size."""
    font = fonts.get(size)
    rows, height = [], 0
    for line in lines:
        box = font.getbbox(line, direction="rtl" if rtl else None) if rtl else font.getbbox(line)
        rows.append((line, box[2] - box[0]))
        height += round(size * 1.12)
    return rows, height, max((w for _, w in rows), default=0) <= max_width


def fit_headline(lines, fonts, start, minimum, max_width, rtl):
    size = start
    while size >= minimum:
        rows, height, fits = layout_text(lines, fonts, size, max_width, rtl)
        if fits:
            return size, rows, height
        size -= 2
    return None


def draw_caption(canvas, slide_text, box, theme, fonts, align, rtl):
    """Draw eyebrow + headline inside box=(x0, y0, x1, y1). Returns the inked rectangle or an error."""
    x0, y0, x1, _ = box
    width = x1 - x0
    eyebrow, head, emphasis = slide_text
    lines = [line.strip() for line in head.split("\n") if line.strip()]
    big = canvas.width if canvas.width < canvas.height else canvas.height
    fitted = fit_headline(lines, fonts, round(big * 0.105), round(big * 0.06), width, rtl)
    if not fitted:
        return None, "headline does not fit at a readable size; shorten it"
    size, rows, _ = fitted
    draw = ImageDraw.Draw(canvas)
    text, accent = rgb(theme["text"]), rgb(theme["accent"])
    y, top, right, left = y0, y0, x0, x1
    if eyebrow:
        small = fonts.get(round(size * 0.36))
        w = small.getlength(eyebrow)
        ex = x0 if align == "left" else x0 + (width - w) / 2
        draw.text((ex, y), eyebrow, font=small, fill=accent)
        left, right = min(left, ex), max(right, ex + w)
        y += round(size * 0.56)
    font = fonts.get(size)
    marked = {w.strip(".,!?").lower() for w in emphasis.split()} if emphasis else set()
    for line, w in rows:
        lx = x0 if align == "left" else x0 + (width - w) / 2
        if rtl:
            draw.text((lx, y), line, font=font, fill=text, direction="rtl")
        else:
            cx = lx
            for k, word in enumerate(line.split(" ")):
                chunk = word if k == 0 else " " + word
                color = accent if word.strip(".,!?").lower() in marked else text
                draw.text((cx, y), chunk, font=font, fill=color)
                cx += font.getlength(chunk)
        left, right = min(left, lx), max(right, lx + w)
        y += round(size * 1.12)
    return (left, top, right, y), None


def load_capture(capture, matte, trim=False):
    img = Image.open(capture)
    if img.mode in ("RGBA", "LA", "P"):
        img = img.convert("RGBA")
        base = Image.new("RGBA", img.size, matte + (255,))
        base.alpha_composite(img)
        img = base
    img = img.convert("RGB")
    if trim:  # crop a uniform margin around a widget or board still, keeping a little air
        diff = ImageChops.difference(img, Image.new("RGB", img.size, img.getpixel((0, 0))))
        box = diff.convert("L").point(lambda v: 255 if v > 12 else 0).getbbox()
        if box:
            pad = round(max(img.size) * 0.04)
            img = img.crop((max(0, box[0] - pad), max(0, box[1] - pad),
                            min(img.width, box[2] + pad), min(img.height, box[3] + pad)))
    return img


def card(img, width, radius_ratio=0.045):
    height = round(img.height * width / img.width)
    img = img.resize((width, height), Image.LANCZOS)
    mask = Image.new("L", img.size, 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, width - 1, height - 1), radius=round(width * radius_ratio), fill=255)
    return img, mask


def paste_card(canvas, img, mask, x, y):
    pad = round(img.width * 0.08)
    small = Image.new("L", ((img.width + 2 * pad) // 4, (img.height + 2 * pad) // 4), 0)
    ImageDraw.Draw(small).rounded_rectangle(
        (pad // 4, pad // 4 + img.width // 120, (pad + img.width) // 4, (pad + img.height) // 4),
        radius=max(1, img.width // 90), fill=70)
    shadow = small.filter(ImageFilter.GaussianBlur(pad / 10)).resize((img.width + 2 * pad, img.height + 2 * pad))
    canvas.paste((20, 16, 40), (x - pad, y - pad), shadow)
    canvas.paste(img, (x, y), mask)


def fit_box(img_size, box):
    bw, bh = box[2] - box[0], box[3] - box[1]
    scale = min(bw / img_size[0], bh / img_size[1])
    return max(1, round(img_size[0] * scale))


def render_slide(slide, text, capture, size, theme, fonts, rtl, store):
    w, h = size
    colors = slide.get("background") or theme["background"]
    canvas = gradient(size, rgb(colors[0]), rgb(colors[-1]))
    layout = slide.get("layout", "caption-top")
    if w > h and layout != "split":
        layout = "split"
    m = round(min(w, h) * 0.07)
    shot = load_capture(capture, rgb(slide.get("matte", theme["matte"])), slide.get("trim", False))
    csize = shot.size
    if layout == "split":
        ink, err = draw_caption(canvas, text, (m, round(h * 0.3), round(w * 0.42), h - m), theme, fonts, "left", rtl)
        if err:
            return None, err, 0
        cw = fit_box(csize, (round(w * 0.47), m, w - m, h - m))
        img, mask = card(shot, cw)
        paste_card(canvas, img, mask, round(w * 0.47) + (w - m - round(w * 0.47) - cw) // 2, (h - img.height) // 2)
    else:
        top = layout != "caption-bottom"
        if top:
            ink, err = draw_caption(canvas, text, (m, round(h * 0.06), w - m, h), theme, fonts, "center", rtl)
        else:
            probe_canvas = canvas.copy()
            ink, err = draw_caption(probe_canvas, text, (m, 0, w - m, h), theme, fonts, "center", rtl)
            if not err:
                lift = h - round(h * 0.06) - ink[3]
                ink, err = draw_caption(canvas, text, (m, lift, w - m, h), theme, fonts, "center", rtl)
        if err:
            return None, err, 0
        gap = round(h * 0.03)
        if layout == "hero" and csize[1] > csize[0] * 1.4:  # tall captures bleed off the bottom
            cw = round(w * 0.8)
            img, mask = card(shot, cw)
            paste_card(canvas, img, mask, (w - cw) // 2, ink[3] + gap)
        else:
            box = (m, ink[3] + gap, w - m, h - m) if top else (m, m, w - m, ink[1] - gap)
            cw = fit_box(csize, box)
            img, mask = card(shot, cw)
            paste_card(canvas, img, mask, (w - cw) // 2, box[1] + (box[3] - box[1] - img.height) // 2)
    share = (ink[2] - ink[0]) * (ink[3] - ink[1]) / (w * h)
    return canvas, None, share


def render_feature(fg, loc, theme, fonts, base):
    w, h = 1024, 500
    colors = fg.get("background") or theme["background"]
    canvas = gradient((w, h), rgb(colors[0]), rgb(colors[-1]))
    art = fg.get("art")
    split = round(w * 0.5) if art else w
    text = ("", shot_plan.text_for(fg.get("headline"), loc), shot_plan.text_for(fg.get("emphasis"), loc))
    lines = [x for x in text[1].split("\n") if x.strip()]
    fitted = fit_headline(lines, fonts, 64, 34, split - 96, loc.split("-")[0] in RTL)
    if not fitted:
        return None, "feature graphic headline is too long"
    size, rows, block = fitted
    font = fonts.get(size)
    draw = ImageDraw.Draw(canvas)
    marked = {x.strip(".,!?").lower() for x in text[2].split()}
    y = (h - block) // 2
    for line, lw in rows:
        x = 56
        for k, word in enumerate(line.split(" ")):
            chunk = word if k == 0 else " " + word
            draw.text((x, y), chunk, font=font,
                      fill=rgb(theme["accent"] if word.strip(".,!?").lower() in marked else theme["text"]))
            x += font.getlength(chunk)
        y += round(size * 1.12)
    if art:
        shot = load_capture(base / art, rgb(theme["matte"]))
        img, mask = card(shot, min(w - split - 40, round(shot.width * (h - 60) / shot.height)), 0.06)
        paste_card(canvas, img, mask, split + (w - split - img.width) // 2, (h - img.height) // 2)
    return canvas, None


def contact_sheet(paths, out):
    thumbs = []
    for p in paths:
        with Image.open(p) as im:
            t = im.convert("RGB")
            t.thumbnail((160, 360) if im.height >= im.width else (300, 170), Image.LANCZOS)
            thumbs.append(t)
    pad = 16
    sheet = Image.new("RGB", (sum(t.width for t in thumbs) + pad * (len(thumbs) + 1),
                              max(t.height for t in thumbs) + 2 * pad), (236, 236, 240))
    x = pad
    for t in thumbs:
        sheet.paste(t, (x, pad))
        x += t.width + pad
    out.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out)


def start_here(plan, out, sources):
    lines = [f"# {plan.get('app', 'App')} store pack", "",
             f"Build: {plan.get('build', 'state the build these captures came from')}", "",
             "| Store | Locale | Device group | Slides | Captures |", "| --- | --- | --- | --- | --- |"]
    lines += [f"| {a} | {b} | {c} | {d} | {e} |" for a, b, c, d, e in sources]
    lines += ["", "Upload one device group at a time in numeric order. Review/ holds thumbnail sheets; "
              "keep it out of the upload ZIP. Record any UI-language fallback and outstanding checks here."]
    (out / "START-HERE.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("plan", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--force", action="store_true", help="render even when the plan check fails")
    args = parser.parse_args(argv)
    if Image is None:
        print("SKIP render: Pillow is not installed (pip install pillow)")
        return 2
    plan = json.loads(args.plan.read_text(encoding="utf-8"))
    base = args.plan.resolve().parent
    report = Report()
    shot_plan.check(plan, base, report)
    if report.count("FAIL") and not args.force:
        for row in report.rows:
            if row["status"] == "FAIL":
                print(f"FAIL {row['path']}: {row['message']}")
        print("FAIL render: fix the plan (shot_plan.py) or pass --force for a draft")
        return 1
    theme = {**DEFAULT_THEME, **plan.get("theme", {})}
    font_path = base / plan["font"] if plan.get("font") else None
    if not font_path or not font_path.exists():
        print("WARN font: no plan font found; using Pillow's default. Use the app's own display font")
        font_path = None
    fonts = Fonts(font_path)
    out = args.out
    fails, sources = 0, []
    bg_lum = [luminance(rgb(c)) for c in theme["background"]]
    if contrast(rgb(theme["text"]), rgb(theme["background"][0])) < 4.5:
        print("WARN theme: headline color has under 4.5:1 contrast with the background")
    for store, groups in plan["stores"].items():
        slides = shot_plan.slides_for(plan, store)
        for loc in plan["locales"]:
            rtl = loc.split("-")[0].lower() in RTL
            if rtl and not features.check("raqm"):
                print(f"FAIL {store} {loc}: right-to-left text needs Pillow with libraqm; captions would not shape")
                fails += 1
                continue
            loc_dir = out / STORE_DIRS[store] / loc
            listing = plan.get("listing_copy", {}).get(store)
            if listing:
                src = base / listing.replace("{locale}", loc)
                if src.is_dir():
                    dest = loc_dir / "Listing-Copy"
                    dest.mkdir(parents=True, exist_ok=True)
                    for f in src.glob("*.txt"):
                        shutil.copyfile(f, dest / f.name)
                else:
                    print(f"WARN {store} {loc}: listing copy folder not found: {src}")
            else:
                print(f"WARN {store} {loc}: no listing_copy in the plan; add the checked copy before assets_check.py")
            for group in groups:
                size = tuple(plan.get("sizes", {}).get(group, shot_plan.GROUPS[store].get(group, (0, 0))))
                shots_dir = loc_dir / "Screenshots" / group
                alt_dir = loc_dir / "Screenshot-Alt-Text" / group
                for old in list(shots_dir.glob("*.png")) + list(alt_dir.glob("*.txt")):
                    old.unlink()
                shots_dir.mkdir(parents=True, exist_ok=True)
                written, caps = [], []
                for n, slide in enumerate(slides, 1):
                    cap = shot_plan.capture_path(slide, store, group, loc, base)
                    text = (shot_plan.text_for(slide.get("eyebrow"), loc), shot_plan.text_for(slide.get("headline"), loc),
                            shot_plan.text_for(slide.get("emphasis"), loc))
                    if not cap or not cap.exists():
                        print(f"FAIL {store}/{loc}/{group}/{n:02d}: capture missing")
                        fails += 1
                        continue
                    img, err, share = render_slide(slide, text, cap, size, theme, fonts, rtl, store)
                    path = shots_dir / f"{n:02d}.png"
                    if err:
                        print(f"FAIL {path.relative_to(out)}: {err}")
                        fails += 1
                        continue
                    img.save(path)
                    written.append(path)
                    caps.append(cap.name)
                    status = "PASS"
                    if store == "google-play" and share > 0.20:
                        status, fails = "FAIL", fails + 1
                    print(f"{status} {path.relative_to(out)}: {size[0]}x{size[1]}, caption covers {share:.0%}"
                          f"{' (Play limit 20%)' if status == 'FAIL' else ''}")
                    if store == "google-play":
                        alt = shot_plan.text_for(slide.get("alt"), loc).strip()
                        if alt:
                            alt_dir.mkdir(parents=True, exist_ok=True)
                            (alt_dir / f"{n:02d}-Alt-Text.txt").write_text(alt + "\n", encoding="utf-8")
                if written:
                    contact_sheet(written, out / "Review" / f"{store}-{loc}-{group}.png")
                    sources.append((store, loc, group, len(written), ", ".join(caps)))
            fg = plan.get("feature_graphic")
            if store == "google-play" and fg:
                img, err = render_feature(fg, loc, theme, fonts, base)
                if err:
                    print(f"FAIL {store}/{loc} feature graphic: {err}")
                    fails += 1
                else:
                    img.save(loc_dir / "Feature-Graphic.png")
                    alt = shot_plan.text_for(fg.get("alt"), loc).strip()
                    if alt:
                        (loc_dir / "Feature-Graphic-Alt-Text.txt").write_text(alt + "\n", encoding="utf-8")
                    print(f"PASS {(loc_dir / 'Feature-Graphic.png').relative_to(out)}: 1024x500")
    if min(bg_lum) > 0.93 or max(bg_lum) < 0.02:
        print("WARN theme: near-white or near-black background blends into the store page")
    if not (out / "START-HERE.md").exists() and sources:
        start_here(plan, out, sources)
    print(f"{'FAIL' if fails else 'PASS'} render: {fails} fail | review the sheets in {out / 'Review'} at thumbnail size, "
          "then run assets_check.py")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
