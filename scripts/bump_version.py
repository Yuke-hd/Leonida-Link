"""Set the project version in every component that carries one.

Chrome extensions accept 1-4 dot-separated integers and webOS apps require X.Y.Z, so the
shared version is plain X.Y.Z with no pre-release suffix.

    python scripts/bump_version.py 0.2.0     # set the version
    python scripts/bump_version.py --check v0.2.0   # exit 1 unless every file has it (used by CI)
"""
import argparse
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parent.parent
FILES = (
    ROOT / "desktop/browser-extension/manifest.json",
    ROOT / "desktop/webos-overlay/appinfo.json",
)
VERSION = re.compile(r"^(0|[1-9]\d{0,4})\.(0|[1-9]\d{0,4})\.(0|[1-9]\d{0,4})$")
FIELD = re.compile(r'("version"\s*:\s*")([^"]*)(")')


def current(path):
    return json.loads(path.read_text(encoding="utf-8"))["version"]


def parse(text):
    match = VERSION.match(text.removeprefix("v"))
    if not match:
        raise argparse.ArgumentTypeError(f"{text!r} is not X.Y.Z (numbers only, no suffix)")
    return match.group(0)


def main():
    parser = argparse.ArgumentParser(description="Set or check the shared project version")
    parser.add_argument("version", type=parse, help="new version, e.g. 0.2.0 (a leading v is ignored)")
    parser.add_argument("--check", action="store_true", help="only verify that every file has this version")
    args = parser.parse_args()

    if args.check:
        wrong = [f"{path.relative_to(ROOT)}: {current(path)}" for path in FILES if current(path) != args.version]
        if wrong:
            sys.exit(f"Version mismatch, expected {args.version}:\n  " + "\n  ".join(wrong))
        print(f"All components are at {args.version}")
        return

    for path in FILES:
        text = path.read_text(encoding="utf-8")
        updated, count = FIELD.subn(lambda m: m.group(1) + args.version + m.group(3), text, count=1)
        if count != 1:
            sys.exit(f"No version field in {path.relative_to(ROOT)}")
        path.write_text(updated, encoding="utf-8")
        print(f"{path.relative_to(ROOT)}: {current(path)}")


if __name__ == "__main__":
    main()
