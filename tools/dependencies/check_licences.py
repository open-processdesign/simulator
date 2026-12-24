"""Licences of everything the app and its build use (T1030).

    python tools/dependencies/check_licences.py          # web/package-lock.json and the installed engine
    python tools/dependencies/check_licences.py --markdown

The app is GPL-3.0-or-later, so what it ships must be compatible with that. A package with another licence, or
with none that can be read, ends the script with status 1: a person decides, and adds it below with the reason.
"""

from __future__ import annotations

import json
import re
import sys
from importlib import metadata
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

# Compatible with GPL-3.0-or-later according to https://www.gnu.org/licenses/license-list.html
COMPATIBLE = {"MIT", "MIT-0", "ISC", "0BSD", "BSD", "BSD-2-Clause", "BSD-3-Clause", "Apache-2.0", "MPL-2.0", "PSF-2.0", "Python-2.0", "Unlicense", "CC0-1.0", "Zlib",
              "LGPL-3.0-or-later", "GPL-3.0-or-later", "GPL-3.0-only"}
# Fonts are separate works that stand beside the program.
SHIPPED_BESIDE = {"OFL-1.1"}
# Used while building or testing and never delivered.
BUILD_ONLY = {"BlueOak-1.0.0", "CC-BY-4.0", "CC-BY-3.0", "Python-2.0"}

# Older Python packages describe their licence in words.
WORDS = [
    (r"\bMIT\b", "MIT"), (r"Apache.*2|Apache Software", "Apache-2.0"), (r"BSD[- ]?3|3-Clause", "BSD-3-Clause"), (r"BSD[- ]?2|2-Clause", "BSD-2-Clause"), (r"\bBSD\b", "BSD"),
    (r"Mozilla.*2\.0|MPL.2", "MPL-2.0"), (r"Python Software Foundation|\bPSF", "PSF-2.0"), (r"\bISC\b", "ISC"),
]


def allowed(expression: str, build_only: bool) -> bool:
    """SPDX expression: every part of an AND, any part of an OR."""
    good = COMPATIBLE | SHIPPED_BESIDE | (BUILD_ONLY if build_only else set())
    options = re.split(r"\s+OR\s+", expression.replace("(", " ").replace(")", " ").strip())
    return any(all(part.strip() in good for part in re.split(r"\s+AND\s+", option)) for option in options)


def npm_packages(lock: dict) -> list[tuple[str, str, str, bool]]:
    rows = []
    for path, entry in lock["packages"].items():
        if path and not entry.get("link"):
            rows.append((path.split("node_modules/")[-1], entry.get("version", ""), entry.get("license") or "", bool(entry.get("dev"))))
    return sorted(set(rows))


def licence_of(info: metadata.PackageMetadata) -> str:
    if info.get("License-Expression"):
        return info["License-Expression"]
    # The first line only: some packages put the whole licence text there.
    texts = [c.split("::")[-1] for c in info.get_all("Classifier") or [] if c.startswith("License")] + [(info.get("License") or "").strip().split("\n")[0]]
    for text in texts:
        for pattern, name in WORDS:
            if re.search(pattern, text, re.IGNORECASE):
                return name
    return ""


def python_packages(root: str = "opd-engine", extras: tuple[str, ...] = ("reference",)) -> list[tuple[str, str, str, bool]]:
    """The engine and what it needs, as installed here."""
    rows, todo, seen = [], [(root, extras)], set()
    while todo:
        name, wanted = todo.pop()
        key = re.sub(r"[-_.]+", "-", name).lower()
        if key in seen:
            continue
        seen.add(key)
        found = metadata.distribution(name)
        if key != root:
            rows.append((key, found.version, licence_of(found.metadata), False))
        for requirement in found.requires or []:
            head, _, marker = requirement.partition(";")
            extra = re.search(r"extra\s*==\s*['\"]([^'\"]+)", marker)
            if extra and extra[1] not in wanted:
                continue
            child = re.match(r"[A-Za-z0-9_.-]+", head.strip())[0]
            try:
                metadata.distribution(child)
            except metadata.PackageNotFoundError:
                continue  # for another system or Python version
            todo.append((child, ()))
    return sorted(rows)


def main() -> int:
    lock = json.loads((ROOT / "web" / "package-lock.json").read_text(encoding="utf-8"))
    groups = {"npm": npm_packages(lock), "Python": python_packages()}
    bad = [(group, *row) for group, rows in groups.items() for row in rows if not allowed(row[2], row[3])]
    if "--markdown" in sys.argv:
        print("## Licences\n\n| Source | Licence | Shipped | Build and test only |\n|---|---|---|---|")
        for group, rows in groups.items():
            for licence in sorted({r[2] for r in rows}):
                shipped = sum(1 for r in rows if r[2] == licence and not r[3])
                print(f"| {group} | {licence or 'unknown'} | {shipped} | {sum(1 for r in rows if r[2] == licence) - shipped} |")
    else:
        print(", ".join(f"{group}: {len(rows)} packages" for group, rows in groups.items()))
    for group, name, version, licence, dev in bad:
        print(f"{'- ' if '--markdown' in sys.argv else ''}{group} {name} {version}: licence {licence or 'unknown'}{' (build only)' if dev else ''} needs a decision")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
