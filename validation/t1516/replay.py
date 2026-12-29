"""Replay the D985 engineering offer and refusal through the sequence API."""
import argparse
from math import fsum
from time import monotonic

from opd_engine import runtime


def case(vf, mode="offer"):
    ids = ["propane", "pentane", "hexane"]
    cas_numbers = ("74-98-6", "109-66-0", "110-54-3")
    pressure, minimum = 500000, 0.95
    if mode == "alkane":
        ids = ["pentane", "hexane", "heptane"]
        cas_numbers = ("109-66-0", "110-54-3", "142-82-5")
        pressure, minimum = 101325, 0.98
    document = {"name": "D985 alkanes", "thermo": {"package": "PR"},
                "components": [{"id": c, "name": c, "cas": cas}
                               for c, cas in zip(ids, cas_numbers)]}
    request = {"feed": {"pressure": {"value": pressure, "unit": "Pa"},
                       "molar_flow": {"value": 100, "unit": "mol/s"},
                       "vapor_fraction": {"value": vf, "unit": "1"},
                       "mole_fractions": dict.fromkeys(ids, 1 / 3)},
               "targets": [{"component": c, "purity": minimum, "recovery": minimum} for c in ids],
               "feed_flash": {}}
    return document, request


def checked(response):
    assert response["ok"], response["issues"]
    return response["comparison"]


def audit(result, candidate, request):
    doc = result["document"]
    states = doc["results"]["streams"]
    units = doc["results"]["units"]
    feed = states[next(s["id"] for s in doc["streams"] if s["from"]["unit"] == "FEED-1")]
    outlets = [states[s] for s in candidate["products"].values()]

    def flow(state, c):
        return state["molar_flow"]["value"] * state["mole_fractions"].get(c, 0)

    for target, product in zip(request["targets"], result["products"], strict=True):
        c = target["component"]
        state = states[product["stream"]]
        purity = state["mole_fractions"][c]
        recovery = flow(state, c) / flow(feed, c)
        residual = fsum(flow(s, c) for s in outlets) - flow(feed, c)
        assert abs(residual) <= max(1e-9, 1e-4 * flow(feed, c))
        assert abs(purity - product["purity"]["value"]) <= 1e-12
        assert abs(recovery - product["recovery"]["value"]) <= 1e-12
        assert purity >= target["purity"] and recovery >= target["recovery"]
        print(f"  {c}: purity {purity:.9f}, recovery {recovery:.9f}, component residual {residual:.6g} mol/s")
    for name in ("molar_flow", "mass_flow"):
        error = fsum(s[name]["value"] for s in outlets) - feed[name]["value"]
        assert abs(error) <= 1e-4 * feed[name]["value"]
        print(f"  {name} error {error:.6g} {feed[name]['unit']}")
    net_heat = 0
    for uid, unit in units.items():
        for key in ("duty", "reboiler_duty", "condenser_duty"):
            if key in unit:
                duty = unit[key]["value"]
                net_heat += duty
                print(f"  {uid} {key} {duty:.8g} W")
    hin = feed["enthalpy_flow"]["value"]
    hout = fsum(s["enthalpy_flow"]["value"] for s in outlets)
    energy = hout - hin - net_heat
    assert abs(energy) <= 1e-3 * max(1, abs(hin), abs(hout), abs(net_heat))
    print(f"  Energy error {energy:.6g} W")


def run(mode):
    start = monotonic()
    doc, request = case(0 if mode == "refuse" else 0.02, mode)
    generated = checked(runtime.distillation_sequences(doc, request))
    screened = checked(runtime.screen_sequences(generated))
    direct, indirect = screened["candidates"]
    print(f"D985 {mode}. Not validated.", flush=True)
    for row in (direct, indirect):
        print(row["id"], row["structure"], row["screening"]["status"],
              [r["code"] for r in row["screening"]["reasons"]], row["feed_flash"]["status"],
              row["feed_flash"]["issues"], flush=True)
        assert row["validation"] == "not_validated"
    assert indirect["feed_flash"]["issues"] == ["requires_direct_light_cut"]
    gate = direct["feed_flash"]
    for f in gate["figures"]:
        print(f"  {f['source'].get('stream', '')} {f['quantity']} {f['value']:.9g} {f['unit']}")
    if mode == "refuse":
        assert gate["status"] == "refused" and "phase_fraction_outside_window" in gate["issues"]
        return True
    assert gate["status"] == "offered"
    evaluated = checked(runtime.evaluate_sequences(screened, {"candidate": direct["id"]}))["candidates"][0]
    baseline = evaluated["rigorous"]
    study = evaluated["feed_flash"]
    print(f"Baseline {baseline['status']}: {baseline['reasons']}", flush=True)
    if baseline["status"] == "solved":
        audit(baseline, evaluated, request)
    linked = study.get("rigorous")
    print(f"Flash {study['status']}: {study['issues']}")
    if linked:
        print(f"  Finite-stage result {linked['status']}: {linked['reasons']}")
        if linked["status"] == "solved":
            audit(linked, evaluated, request)
            for base, flash in zip(baseline["products"], linked["products"], strict=True):
                for name in ("purity", "recovery"):
                    assert abs(base[name]["value"] - flash[name]["value"]) <= 1e-5
    for f in study["figures"]:
        if f["unit"].startswith("USD") or f["quantity"].endswith("_difference"):
            print(f"  {f['source'].get('unit', '')} {f['quantity']} {f['value']:.9g} {f['unit']}")
    print(f"Utility verdict {study.get('utility_verdict')}. Runtime {monotonic() - start:.2f} s")
    if mode == "offer":
        return (baseline["status"] == "not_converged" and study["issues"] == ["baseline_not_solved"]
                or study["status"] in ("compared", "cost_incomplete"))
    return study["status"] == "compared" and study["utility_verdict"] == "cannot_be_distinguished"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("case", choices=("offer", "refuse", "alkane", "all"), default="all", nargs="?")
    args = parser.parse_args()
    modes = ("offer", "refuse", "alkane") if args.case == "all" else (args.case,)
    raise SystemExit(0 if all([run(mode) for mode in modes]) else 1)
