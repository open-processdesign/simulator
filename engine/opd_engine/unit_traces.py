"""Reference-adapter calculation traces for equipment (T312).

These private builders format converged SI quantities in the T130 format. They
make no property calls and do not repeat flashes, integrations, or ratings.
Energy and component balances follow Felder et al. (see adapters/trace.py).
Pump work uses the incompressible liquid model, gas-machine work uses the
reference adapter's P-S flash or differential polytropic model, and exchanger
conductance uses the solver's zone grid. See the respective solver docstrings
for equipment model references and limits. Reactor energy flows include ideal-gas
formation enthalpies at 298.15 K. Kinetic traces use the steady balances in
adapters/kinetics.py (Fogler); column traces use the Fenske-Underwood-Gilliland
and bubble-point methods in adapters/reference.py and adapters/column.py
(Seader, Henley & Roper). The iterations of the columns come from solver_traces.py
(T1408); those of the property calculations are omitted.
"""

import math

from .adapters.trace import PACKAGE_REFERENCES, q, step, table, trace
from .solver_traces import bubble_point, target_search


def _build(builder, args):
    """A trace is optional, including when its data cannot be serialized."""
    try:
        result = builder(*args)
        for item in result["steps"]:
            if any(not math.isfinite(v["value"]) for v in item.get("values", {}).values()):
                return None
            if any(not math.isfinite(v) for row in item.get("table", {}).get("rows", ())
                   for v in row["values"]):
                return None
        return result
    except Exception:
        return None


def _pressure(unit, feed, out):
    if "pressure_increase" in unit.specs:
        return step("machine.pressure_increase", {
            "pressure_in": q(feed.P, "Pa"), "pressure_increase": q(unit.specs["pressure_increase"].value, "Pa"),
            "pressure": q(out.P, "Pa"),
        })
    key = ("common.pressure_spec" if "pressure" in unit.specs else
           "common.pressure_drop" if "pressure_drop" in unit.specs else "common.pressure_same")
    return step(key, {"pressure_in": q(feed.P, "Pa"), "pressure_drop": q(feed.P - out.P, "Pa"),
                      "pressure": q(out.P, "Pa")})


def _ph(out, target):
    return step("common.flash_ph", {
        "pressure": q(out.P, "Pa"), "enthalpy_out": q(target, "J/mol"),
        "temperature": q(out.T, "K"), "vapor_fraction": q(out.VF, "1"),
    })


def _valve(unit, feed, out):
    return trace([_pressure(unit, feed, out), step("valve.isenthalpic", {
        "enthalpy_in": q(feed.H, "J/mol"), "enthalpy_out": q(feed.H, "J/mol"),
    }), _ph(out, feed.H)], ["felder"])


def _pump(unit, feed, out, volume, eta, power, target):
    return trace([_pressure(unit, feed, out), step("pump.work", {
        "molar_flow": q(feed.F, "mol/s"), "liquid_molar_volume": q(volume, "m3/mol"),
        "pressure_increase": q(out.P - feed.P, "Pa"), "efficiency": q(eta, "1"), "power": q(power, "W"),
    }), step("machine.enthalpy_rise", {
        "enthalpy_in": q(feed.H, "J/mol"), "enthalpy_out": q(target, "J/mol"),
        "power": q(power, "W"), "molar_flow": q(feed.F, "mol/s"),
    }), _ph(out, target)], ["felder"])


def _isentropic(unit, feed, out, eta, power, iso, expanding):
    entropy, iso_temperature, iso_enthalpy, delta, target = iso
    return trace([_pressure(unit, feed, out), step("machine.isentropic_state", {
        "pressure": q(out.P, "Pa"), "entropy_in": q(entropy, "J/mol/K"),
        "isentropic_temperature": q(iso_temperature, "K"), "isentropic_enthalpy": q(iso_enthalpy, "J/mol"),
    }), step("machine.expansion_work" if expanding else "machine.compression_work", {
        "molar_flow": q(feed.F, "mol/s"), "efficiency": q(eta, "1"),
        "isentropic_enthalpy": q(iso_enthalpy, "J/mol"), "enthalpy_in": q(feed.H, "J/mol"),
        "enthalpy_change": q(delta, "J/mol"), "enthalpy_out": q(target, "J/mol"),
        "power": q(power, "W"),
    }), _ph(out, target)], ["felder"])


def _polytropic(unit, feed, out, eta, power, target):
    return trace([_pressure(unit, feed, out), step("machine.polytropic_state", {
        "pressure_in": q(feed.P, "Pa"), "pressure": q(out.P, "Pa"), "efficiency": q(eta, "1"),
        "enthalpy_in": q(feed.H, "J/mol"), "enthalpy_out": q(target, "J/mol"),
    }), step("machine.polytropic_work", {
        "molar_flow": q(feed.F, "mol/s"), "enthalpy_in": q(feed.H, "J/mol"),
        "enthalpy_out": q(target, "J/mol"), "power": q(power, "W"),
    }), _ph(out, target)], ["felder"])


def _exchanger(unit, hot, cold, hot_out, cold_out, results, profile):
    co_current = unit.options.get("flow") == "co_current"
    hot_end = "approach_inlet_end" if co_current else "approach_hot_end"
    cold_end = "approach_outlet_end" if co_current else "approach_cold_end"
    temperatures = {
        "hot_inlet_temperature": q(hot.T, "K"), "cold_inlet_temperature": q(cold.T, "K"),
        **{k: results[k] for k in ("hot_outlet_temperature", "cold_outlet_temperature", hot_end, cold_end, "lmtd")},
    }
    series = profile["series"]
    grid = table([("Q", "W"), ("T_hot", "K"), ("T_cold", "K")], [
        (str(i), [duty, th, tc])
        for i, (duty, th, tc) in enumerate(zip(profile["axis"]["values"],
                                               series["hot_temperature"]["values"],
                                               series["cold_temperature"]["values"]))
    ])
    if "hot_outlet_temperature" in unit.specs:
        mode = "exchanger.hot_temperature"
    elif "cold_outlet_temperature" in unit.specs:
        mode = "exchanger.cold_temperature"
    elif "duty" in unit.specs:
        mode = "exchanger.specified_duty"
    elif "geometry" in unit.options:
        mode = "exchanger.geometry_rating"
    else:
        mode = "exchanger.ua_rating"
    duty_values = {
        "hot_molar_flow": q(hot.F, "mol/s"), "cold_molar_flow": q(cold.F, "mol/s"),
        "hot_enthalpy_in": q(hot.H, "J/mol"), "hot_enthalpy_out": q(hot_out.H, "J/mol"),
        "cold_enthalpy_in": q(cold.H, "J/mol"), "cold_enthalpy_out": q(cold_out.H, "J/mol"),
        "hot_pressure": q(hot_out.P, "Pa"), "cold_pressure": q(cold_out.P, "Pa"),
        **{k: results[k] for k in ("duty", "area", "u_overall", "f_correction") if k in results},
    }
    if "ua" in unit.specs:
        duty_values["specified_ua"] = q(unit.specs["ua"].value, "W/K")
    elif "u_overall" in unit.specs:
        duty_values["specified_u"] = q(unit.specs["u_overall"].value, "W/m2/K")
        duty_values["specified_area"] = q(unit.specs["area"].value, "m2")
    if mode in ("exchanger.geometry_rating", "exchanger.ua_rating"):
        duty_values["ua"] = results["ua"]
    return trace([step(mode, duty_values),
                  step("exchanger.lmtd_co_current" if co_current else "exchanger.lmtd_counter_current",
                       temperatures),
                  step("exchanger.zoned_ua", {
                      k: results[k] for k in ("duty", "zones", "minimum_approach", "mean_temperature_difference", "ua")
                  }, grid)], ["felder"])


def _component_split(unit, feed, outlets, ids, rates, top, bottom, temperature, pressure, enthalpy_out, duty):
    recoveries = unit.options["recoveries"]
    rows = [(cid, [float(recoveries.get(cid, 0.0)), n, t, b])
            for cid, n, t, b in zip(ids, rates, top, bottom)]
    return trace([_pressure(unit, feed, outlets["top"]),
                  step("separator.recoveries", {
                      "molar_flow": q(feed.F, "mol/s"), "top_flow": q(outlets["top"].F, "mol/s"),
                      "bottom_flow": q(outlets["bottom"].F, "mol/s"), "temperature": q(temperature, "K"),
                      "pressure": q(pressure, "Pa"),
                  }, table([("recovery", "1"), ("feed", "mol/s"), ("top", "mol/s"), ("bottom", "mol/s")], rows)),
                  step("separator.energy_balance", {
                      "molar_flow": q(feed.F, "mol/s"), "enthalpy_in": q(feed.H, "J/mol"),
                      "enthalpy_rate_out": q(enthalpy_out, "W"), "duty": q(duty, "W"),
                  }, table([("F", "mol/s"), ("h", "J/mol")],
                           [(port, [out.F, out.H]) for port, out in outlets.items() if out.H is not None]))],
                 ["felder"])


def _multiphase(unit, feed, outlets, package, temperature, pressure, vf, enthalpy, duty, phases, found=None):
    # Phase fractions and sorted outlet labels are taken before conversion to molar flows.
    rows = [(port, [fraction, outlets[port].F]) for port, fraction in phases]
    refs = ["felder"]
    if package in PACKAGE_REFERENCES:
        refs.append(PACKAGE_REFERENCES[package])
    equilibrium_key = ("separator.pure_phase" if sum(z > 0 for z in feed.zs) == 1 else
                       "separator.three_phase" if "vapor" in outlets else "separator.decanter")
    return trace([_pressure(unit, feed, next(iter(outlets.values()))), *([found] if found else []),
                  step(equilibrium_key, {
                      "temperature": q(temperature, "K"), "pressure": q(pressure, "Pa"),
                      "vapor_fraction": q(vf, "1"), "molar_flow": q(feed.F, "mol/s"),
                  }, table([("phase_fraction", "1"), ("F", "mol/s")], rows)),
                  step("common.energy_balance", {
                      "molar_flow": q(feed.F, "mol/s"), "enthalpy_in": q(feed.H, "J/mol"),
                      "enthalpy_out": q(enthalpy, "J/mol"), "duty": q(duty, "W"),
                  })], refs)


def _pipe(feed, out, spec, mass_flow, method, solved, drop):
    profile = solved["profile"]
    rows = [(str(i), [row["position"], row["P"], row["x"], row["velocity"]])
            for i, row in enumerate(profile)]
    return trace([step("pipe.isenthalpic_march", {
        "length": q(spec["pipe_length"].value, "m"), "diameter": q(spec["pipe_diameter"].value, "m"),
        "roughness": q(spec["pipe_roughness"].value if "pipe_roughness" in spec else 0, "m"),
        "rise": q(spec["pipe_elevation"].value if "pipe_elevation" in spec else 0, "m"),
        "mass_flow": q(mass_flow, "kg/s"), "enthalpy_in": q(feed.H, "J/mol"),
        "segments": q(solved["segments"], "1"),
    }, table([("position", "m"), ("segment_pressure", "Pa"), ("mass_quality", "1"), ("velocity", "m/s")], rows)),
        step("pipe.pressure_balance", {
            "pressure_in": q(feed.P, "Pa"), "pressure": q(out.P, "Pa"),
            "friction": q(solved["friction"], "Pa"), "elevation": q(solved["elevation"], "Pa"),
            "fittings": q(solved["fittings"], "Pa"), "fittings_k": q(solved["fittings_k"], "1"),
            "pressure_drop": drop,
        })], ["felder", f"pipe.{method}"])


def _multistage(unit, feed, out, eta, target, power, cooling, rows):
    columns = [("pressure_in", "Pa"), ("pressure", "Pa"), ("enthalpy_in", "J/mol"),
               ("isentropic_enthalpy", "J/mol"), ("enthalpy_out", "J/mol"), ("hot_outlet_temperature", "K"),
               ("temperature", "K"), ("power", "W"), ("intercooling_duty", "W")]
    return trace([_pressure(unit, feed, out), step("machine.intercooled_stages", {
        "molar_flow": q(feed.F, "mol/s"), "efficiency": q(eta, "1"), "intercool_temperature": q(target, "K"),
        "power": q(power, "W"), "intercooling_duty": q(cooling, "W"), "temperature": q(out.T, "K"),
    }, table(columns, rows))], ["felder"])


def _reactor(unit, feed, out, ids, incoming, outgoing, H_in, H_out, results, summary):
    steps = [_pressure(unit, feed, out)]
    values = {k: results[k] for k in ("temperature", "pressure")}
    nr = len(unit.options["reactions"])
    extents = [results[f"extent_{i}"]["value"] for i in range(1, nr + 1)]
    if unit.type == "conversion_reactor":
        steps.append(step("reactor.conversion", values, table([
            ("conversion", "1"), ("key_flow", "mol/s"), ("stoich_consumption", "1"), ("extent", "mol/s"),
        ], summary)))
    elif unit.type == "equilibrium_reactor":
        steps.append(step(f"reactor.equilibrium_{summary}", values, table(
            [("equilibrium_constant", "1"), ("extent", "mol/s")],
            [(str(i), [results[f"equilibrium_constant_{i}"]["value"], x]) for i, x in enumerate(extents, 1)],
        )))
    else:
        V, W, has_volume, phase, points = summary
        values.update({("reactor_volume" if has_volume else "catalyst_mass"): q(V, "m3" if has_volume else "kg")})
        if has_volume:
            values.update(catalyst_mass=q(W, "kg"), space_time=results["space_time"])
        if points:
            values["profile_points"] = q(points, "1")
        steps.append(step(f"reactor.{unit.type}_{phase}", values, table(
            [("extent", "mol/s")], [(str(i), [x]) for i, x in enumerate(extents, 1)],
        )))
    steps.append(step("reactor.component_balance", {
        "molar_flow": q(out.F, "mol/s"),
    }, table([("feed", "mol/s"), ("outlet_flow", "mol/s")]
             + [(f"ν_{i}", "1") for i in range(1, nr + 1)],
             [(cid, [f, g] + [r["stoichiometry"].get(cid, 0) for r in unit.options["reactions"]])
              for cid, f, g in zip(ids, incoming, outgoing)])))
    energy = "reactor.fixed_temperature" if "temperature" in unit.specs else "reactor.specified_heat"
    steps.append(step(energy, {"enthalpy_rate_in": q(H_in, "W"), "enthalpy_rate_out": q(H_out, "W"),
                               "duty": results["duty"], "temperature": results["temperature"]}))
    return trace(steps, ["felder"])


def _shortcut(feed, products, results, ids, f, d, b, alpha, lk, hk, r_lk, r_hk,
              P_m, liquid_fraction, theta, factor, X, Y, ratio, dew_h, reflux_h):
    dist, bott = products["distillate"], products["bottoms"]
    # The solver permits absent components with undefined relative volatility.
    rows = [(cid, [fi, di, bi]) for cid, fi, di, bi in zip(ids, f, d, b)]
    volatility = [(cid, [a]) for cid, a in zip(ids, alpha) if math.isfinite(a)]
    return trace([
        step("column.fenske", {"light_key_recovery": q(r_lk, "1"), "heavy_key_recovery": q(r_hk, "1"),
                               "relative_volatility": results["relative_volatility"],
                               "minimum_stages": results["minimum_stages"], "mean_pressure": q(P_m, "Pa")},
             table([("relative_volatility", "1")], volatility)),
        step("column.distribution", {"molar_flow": q(feed.F, "mol/s"),
                                     "distillate_flow": q(dist.F, "mol/s"), "bottoms_flow": q(bott.F, "mol/s")},
             table([("feed", "mol/s"), ("distillate_flow", "mol/s"), ("bottoms_flow", "mol/s")], rows)),
        step("column.underwood", {"liquid_fraction": q(liquid_fraction, "1"), "theta": q(theta, "1"),
                                 "minimum_reflux_ratio": results["minimum_reflux_ratio"],
                                 "reflux_ratio_factor": q(factor, "1"), "reflux_ratio": results["reflux_ratio"]},
             table([("relative_volatility", "1"), ("z", "1"), ("distillate_mole_fraction", "1")],
                   [(cid, [a, zi, xi]) for cid, a, zi, xi in zip(ids, alpha, feed.zs, dist.zs)
                    if math.isfinite(a)])),
        step("column.gilliland_kirkbride", {
            "X": q(X, "1"), "Y": q(Y, "1"), "stage_ratio": q(ratio, "1"), "heavy_key_z": q(feed.zs[hk], "1"),
            "light_key_z": q(feed.zs[lk], "1"), "light_key_bottoms": q(bott.zs[lk], "1"),
            "heavy_key_distillate": q(dist.zs[hk], "1"), "distillate_flow": q(dist.F, "mol/s"),
            "bottoms_flow": q(bott.F, "mol/s"), **{k: results[k] for k in ("minimum_stages", "stages", "feed_stage")},
        }),
        step("column.shortcut_duties", {
            "molar_flow": q(feed.F, "mol/s"), "enthalpy_in": q(feed.H, "J/mol"),
            "distillate_flow": q(dist.F, "mol/s"), "distillate_enthalpy": q(dist.H, "J/mol"),
            "bottoms_flow": q(bott.F, "mol/s"), "bottoms_enthalpy": q(bott.H, "J/mol"),
            "dew_enthalpy": q(dew_h, "J/mol"), "reflux_enthalpy": q(reflux_h, "J/mol"),
            **{k: results[k] for k in ("reflux_ratio", "condenser_duty", "reboiler_duty")},
        }),
    ], ["felder"])


def _rigorous(products, results, feeds, draws, solved, partial, trials, target, searched):
    ports = {"distillate": 1, "bottoms": len(solved.T), **{p: d.stage for p, d in draws.items()}}
    rows = [(str(i), [f.stage, f.flow, 0, f.enthalpy]) for i, f in enumerate(feeds, 1)]
    rows += [(p, [ports[p], 0, out.F, out.H]) for p, out in products.items()]
    stage_rows = [(str(i), [T, L, V]) for i, (T, L, V) in enumerate(zip(solved.T, solved.L, solved.V), 1)]
    return trace([
        *([target_search(trials, target, searched)] if trials else []),
        *bubble_point(solved.log, True),
        step("column.bubble_point_stages", {
            "pressure": results["pressure"], "stages": q(len(solved.T), "1"),
            **{k: results[k] for k in ("iterations", "reflux_rate", "boilup_rate", "top_temperature", "bottom_temperature")},
        }, table([("temperature", "K"), ("liquid_flow", "mol/s"), ("vapor_flow", "mol/s")], stage_rows)),
        step("column.partial_duties" if partial else "column.total_duties", {
            "overhead_vapor_flow": q(solved.V[1], "mol/s"), "overhead_vapor_enthalpy": q(solved.HV[1], "J/mol"),
            "reflux_rate": results["reflux_rate"], "reflux_enthalpy": q(solved.HL[0], "J/mol"),
            "condenser_duty": results["condenser_duty"], "reboiler_duty": results["reboiler_duty"],
        }, table([("stage", "1"), ("inlet_flow", "mol/s"), ("total_outlet_flow", "mol/s"), ("h", "J/mol")], rows)),
        *([step("column.surroundings", around)] if (around := {k: results[k] for k in ("power", "surroundings_duty") if k in results}) else []),
    ], ["felder", "wang_henke"])
