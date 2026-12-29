"""Replay both D984 engineering cases through the public sequence engine API."""
from __future__ import annotations

import argparse
import os
from time import monotonic

for variable in ("OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "OMP_NUM_THREADS"):
    os.environ[variable] = "1"

COMPONENTS = (("pentane", "109-66-0"), ("hexane", "110-54-3"), ("heptane", "142-82-5"))
IDS = [name for name, _ in COMPONENTS]


def case(kind):
    document = {"name": "D984 alkanes", "thermo": {"package": "PR"},
                "components": [{"id": name, "cas": cas, "name": name} for name, cas in COMPONENTS]}

    def feed(rate, fractions):
        return {"pressure": {"value": 101325, "unit": "Pa"}, "molar_flow": {"value": rate, "unit": "mol/s"},
                "vapor_fraction": {"value": 0, "unit": "1"}, "mole_fractions": dict(zip(IDS, fractions))}

    minima = {"purity": 0.98, "recovery": 0.98}
    if kind == "feeds":
        return document, {"feeds": [feed(50, (1 / 2, 1 / 3, 1 / 6)), feed(50, (1 / 6, 1 / 3, 1 / 2))],
                          "targets": [dict(component=c, **minima) for c in IDS]}
    return document, {"feed": feed(100, [1 / 3] * 3),
                      "product_groups": [dict(components=IDS[:1], **minima),
                                         dict(components=IDS[1:], **minima,
                                              composition_ranges={c: [0.45, 0.55] for c in IDS[1:]})]}


def audit(candidate, request):
    """Check reported products and external boundaries from streams and duties."""
    result = candidate["rigorous"]
    document = result["document"]
    state = document["results"]["streams"]
    units = document["results"]["units"]
    starts = [s["id"] for s in document["streams"] if s["from"]["unit"].startswith("FEED-")]
    ends = list(candidate["products"].values())
    inputs = request["feeds"] if "feeds" in request else [request["feed"]]
    fed = {c: sum(s["molar_flow"]["value"] * s["mole_fractions"][c] for s in inputs) for c in IDS}

    def flow(sid, component):
        return state[sid]["molar_flow"]["value"] * state[sid]["mole_fractions"].get(component, 0.0)

    def total(sids, name):
        return sum(state[sid][name]["value"] for sid in sids)

    residuals = {}
    for c in IDS:
        entering = sum(flow(s, c) for s in starts)
        assert abs(entering - fed[c]) <= 1e-9
        residuals[c] = sum(flow(s, c) for s in ends) - entering
        assert abs(residuals[c]) <= max(1e-9, 1e-4 * entering)
    molar_error = total(ends, "molar_flow") - total(starts, "molar_flow")
    assert abs(molar_error) <= 1e-4 * total(starts, "molar_flow")
    mass_error = total(ends, "mass_flow") - total(starts, "mass_flow")
    assert abs(mass_error) <= 1e-4 * total(starts, "mass_flow")
    net_heat = sum(units[col["unit"]][duty]["value"]
                   for col in candidate["columns"] for duty in ("reboiler_duty", "condenser_duty"))
    enthalpy_in, enthalpy_out = (total(sids, "enthalpy_flow") for sids in (starts, ends))
    energy_error = enthalpy_out - enthalpy_in - net_heat
    assert abs(energy_error) <= 1e-3 * max(1, abs(enthalpy_in), abs(enthalpy_out), abs(net_heat))
    print(f"  Overall residuals: {molar_error:.6g} mol/s, {mass_error:.6g} kg/s, {energy_error:.6g} W")
    print("  Components (mol/s): " + ", ".join(f"{c} {value:.6g}" for c, value in residuals.items()))
    if "feeds" in request:
        mixer = next(s["id"] for s in document["streams"] if s["from"]["unit"] == "MIX-1")
        mixed = state[mixer]
        mixer_error = mixed["enthalpy_flow"]["value"] - enthalpy_in
        assert abs(mixer_error) <= 1e-3 * max(1, abs(enthalpy_in))
        assert mixed["pressure"]["value"] == min(s["pressure"]["value"] for s in inputs)
        print(f"  Mixer: {mixed['temperature']['value']:.6f} K, vapour fraction "
              f"{mixed['vapor_fraction']['value']:.6g}, enthalpy residual {mixer_error:.6g} W")
    targets = request["product_groups"] if "product_groups" in request else request["targets"]
    for spec, product in zip(targets, result["products"], strict=True):
        members = spec["components"] if "components" in spec else [spec["component"]]
        stream = product["stream"]
        purity = sum(state[stream]["mole_fractions"][c] for c in members)
        recovery = sum(flow(stream, c) for c in members) / sum(fed[c] for c in members)
        assert abs(product["purity"]["value"] - purity) <= 1e-12
        assert abs(product["recovery"]["value"] - recovery) <= 1e-12
        assert purity >= spec["purity"] and recovery >= spec["recovery"]
        print(f"  {' / '.join(members)}: purity {purity:.9f}, recovery {recovery:.9f}")
        for c, (low, high) in spec.get("composition_ranges", {}).items():
            x = state[stream]["mole_fractions"][c]
            assert low <= x <= high
            print(f"    {c}: {x:.9f} mol/mol")


def run(kind):
    from opd_engine.runtime import distillation_sequences, evaluate_sequences, screen_sequences

    start = monotonic()
    document, request = case(kind)
    generated = distillation_sequences(document, request)
    assert generated["ok"], generated["issues"]
    screened = screen_sequences(generated["comparison"])
    assert screened["ok"], screened["issues"]
    evaluated = evaluate_sequences(screened["comparison"])
    assert evaluated["ok"], evaluated["issues"]
    found = evaluated["comparison"]
    candidates = found["candidates"]
    expected = ["A/BC, B/C", "AB/C, A/B"] if kind == "feeds" else ["A/BC"]
    assert [c["structure"] for c in candidates] == expected
    passed = True
    for c in candidates:
        result = c["rigorous"]
        print(f"{kind} {c['id']} {c['structure']} | {result['status']} | "
              f"{c['screening']['reasons']} | {result['reasons']}")
        assert c["validation"] == "not_validated"
        if result["status"] == "solved":
            audit(c, request)
        else:
            passed = False
    print(f"{kind}: {monotonic() - start:.2f} s")
    return passed


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("case", choices=("feeds", "group", "both"), default="both", nargs="?")
    args = parser.parse_args()
    print("T1515, D984. Not validated.", flush=True)
    cases = ("feeds", "group") if args.case == "both" else (args.case,)
    raise SystemExit(0 if all([run(kind) for kind in cases]) else 1)
