#!/usr/bin/env python3
"""Would the tests notice a wrong constant? See SKILL.md.

    python .claude/skills/validate-calculation/mutate.py cooling_tower [--tests test_cooling_tower.py ...]
        [--change 0.05] [--most 60] [--seed 0] [--jobs 4]

Every number of engine/opd_engine/<module>.py is made 5 % larger, one at a time, in a temporary copy, and the
tests run on that copy. A number whose change no test notices was never compared with anything outside the
module: a typing error in it would reach the user. The working copy is not touched.
Exit codes: 0 every change was noticed, 1 some were not, 2 the tests fail without a change.
"""

from __future__ import annotations

import argparse
import ast
import os
import random
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from queue import Queue

ROOT = Path(__file__).resolve().parents[3]
PLAIN = {0, 1, 2, -1}  # counters, exponents and factors of a formula rather than data
SECONDS = 300


def literals(source: str) -> list[tuple[int, int, int, float]]:
    """(line, first column, last column, value) of the numbers worth changing, columns in bytes."""
    return sorted((n.lineno, n.col_offset, n.end_col_offset, n.value) for n in ast.walk(ast.parse(source))
                  if isinstance(n, ast.Constant) and type(n.value) in (int, float)
                  and n.value not in PLAIN and n.lineno == n.end_lineno)


def changed(source: str, place: tuple[int, int, int, float], change: float) -> str:
    line, start, end, number = place
    lines = source.splitlines(keepends=True)
    text = lines[line - 1].encode()
    # A whole number stays one, because it may be a count.
    new = number + max(1, round(number * change)) if isinstance(number, int) else number * (1 + change)
    lines[line - 1] = (text[:start] + repr(new).encode() + text[end:]).decode()
    return "".join(lines)


def _copy(folder: Path) -> Path:
    """The repository with its own engine; everything else is a link."""
    skip = shutil.ignore_patterns("__pycache__", "*.egg-info", ".pytest_cache", "build")
    shutil.copytree(ROOT / "engine", folder / "engine", ignore=skip)
    for item in ROOT.iterdir():
        if item.name in ("engine", ".git"):
            continue
        try:
            (folder / item.name).symlink_to(item)
        except OSError:  # Windows without the right to make links
            if item.is_dir():
                shutil.copytree(item, folder / item.name, ignore=shutil.ignore_patterns("node_modules", "dist"))
            else:
                shutil.copy(item, folder / item.name)
    return folder


def _passes(folder: Path, tests: list[str]) -> bool:
    env = {**os.environ, "PYTHONPATH": str(folder / "engine"), "PYTHONDONTWRITEBYTECODE": "1"}
    command = [sys.executable, "-m", "pytest", "-x", "-q", "-p", "no:cacheprovider", *(f"tests/{t}" for t in tests)]
    try:
        run = subprocess.run(command, cwd=folder / "engine", env=env, capture_output=True, timeout=SECONDS)
    except subprocess.TimeoutExpired:
        return False  # noticed: the change made a solver run on
    return run.returncode == 0


def survivors(module: str, tests: list[str], change: float, most: int, seed: int, jobs: int):
    """(places whose change went unnoticed, places tried, all places), or None if the tests fail as they are."""
    original = (ROOT / "engine" / "opd_engine" / f"{module}.py").read_text(encoding="utf-8")
    places = literals(original)
    tried = sorted(random.Random(seed).sample(places, most)) if len(places) > most else places
    with tempfile.TemporaryDirectory() as temporary:
        free: Queue[Path] = Queue()
        for k in range(jobs):
            free.put(_copy(Path(temporary) / str(k)))

        def unnoticed(place: tuple | None) -> bool:
            folder = free.get()
            path = folder / "engine" / "opd_engine" / f"{module}.py"
            try:
                path.write_text(changed(original, place, change) if place else original, encoding="utf-8")
                return _passes(folder, tests)
            finally:
                path.write_text(original, encoding="utf-8")
                free.put(folder)

        if not unnoticed(None):
            return None
        with ThreadPoolExecutor(jobs) as pool:
            missed = [p for p, m in zip(tried, pool.map(unnoticed, tried)) if m]
    return missed, tried, places


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("module", help="module of engine/opd_engine, for example cooling_tower or adapters/lkp")
    parser.add_argument("--tests", nargs="+", help="files of engine/tests; default test_<module>.py")
    parser.add_argument("--change", type=float, default=0.05)
    parser.add_argument("--most", type=int, default=60, help="numbers tried; a larger module is sampled")
    parser.add_argument("--seed", type=int, default=0)
    parser.add_argument("--jobs", type=int, default=4)
    args = parser.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")  # a console may lack the Greek letters of the source
    module = args.module.removesuffix(".py")
    answer = survivors(module, args.tests or [f"test_{Path(module).name}.py"], args.change, args.most, args.seed, args.jobs)
    if answer is None:
        print("The tests fail without any change (or do not exist): fix that first.")
        return 2
    missed, tried, places = answer
    lines = (ROOT / "engine" / "opd_engine" / f"{module}.py").read_text(encoding="utf-8").splitlines()
    for line, _, _, number in missed:
        print(f"unnoticed  line {line}: {number!r} in  {lines[line - 1].strip()[:110]}")
    print(f"{module}: {len(tried) - len(missed)} of {len(tried)} changes noticed"
          + (f" (sample of {len(places)} numbers)" if len(tried) < len(places) else ""))
    return 1 if missed else 0


if __name__ == "__main__":
    sys.exit(main())
