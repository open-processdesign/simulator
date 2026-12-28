"""How the elimination of property methods (T1415) does on published azeotropes and second liquids (T1417).

    python scripts/check_method_elimination.py [-j 4] [--later] [--json out.json]

Every method is asked for its own azeotrope at 1 atm and compared with the published one in `tests/data/known_mixtures.json`.
It describes the measurement if it gives the same kind (one or two liquids, or no azeotrope) and the composition and the
temperature within `X` and `T`; it is wrong if it gives another kind or misses by more than `FAR_X` or `FAR_T` of the rule; between
the two it is poor, and either verdict is acceptable. Two things can go wrong: a method that describes the mixture is left out
(`lost`), or a wrong one remains (`kept`). A method that finds no boiling point somewhere gives no answer and is not counted. A mixture takes 10 to 40 s, nearly all of it for CPA, PC-SAFT and PSRK.
"""

from __future__ import annotations

import argparse
import json
import warnings
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

DATA = Path(__file__).resolve().parents[1] / "tests" / "data" / "known_mixtures.json"
X, T = 0.05, 1.5  # mole fraction, K


def mole_fraction(w: float, first: float, second: float) -> float:
    return w / first / (w / first + (1 - w) / second)


def document(mixture: dict, cas: dict[str, str]) -> dict:
    return {"components": [{"id": f"c{k}", "name": name, "cas": cas[name]} for k, name in enumerate(mixture["components"])], "thermo": {"package": "PR"}}


def describes(mixture: dict, row: dict, x: float | None, X: float = X, T: float = T) -> bool:
    """Whether a row of `behaviour` agrees with the publication."""
    boils_with_two = any(liquid["boiling"] for liquid in row["liquids"])
    if mixture["kind"] == "none":
        return row["status"] == "searched" and not row["azeotropes"] and not boils_with_two
    if (mixture["kind"] == "heterogeneous") != boils_with_two:
        return False
    return any(abs(a["x"] - x) <= X and abs(a["temperature"] - mixture["temperature_C"] - 273.15) <= T for a in row["azeotropes"])


def check(mixture: dict, cas: dict[str, str], methods: list[str] | None = None, answers: list[dict] | None = None) -> dict:
    warnings.filterwarnings("ignore")
    from chemicals import MW

    from opd_engine import runtime
    from opd_engine.methods import elimination as module

    doc = document(mixture, cas)
    found = {"methods": answers} if answers else runtime.method_behaviour(doc, {"methods": methods} if methods else {})
    judged = runtime.eliminate_methods(doc, {"behaviour": found["methods"]})
    x = mole_fraction(mixture["mass_fraction"], *(MW(cas[name]) for name in mixture["components"])) if "mass_fraction" in mixture else None
    rows = {m["method"]: m["pairs"][0] for m in found["methods"] if m["pairs"] and module._word(m["pairs"][0])}
    if not methods or "IDEAL" in methods:
        rows["IDEAL"] = {"status": "searched", "azeotropes": [], "liquids": []}
    good = {m: describes(mixture, row, x) for m, row in rows.items()}
    wrong = {m for m, row in rows.items() if not describes(mixture, row, x, module.FAR_X, module.FAR_T)}
    reasons = {m["method"]: [r["code"] for r in m["reasons"]] for m in judged["methods"]}
    return {"components": mixture["components"], "kind": mixture["kind"], "x": x, "fact": (judged["facts"] + judged["open"])[0], "answers": found["methods"],
            "lost": {m: reasons[m] for m, ok in good.items() if ok and reasons[m]}, "kept": sorted(m for m in wrong if not reasons[m]),
            "right": [m for m, ok in good.items() if ok and not reasons[m]], "poor": [m for m, ok in good.items() if not ok and m not in wrong and not reasons[m]],
            "out": [m for m, ok in good.items() if not ok and reasons[m]]}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("-j", type=int, default=4)
    parser.add_argument("--json")
    parser.add_argument("--later", action="store_true", help="the 13 pairs that were added for D943")
    args = parser.parse_args()
    data = json.loads(DATA.read_text(encoding="utf-8"))
    with ProcessPoolExecutor(args.j) as pool:
        jobs = [pool.submit(check, m, data["cas"]) for m in data["later" if args.later else "mixtures"]]
        rows = []
        for job in jobs:
            r = job.result()
            rows.append(r)
            fact = r["fact"]
            known = fact["why_open"] or ("two liquids" if fact["split"] else "azeotrope" if fact["azeotrope"] else "no azeotrope" if fact["azeotrope"] is False else "one liquid")
            print(f"{' – '.join(r['components'])}: published {r['kind']}, known {known}; left out {len(r['out'])}, remain {len(r['right'])}"
                  f"; lost {r['lost'] or 0}; kept {', '.join(r['kept']) or 0}", flush=True)
    print(f"{len(rows)} mixtures: {sum(len(r['lost']) for r in rows)} lost, {sum(len(r['kept']) for r in rows)} kept, "
          f"{sum(len(r['right']) for r in rows)} rightly remain, {sum(len(r['poor']) for r in rows)} poor ones remain, {sum(len(r['out']) for r in rows)} rightly left out")
    if args.json:
        Path(args.json).write_text(json.dumps(rows), encoding="utf-8")


if __name__ == "__main__":
    main()
