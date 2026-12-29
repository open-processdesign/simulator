"""Replay the D991 engineering cases and the available Mtogo comparisons."""

from __future__ import annotations

import argparse
import json

from opd_engine.runtime import pressure_swing

# Mtogo et al., section 2.1 and Tables 1, 2 and 4, acetone/methanol.
SOURCE_X = (0.7830, 0.3150)
SOURCE_T = (55.00 + 273.15, 134.80 + 273.15)
SOURCE_HEAT = 31.95e9 / 3600


def q(value, unit):
    return {"value": value, "unit": unit}


def inputs(pair="acetone", *, engineering=False, solve=True):
    if pair == "ethanol":
        components = (("ethanol", "64-17-5"), ("water", "7732-18-5"))
        package, pressures = "WILSON", (90000, 101325)
    else:
        components = (("acetone", "67-64-1"), ("methanol", "67-56-1"))
        package, pressures = "UNIQUAC", (100000, 1000000)
    doc = {"name": "T1518 replay", "components": [
        {"id": name, "name": name, "cas": cas} for name, cas in components],
        "thermo": {"package": package}, "units": [], "streams": []}
    columns = [
        {"pressure": p, "stages": n, "feed_stage": tray, "reflux_ratio": reflux}
        for p, n, tray, reflux in zip(pressures, (16, 20), (8, 10),
                                      (6.0, 4.0) if engineering else (2.15, 0.29))
    ]
    # 298.15 K is an engineering assumption. The paper says room temperature.
    request = {"feed": {"temperature": q(298.15, "K"), "pressure": q(pressures[0], "Pa"),
                        "molar_flow": q(100 / 3.6, "mol/s"),
                        "mole_fractions": {name: 0.5 for name, _ in components}},
               "columns": columns, "recycle_stage": 8, "purity": 0.995, "recovery": 0.995,
               "circulation_factor": 2.5 if engineering else 1.2, "solve": solve}
    return doc, request


def comparison(result):
    xs = [row["fraction"]["value"] for row in result["endpoints"]]
    ts = [row["temperature"]["value"] for row in result["endpoints"]]
    errors = {"x": [x - ref for x, ref in zip(xs, SOURCE_X)],
              "T_K": [t - ref for t, ref in zip(ts, SOURCE_T)],
              "shift": result["shift"]["value"] - (SOURCE_X[1] - SOURCE_X[0])}
    checks = {"x": [abs(e) <= 0.02 for e in errors["x"]],
              "T": [abs(e) <= 3 for e in errors["T_K"]], "shift": abs(errors["shift"]) <= 0.02}
    return {"errors": errors, "checks": checks, "published_reboiler_W": SOURCE_HEAT,
            "matched": False}


def summary(result):
    fields = ("status", "validation", "endpoints", "shift", "estimated_recycle",
              "design_recycle", "solved_recycle", "products", "failures", "component_balances", "issues")
    data = {k: result[k] for k in fields if k in result}
    results = result.get("document", {}).get("results")
    if results:
        data["reboiler_W"] = [results["units"][u]["reboiler_duty"]["value"] for u in ("C1", "C2")]
        data["loop"] = {s: {k: results["streams"][s][k] for k in ("mole_fractions", "molar_flow")}
                        for s in ("Transfer", "Recycle")}
        data["balance"] = results["balance"]["overall"]
    return data


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--screen-only", action="store_true")
    parser.add_argument("--published-settings", action="store_true",
                        help="also solve the conditional case using the published reflux settings")
    args = parser.parse_args()
    engineering = pressure_swing(*inputs(engineering=True, solve=not args.screen_only))
    small = pressure_swing(*inputs("ethanol", solve=False))
    print(json.dumps({"engineering": summary(engineering), "small_shift": summary(small),
                      "comparison": comparison(engineering)}, indent=2, allow_nan=False))
    if args.published_settings:
        conditional = summary(pressure_swing(*inputs()))
        if "reboiler_W" in conditional:
            conditional["relative_reboiler_difference"] = sum(conditional["reboiler_W"]) / SOURCE_HEAT - 1
        print(json.dumps({"conditional_published_settings": conditional}, indent=2, allow_nan=False))
    assert small["status"] == "shift_too_small"
    assert engineering["status"] == ("candidate" if args.screen_only else "solved")


if __name__ == "__main__":
    main()
