"""Compare the recycle methods of the reference engine on the same flowsheets (T290).

Prints, for every example file with a recycle loop and every method, whether it converged,
the iterations, the passes through the loop (Newton's Jacobian passes included) and the
time. A pass is the cost that counts: every pass solves every unit of the loop once.

    python engine/scripts/compare_recycle_methods.py [--markdown]
"""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path

from opd_engine.adapters.recycle import METHODS
from opd_engine.adapters.reference import ReferenceAdapter

EXAMPLES = Path(__file__).resolve().parents[2] / "examples"


def cases() -> list[tuple[str, dict]]:
    out = []
    for path in sorted(EXAMPLES.glob("*.opd.json")):
        doc = json.loads(path.read_text(encoding="utf-8"))
        doc.pop("results", None)
        doc.pop("study", None)
        result = ReferenceAdapter().simulate(doc)
        if any(i.code == "recycle_converged" for i in result.issues):
            out.append((path.name.removesuffix(".opd.json"), doc))
    return out


def compare() -> list[dict]:
    rows = []
    for name, doc in cases():
        for method in METHODS:
            start = time.perf_counter()
            result = ReferenceAdapter(recycle_method=method, max_iterations=500).simulate(doc)
            seconds = time.perf_counter() - start
            loops = [i.params for i in result.issues if i.code == "recycle_converged"]
            rows.append({"case": name, "method": method, "converged": result.converged,
                         "iterations": sum(p["iterations"] for p in loops) if result.converged else None,
                         "passes": sum(p["passes"] for p in loops) if result.converged else None,
                         "seconds": round(seconds, 2)})
    return rows


def main() -> None:
    rows = compare()
    if "--markdown" in sys.argv:
        print("| Case | Method | Converged | Iterations | Loop passes | Time [s] |")
        print("|---|---|---|---|---|---|")
        for r in rows:
            print(f"| {r['case']} | {r['method']} | {'yes' if r['converged'] else 'no'} | "
                  f"{r['iterations'] if r['iterations'] is not None else '–'} | "
                  f"{r['passes'] if r['passes'] is not None else '–'} | {r['seconds']} |")
    else:
        print(json.dumps(rows, indent=2))


if __name__ == "__main__":
    main()
