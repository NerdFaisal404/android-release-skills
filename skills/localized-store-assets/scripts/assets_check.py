#!/usr/bin/env python3
"""Check a store upload pack laid out as in references/store-formats.md.

  assets_check.py <pack-dir> [--json]

Reads image headers with the standard library only (PNG and JPEG): format, size,
alpha, bit depth, and byte size. Checks screenshot numbering, image-only upload
folders, alt text, and listing copy limits for every locale. Prints one line per
problem plus a summary; exit code 1 when anything fails. Limits follow the
references at the time of writing: confirm borderline cases in the console.
"""

import argparse
import io
import json
import re
import struct
import sys
from contextlib import redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import check_listing_copy  # noqa: E402

IMAGE_EXT = {".png", ".jpg", ".jpeg"}
MB = 1024 * 1024


def image_info(path):
    """Return dict(format, width, height, alpha, bit_depth) or None when unreadable."""
    data = path.read_bytes()
    if data[:8] == b"\x89PNG\r\n\x1a\n" and data[12:16] == b"IHDR":
        width, height, depth, color = struct.unpack(">IIBB", data[16:26])
        alpha = color in (4, 6)
        pos = 8
        while pos + 8 <= len(data):
            length, kind = struct.unpack(">I4s", data[pos:pos + 8])
            if kind == b"tRNS":
                alpha = True
            if kind == b"IDAT":
                break
            pos += 12 + length
        return {"format": "png", "width": width, "height": height, "alpha": alpha,
                "channel_depth": depth}
    if data[:2] == b"\xff\xd8":
        pos = 2
        while pos + 4 <= len(data):
            if data[pos] != 0xFF:
                pos += 1
                continue
            marker = data[pos + 1]
            if marker in (0xD8, 0x01) or 0xD0 <= marker <= 0xD7:
                pos += 2
                continue
            length, = struct.unpack(">H", data[pos + 2:pos + 4])
            if 0xC0 <= marker <= 0xCF and marker not in (0xC4, 0xC8, 0xCC):
                precision, height, width, comps = struct.unpack(">BHHB", data[pos + 4:pos + 10])
                return {"format": "jpeg", "width": width, "height": height, "alpha": False,
                        "channel_depth": precision, "components": comps}
            pos += 2 + length
    return None


class Report:
    def __init__(self):
        self.rows = []

    def add(self, status, path, message):
        self.rows.append({"status": status, "path": str(path), "message": message})

    def count(self, status):
        return sum(r["status"] == status for r in self.rows)


def rel(path, root):
    try:
        return path.relative_to(root)
    except ValueError:
        return path


def device_group(name):
    n = name.lower()
    if "phone" in n:
        return "phone"
    if re.search(r"(^|\D)7[-_ ]?(in|inch)", n):
        return "tablet"
    if re.search(r"(^|\D)10[-_ ]?(in|inch)", n) or "tablet" in n:
        return "tablet"
    return "other"


def check_icon(path, root, report, store):
    info = image_info(path)
    where = rel(path, root)
    if store == "google-play":
        if not info or info["format"] != "png":
            report.add("FAIL", where, "app icon must be a PNG")
            return
        if (info["width"], info["height"]) != (512, 512):
            report.add("FAIL", where, f"app icon is {info['width']}x{info['height']}, needs 512x512")
        if not info["alpha"]:
            report.add("WARN", where, "Play asks for a 32-bit PNG; this icon has no alpha channel")
        if path.stat().st_size > 1024 * 1024:
            report.add("FAIL", where, f"app icon is {path.stat().st_size // 1024} KB, limit 1024 KB")
    else:
        if not info or (info["width"], info["height"]) != (1024, 1024):
            report.add("FAIL", where, "App Store icon master should be 1024x1024")
        elif info["alpha"]:
            report.add("WARN", where, "App Store icon master should be opaque")


def check_feature_graphic(path, root, report):
    info = image_info(path)
    where = rel(path, root)
    if not info:
        report.add("FAIL", where, "unreadable image; use JPEG or 24-bit PNG")
    elif (info["width"], info["height"]) != (1024, 500):
        report.add("FAIL", where, f"feature graphic is {info['width']}x{info['height']}, needs 1024x500")
    elif info["alpha"]:
        report.add("FAIL", where, "feature graphic must not have alpha")


def check_screens(folder, root, report, store, alt_dir):
    where = rel(folder, root)
    files = sorted(p for p in folder.iterdir() if not p.name.startswith("."))
    others = [p.name for p in files if p.suffix.lower() not in IMAGE_EXT]
    if others:
        report.add("FAIL", where, f"upload folder must be image-only; found {', '.join(others[:4])}")
    images = [p for p in files if p.suffix.lower() in IMAGE_EXT]
    numbers = []
    for p in images:
        match = re.fullmatch(r"(\d{2})", p.stem)
        if not match:
            report.add("FAIL", rel(p, root), "name screenshots 01, 02, ... in upload order")
        else:
            numbers.append(int(match.group(1)))
    if numbers and sorted(numbers) != list(range(1, len(numbers) + 1)):
        report.add("FAIL", where, f"numbering has gaps or duplicates: {sorted(numbers)}")

    group = device_group(folder.name) if store == "google-play" else "apple"
    count = len(images)
    if group == "phone" and not 2 <= count <= 8:
        report.add("FAIL", where, f"{count} phone screenshots; Play needs 2-8")
    elif group == "tablet":
        if count > 8:
            report.add("FAIL", where, f"{count} tablet screenshots; Play allows up to 8")
        elif count < 4:
            report.add("WARN", where, f"{count} tablet screenshots; large-screen guidance asks for at least 4")
    elif group == "apple" and not 1 <= count <= 10:
        report.add("FAIL", where, f"{count} screenshots; App Store allows 1-10 per size")
    elif group == "other":
        report.add("WARN", where, "unrecognized device group name; size rules not applied")

    sizes = set()
    for p in images:
        info = image_info(p)
        pw = rel(p, root)
        if not info:
            report.add("FAIL", pw, "unreadable PNG/JPEG")
            continue
        w, h = info["width"], info["height"]
        sizes.add((w, h))
        if info["alpha"]:
            report.add("FAIL", pw, "screenshot has alpha; export 24-bit PNG or JPEG")
        if info["format"] == "png" and info["channel_depth"] != 8:
            report.add("WARN", pw, f"{info['channel_depth']}-bit channels; export 8-bit")
        if info.get("components") == 4:
            report.add("WARN", pw, "CMYK JPEG; export sRGB")
        if p.stat().st_size > 8 * MB and store == "google-play":
            report.add("FAIL", pw, f"{p.stat().st_size / MB:.1f} MB, limit 8 MB")
        if group in ("phone", "tablet"):
            long_side, short_side = max(w, h), min(w, h)
            if short_side < 320 or long_side > 7680:
                report.add("FAIL", pw, f"{w}x{h} outside Play's pixel range")
            elif long_side > 3840:
                report.add("WARN", pw, f"{w}x{h} exceeds 3840 px; prefer 1920x1080")
            if long_side / short_side > 2.3:
                report.add("FAIL", pw, f"{w}x{h} aspect ratio over 2.3:1")
            if group == "tablet":
                if short_side < 1080:
                    report.add("WARN", pw, f"{w}x{h}: tablet guidance asks for at least 1080 px")
                if abs(long_side / short_side - 16 / 9) > 0.02:
                    report.add("WARN", pw, f"{w}x{h}: tablet guidance asks for 16:9 or 9:16")
    if len(sizes) > 1:
        report.add("WARN", where, f"mixed sizes in one group: {sorted(sizes)}")

    if alt_dir is not None:
        for n in sorted(numbers):
            alt = alt_dir / f"{n:02d}-Alt-Text.txt"
            if not alt.exists():
                report.add("WARN", rel(alt, root), "missing alt text")
                continue
            text = alt.read_text(encoding="utf-8").strip()
            if not text:
                report.add("WARN", rel(alt, root), "empty alt text")
            elif len(text) > 140:
                report.add("FAIL", rel(alt, root), f"alt text {len(text)}/140 characters")
        if alt_dir.is_dir():
            extra = [p.name for p in alt_dir.glob("*-Alt-Text.txt")
                     if not re.match(r"\d{2}-", p.name) or int(p.name[:2]) not in numbers]
            if extra:
                report.add("FAIL", rel(alt_dir, root), f"alt text without a matching screenshot: {', '.join(sorted(extra))}")
    return count


def check_listing(folder, root, report, store):
    buffer = io.StringIO()
    with redirect_stdout(buffer):
        check_listing_copy.check(folder, check_listing_copy.FIELDS[store])
    for line in buffer.getvalue().splitlines():
        if line.startswith("FAIL"):
            report.add("FAIL", rel(folder, root), line[5:])


def check_store(store_dir, root, report, store):
    shared_icon = store_dir / "Shared" / "App-Icon.png"
    if shared_icon.exists():
        check_icon(shared_icon, root, report, store)
    else:
        report.add("WARN", rel(shared_icon, root), "no shared app icon in the pack")
    locales = sorted(p for p in store_dir.iterdir() if p.is_dir() and p.name != "Shared")
    if not locales:
        report.add("FAIL", rel(store_dir, root), "no locale folders")
    totals = {}
    for loc in locales:
        listing = loc / "Listing-Copy"
        if listing.is_dir():
            check_listing(listing, root, report, store)
        else:
            report.add("FAIL", rel(listing, root), "missing listing copy")
        if store == "google-play":
            fg = next((loc / n for n in ("Feature-Graphic.png", "Feature-Graphic.jpg", "Feature-Graphic.jpeg")
                       if (loc / n).exists()), None)
            if fg:
                check_feature_graphic(fg, root, report)
            else:
                report.add("WARN", rel(loc, root), "no feature graphic")
        shots = loc / "Screenshots"
        if not shots.is_dir():
            report.add("WARN", rel(shots, root), "no screenshots for this locale")
            continue
        for group in sorted(p for p in shots.iterdir() if p.is_dir()):
            alt_dir = (loc / "Screenshot-Alt-Text" / group.name) if store == "google-play" else None
            totals[f"{loc.name}/{group.name}"] = check_screens(group, root, report, store, alt_dir)
    return totals


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("pack", type=Path)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    root = args.pack.resolve()
    report = Report()
    totals = {}
    stores = {"Google-Play": "google-play", "App-Store": "app-store"}
    found = [d for d in stores if (root / d).is_dir()]
    if not found:
        report.add("FAIL", root, "no Google-Play/ or App-Store/ folder")
    for name in found:
        for key, value in check_store(root / name, root, report, stores[name]).items():
            totals[f"{name}/{key}"] = value
    if not (root / "START-HERE.md").exists():
        report.add("WARN", "START-HERE.md", "missing build/locale/device mapping for the uploader")

    fails, warns = report.count("FAIL"), report.count("WARN")
    if args.json:
        print(json.dumps({"screenshots": totals, "problems": report.rows, "fail": fails, "warn": warns}))
    else:
        for row in report.rows:
            print(f"{row['status']} {row['path']}: {row['message']}")
        groups = ", ".join(f"{k} {v}" for k, v in totals.items()) or "none"
        print(f"{'FAIL' if fails else 'PASS'} pack: {fails} fail, {warns} warn | screenshots: {groups}")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
