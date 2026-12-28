"""Replay the D983 engineering case or the Mtogo et al. table checks."""
from __future__ import annotations

import argparse
from decimal import Decimal
import os
from time import monotonic

for variable in ("OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "OMP_NUM_THREADS"):
    os.environ[variable] = "1"

# Tables 3 and 4, doi:10.1021/acsomega.2c05959. Temperature °C, heat GJ/h.
# hot, cold, printed difference, base heating, integrated heating, printed saving %
TABLES = {
    "THF / water": ("145.08", "102.38", "42.70", "7.85", "5.31", "32.36"),
    "Acetone / methanol": ("134.93", "66.54", "68.39", "31.95", "18.10", "43.35"),
    "Acetone / chloroform": ("143.21", "66.37", "76.84", "75.41", "41.40", "45.10"),
    "Acetonitrile / water": ("129.88", "80.10", "49.78", "11.83", "7.45", "37.02"),
}


def published():
    passed = True
    for mixture, values in TABLES.items():
        hot, cold, difference, base, integrated, saving = map(Decimal, values)
        approach = hot - cold
        decrease = base - integrated
        reduction = 100 * decrease / base
        ok = approach >= 10 and abs(approach - difference) <= Decimal("0.015")
        ok = ok and abs(reduction - saving) <= Decimal("0.15")
        passed &= ok
        print(f"{mixture}: {approach} K, external heating reduction {decrease} GJ/h, "
              f"{reduction:.4f}% vs {saving}% printed. {'Pass' if ok else 'Gap'}.")
    print("Individual duties and independent sizing checks are partial.")
    return passed


def engineering():
    from opd_engine.runtime import distillation_sequences, evaluate_sequences
    from opd_engine.synthesis.screening import screening

    components = (("pentane", "109-66-0"), ("hexane", "110-54-3"), ("heptane", "142-82-5"))
    document = {"name": "D983 alkanes", "thermo": {"package": "PR"},
                "components": [{"id": name, "cas": cas, "name": name} for name, cas in components]}
    request = {"feed": {"pressure": {"value": 101325, "unit": "Pa"},
                        "molar_flow": {"value": 100, "unit": "mol/s"},
                        "vapor_fraction": {"value": 0, "unit": "1"},
                        "mole_fractions": {name: 1 / 3 for name, _ in components}},
               "targets": [{"component": name, "purity": 0.98, "recovery": 0.98} for name, _ in components],
               "pressure_selection": {}, "heat_integration": {"donor": "second"}}
    start = monotonic()
    generated = distillation_sequences(document, request)
    if not generated["ok"]:
        print(generated["issues"])
        return False
    screened = screening(generated["comparison"])
    if not screened["ok"]:
        print(screened["issues"])
        return False
    solved = evaluate_sequences(screened["comparison"], {"candidate": "SEQ-1"})
    if not solved["ok"]:
        print(solved["issues"])
        return False
    candidate = solved["comparison"]["candidates"][0]
    link = candidate.get("heat_integration")
    if link is None:
        print(solved["comparison"].get("halted") or candidate["rigorous"]["reasons"])
        return False
    print(f"{candidate['structure']} | {link['donor']} to {link['receiver']} | "
          f"{link['status']} | {monotonic() - start:.2f} s", flush=True)
    print(f"Issues: {link['issues']}")
    for figure in link["figures"]:
        where = figure["source"].get("unit", "pair")
        print(f"{where:20s} {figure['quantity']:45s} {figure['value']:14.8g} {figure['unit']} "
              f"[{figure['source']['ref']}]")
    for kind, result in (("baseline", candidate["rigorous"]), ("coupled", link.get("rigorous") or {})):
        for product in result.get("products", []):
            print(f"{kind} {product['component']}: purity {product['purity']['value']:.9f}, "
                  f"recovery {product['recovery']['value']:.9f}")
    return link["status"] == "coupled"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--published-only", action="store_true")
    args = parser.parse_args()
    print("T1514. Not validated.", flush=True)
    tables_ok = published()
    engineering_ok = args.published_only or engineering()
    raise SystemExit(0 if tables_ok and engineering_ok else 1)
