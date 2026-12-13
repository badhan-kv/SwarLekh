"""Fail if a built app folder contains something that must not be published: a
Groq API key, or the builder's Windows user name / home folder.

Usage:  python tools/scan_build.py [folder]      (default: dist_nuitka/tray.dist)

Exit code 0 = clean, 1 = something found (each file is listed; the matched text
is not printed). Looks for ASCII and UTF-16 text; it cannot see inside
compressed data, so scan the folder, not the installer. tools/build_installer.ps1
runs it before compiling the installer.
"""

import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _needles() -> list[tuple[str, re.Pattern]]:
    found = [("Groq API key", re.compile(rb"gsk_[A-Za-z0-9]{20,}"))]
    user = os.environ.get("USERNAME", "")
    if len(user) >= 5:  # shorter or generic names would match by chance
        for name, encoding in (("user name", "ascii"), ("user name (UTF-16)", "utf-16-le")):
            found.append((name, re.compile(re.escape(user.encode(encoding, "ignore")), re.IGNORECASE)))
    return found


def scan(folder: Path) -> list[tuple[Path, str]]:
    needles = _needles()
    hits = []
    for path in sorted(folder.rglob("*")):
        if path.is_file():
            data = path.read_bytes()
            hits += [(path, name) for name, pattern in needles if pattern.search(data)]
    return hits


def main() -> None:
    folder = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "dist_nuitka" / "tray.dist"
    if not folder.is_dir():
        sys.exit(f"No such folder: {folder}")
    hits = scan(folder)
    for path, name in hits:
        print(f"{name} found in {path}")
    if hits:
        sys.exit(1)
    print(f"clean: {folder}")


if __name__ == "__main__":
    main()
