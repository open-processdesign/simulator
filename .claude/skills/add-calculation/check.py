#!/usr/bin/env python3
"""Check that a calculation module is finished, not only written. See SKILL.md.

    python .claude/skills/add-calculation/check.py cooling_tower [--function cooling_tower_json]
        [--request request.json] [--doc examples/flash-drum.opd.json]

The first argument is a module of engine/opd_engine (`cooling_tower`, `adapters/lkp`). The files around it
are checked, and with a function of runtime.py and a valid request, every number of the request is replaced
by bad values: the answer must be a result or a translated issue, never an exception.
Exit codes: 0 nothing missing, 1 something missing. Lines marked `look` need judgement and do not count.
"""

from __future__ import annotations

import argparse
import ast
import copy
import json
import math
import re
import signal
import sys
from pathlib import Path
from typing import Any, Iterator

ROOT = Path(__file__).resolve().parents[3]
ENGINE = ROOT / "engine" / "opd_engine"
# Pages where users upload other people's books: neither a source that can be checked nor one we may use.
UPLOADS = re.compile(r"scribd|studocu|coursehero|chegg|sci-hub|libgen|slideshare|pdfcoffee|vdoc", re.I)
SOURCE = re.compile(r"doi\.org|doi:|https?://|\b(?:18|19|20)\d\d\b")
CODE = re.compile(r'DiagramError\(\s*"(\w+)"|Severity\.\w+,\s*"(\w+)"')
ADAPTER_CODE = re.compile(r'\b_(?:error|issue)\(\s*(?:Severity\.\w+,\s*)?"(\w+)"')
SECONDS = 20  # per call; the page of a user waits for the answer
BAD = (None, "text", True, float("nan"), float("inf"), -1.0, 0.0, 1e300, [], {})


# --- Files --------------------------------------------------------------------------------------


def file_findings(module: str) -> list[tuple[str, str]]:
    """(`missing` or `look`, text) for the files around engine/opd_engine/<module>.py."""
    path = ENGINE / f"{module}.py"
    name = path.stem
    source = path.read_text(encoding="utf-8")
    found = []
    if not SOURCE.search(ast.get_docstring(ast.parse(source)) or ""):
        # Bookkeeping needs no literature, and some modules cite at each function instead.
        found.append(("look", "the module docstring names no source with a year, standard or DOI"))
    if UPLOADS.search(source):
        found.append(("missing", f"source is an upload page ({UPLOADS.search(source).group(0)}): cite the original publication"))

    codes = {a or b for a, b in CODE.findall(source)}
    if "adapters" in path.parts:
        codes |= set(ADAPTER_CODE.findall(source))
    for lang in ("en", "tr"):
        known = json.loads((ROOT / "web" / "locales" / f"{lang}.json").read_text(encoding="utf-8"))["issues"]
        for code in sorted(codes - set(known)):
            found.append(("missing", f"issues.{code} in web/locales/{lang}.json"))
    if re.search(r"raise ValueError", source):
        found.append(("look", "raises ValueError: can one reach the user? Bad input should become an Issue"))

    named = re.compile(rf"(?<![A-Za-z]){name}(?![A-Za-z_])")  # also inside test_<name>.py
    tests = [p for p in (ROOT / "engine" / "tests").glob("test_*.py") if named.search(p.read_text(encoding="utf-8"))]
    if not tests:
        found.append(("missing", "no test in engine/tests names the module"))
    if not named.search((ROOT / "docs" / "VALIDATION.md").read_text(encoding="utf-8")):
        found.append(("look", "docs/VALIDATION.md does not say what the module was checked against"))
    cases = [p.name for p in (ROOT / "validation").glob("*.case.json") if name in p.read_text(encoding="utf-8")]
    if not cases:
        found.append(("look", "no case in validation/ names it: add one if an independent published value exists"))

    runtime = (ENGINE / "runtime.py").read_text(encoding="utf-8")
    if "adapters" not in path.parts:
        if not re.search(rf"(?:from \.{name} import|from \. import {name}\b)", runtime):
            found.append(("look", "runtime.py does not import it, so no screen can reach it"))
        else:
            functions = _functions(runtime, name)
            bootstrap = (ROOT / "web" / "src" / "engine" / "bootstrap.ts").read_text(encoding="utf-8")
            requests = (ROOT / "docs" / "engine-requests.md").read_text(encoding="utf-8")
            for f in functions:
                if f not in bootstrap and f not in requests:
                    found.append(("missing", f"{f} has neither a screen nor an example in docs/engine-requests.md"))
    return found


def _functions(runtime: str, name: str) -> list[str]:
    """The *_json functions of runtime.py that lead to the module, directly or through one step."""
    bodies = {n.name: ast.get_source_segment(runtime, n) or "" for n in ast.parse(runtime).body if isinstance(n, ast.FunctionDef)}
    direct = {f for f, body in bodies.items() if re.search(rf"from \.{name} import|from \. import {name}\b", body)}
    return sorted(f for f, body in bodies.items() if f.endswith("_json") and (f in direct or any(f"{d}(" in body.split("\n", 1)[1] for d in direct)))


# --- Bad input ----------------------------------------------------------------------------------


def numbers(tree: Any, path: tuple = ()) -> Iterator[tuple]:
    if isinstance(tree, dict):
        for key, item in tree.items():
            yield from numbers(item, (*path, key))
    elif isinstance(tree, list):
        for k, item in enumerate(tree):
            yield from numbers(item, (*path, k))
    elif isinstance(tree, (int, float)) and not isinstance(tree, bool):
        yield path


def replaced(tree: Any, path: tuple, new: Any) -> Any:
    tree = copy.deepcopy(tree)
    node = tree
    for key in path[:-1]:
        node = node[key]
    node[path[-1]] = new
    return tree


def _finite(tree: Any) -> bool:
    if isinstance(tree, dict):
        return all(map(_finite, tree.values()))
    if isinstance(tree, list):
        return all(map(_finite, tree))
    return not isinstance(tree, float) or math.isfinite(tree)


def _too_slow(*_: Any) -> None:
    raise TimeoutError(f"no answer within {SECONDS} s")


def limited(call: Any) -> Any:
    """`call` with a time limit, because bad input can also make a solver run forever."""
    if not hasattr(signal, "SIGALRM"):  # Windows: without a limit
        return call

    def run(request: Any) -> Any:
        signal.signal(signal.SIGALRM, _too_slow)
        signal.alarm(SECONDS)
        try:
            return call(request)
        finally:
            signal.alarm(0)
    return run


def input_findings(call: Any, request: dict[str, Any]) -> list[tuple[str, str]]:
    """`call` takes a request and returns the decoded answer."""
    found = []

    def judge(what: str, bad: Any, number: Any = None) -> None:
        try:
            answer = call(bad)
        except Exception as exc:
            found.append(("missing", f"{what}: {type(exc).__name__}: {str(exc)[:80]} instead of an issue"))
            return
        if not isinstance(answer, dict) or "ok" not in answer or "issues" not in answer:
            found.append(("missing", f"{what}: the answer has no `ok` and `issues`"))
        elif not answer["ok"] and not any(i["severity"] == "error" for i in answer["issues"]):
            found.append(("missing", f"{what}: refused without an error"))
        elif answer["ok"] and not _finite(answer):
            found.append(("missing", f"{what}: the answer holds nan or inf"))
        elif answer["ok"] and number is not None:
            found.append(("look", f"{what}: accepted without an error"))

    try:
        good = call(request)
    except Exception as exc:
        return [("missing", f"the valid request fails: {type(exc).__name__}: {str(exc)[:80]}")]
    if not isinstance(good, dict) or not good.get("ok"):
        return [("missing", f"the valid request gives no `ok` answer: {str(good)[:160]}")]
    judge("empty request", {})
    judge("unknown option", {**request, "no_such_option": 1}, 1)
    paths = list(numbers(request))
    for path in paths[:40]:
        for new in BAD:
            judge(f"{'.'.join(map(str, path))} = {new!r}", replaced(request, path, new), new)
    return found


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("module")
    parser.add_argument("--function", help="function of runtime.py, for example cooling_tower_json")
    parser.add_argument("--request", type=Path, help="a file with one valid request")
    parser.add_argument("--doc", type=Path, default=ROOT / "examples" / "flash-drum.opd.json")
    args = parser.parse_args(argv)
    found = file_findings(args.module.removesuffix(".py"))
    if args.function and args.request:
        import inspect

        from opd_engine import runtime

        function = getattr(runtime, args.function)
        first = []
        if "doc_json" in inspect.signature(function).parameters:
            first = [json.dumps(runtime.simulate(json.loads(args.doc.read_text(encoding="utf-8")))["document"])]
        found += input_findings(limited(lambda r: json.loads(function(*first, json.dumps(r)))), json.loads(args.request.read_text(encoding="utf-8")))
    else:
        found.append(("look", "bad input was not tried: give --function and --request"))
    for kind, text in sorted(set(found), key=lambda f: (f[0] != "missing", f[1])):
        print(f"{kind:8} {text}")
    missing = sum(kind == "missing" for kind, _ in set(found))
    print(f"{args.module}: {missing} missing")
    return 1 if missing else 0


if __name__ == "__main__":
    sys.exit(main())
