"""Check copy length for an individual store locale's Listing-Copy folder."""

import argparse
from codecs import BOM_UTF8
from pathlib import Path


FIELDS = {
    "google-play": (
        ("App-Name.txt", 1, 30, "characters"),
        ("Short-Description.txt", 1, 80, "characters"),
        ("Full-Description.txt", 1, 4000, "characters"),
    ),
    "app-store": (
        ("App-Name.txt", 2, 30, "characters"),
        ("Subtitle.txt", 0, 30, "characters"),
        ("Promotional-Text.txt", 0, 170, "characters"),
        ("Full-Description.txt", 1, 4000, "characters"),
        ("Keywords.txt", 1, 100, "UTF-8 bytes"),
    ),
}


def check(folder, fields):
    failures = 0
    for filename, minimum, maximum, unit in fields:
        path = folder / filename
        if minimum == 0 and not path.exists():
            continue
        try:
            raw = path.read_bytes()
            value = raw.decode("utf-8")
        except (OSError, UnicodeDecodeError) as error:
            print(f"FAIL {filename} ({error})")
            failures += 1
            continue
        count = len(raw) if unit == "UTF-8 bytes" else len(value)
        problems = []
        if raw.startswith(BOM_UTF8):
            problems.append("remove the UTF-8 byte-order mark")
        if not minimum <= count <= maximum or (value and not value.strip()):
            problems.append("outside the allowed length")
        if filename == "Keywords.txt" and any(
            len(term.strip()) < 3 for term in value.split(",")
        ):
            problems.append("use comma-separated terms of at least 3 characters")
        status = "FAIL" if problems else "OK"
        print(f"{status} {filename} {count}/{maximum} {unit}" + (
            f" ({', '.join(problems)})" if problems else ""
        ))
        failures += bool(problems)
    return 1 if failures else 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("store", choices=FIELDS)
    parser.add_argument("listing_copy", type=Path)
    args = parser.parse_args()
    return check(args.listing_copy, FIELDS[args.store])


if __name__ == "__main__":
    raise SystemExit(main())
