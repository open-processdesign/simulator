"""Replay the D990 engineering comparison and its cooling-water refusal."""
import json
from pathlib import Path
from time import monotonic

from opd_engine.runtime import compare_absorber_json


def cooling_water_request(request):
    return {
        **request,
        "feed_temperature": 400,
        "feed_pressure": 1_800_000,
        "ordinary": {**request["ordinary"], "pressure": 1_800_000, "stages": 5,
                     "feed_stage": 3, "reflux_min": 1.5, "reflux_max": 5},
    }


def condenser(answer):
    return next(row for row in answer["ordinary"]["utilities"]["loads"]
                if row["id"] == "COLUMN/condenser_duty")


def run(request):
    return json.loads(compare_absorber_json(json.dumps(request)))


def main():
    request = json.loads(Path(__file__).with_name("request.json").read_text(encoding="utf-8"))
    started = monotonic()
    cold = run(request)
    assert cold["status"] == "matched", cold["issues"]
    assert cold["validation"] == "not_validated"
    assert condenser(cold)["utility"] == "refrigeration"
    assert cold["cost"]["status"] == "ordinary_lower"
    solvent = cold["solvent"]
    assert solvent["loss"]["value"] > 0 and solvent["recovered_rate"]["value"] > 0
    assert abs(solvent["makeup_minus_loss"]["value"]) <= 1e-4 * solvent["makeup"]["value"]
    for name in ("ordinary", "absorber"):
        route = cold[name]
        print(f"{name} products")
        for component, row in route["products"].items():
            print(f"  {component}: " + ", ".join(f"{key}={q['value']:.9g}" for key, q in row.items()))
        for load in route["utilities"]["loads"]:
            print(f"  {load['id']} {load['utility']} {load['duty']['value']:.6g} W")
        balance = route["document"]["results"]["balance"]
        for kind in ("mass_error", "energy_error"):
            entries = [balance["overall"], *balance["units"].values()]
            print(f"  maximum {kind} {max(abs(row[kind]['value']) for row in entries):.6g}")
        print("  maximum component error "
              f"{max(abs(row['error']['value']) for row in balance['components'].values()):.6g} mol/s")
    print("Solvent", json.dumps(solvent))
    print("Operating cost", json.dumps(cold["cost"]))

    warm = run(cooling_water_request(request))
    assert warm["status"] == "refused" and warm["issues"] == ["no_refrigeration_needed"], warm["issues"]
    assert warm["offered"] is False and "absorber" not in warm and "cost" not in warm
    load = condenser(warm)
    assert load["utility"] == "cooling_water"
    print(f"Refusal: {load['utility']} at {load['low_temperature']['value']:.6f} K, "
          f"{load['duty']['value']:.6g} W")
    print(f"Replay passed in {monotonic() - started:.1f} s")


if __name__ == "__main__":
    main()
