"""Rigorous distillation column (bubble-point method, T15).

The converged stage profile is checked against the MESH equations directly (material
balance, equilibrium, summation, enthalpy balance on every stage); the column is compared
with the shortcut (FUG) design it should roughly reproduce.
"""

from __future__ import annotations

import copy
import json
import math
from pathlib import Path

import pytest

pytest.importorskip("thermo")

from opd_engine import adapter  # noqa: E402
from opd_engine.adapters import column as bubble_column  # noqa: E402
from opd_engine.adapters.column import ColumnDraw, ColumnFeed, solve_column  # noqa: E402
from opd_engine.adapters.reference import ReferenceAdapter, _Thermo  # noqa: E402
from opd_engine.models import load  # noqa: E402

ENGINE = ReferenceAdapter()
ROOT = Path(__file__).resolve().parents[2]
BT = [{"id": "benzene", "name": "benzene", "cas": "71-43-2"}, {"id": "toluene", "name": "toluene", "cas": "108-88-3"}]


def q(v, u):
    return {"value": v, "unit": u}


def column_doc(N=20, feed_stage=10, R=2.4, D=40.0, package="PR", comps=BT, z=None, P=150000.0, unit_type="distillation_column", specs=None, options=None):
    z = z or {"benzene": 0.4, "toluene": 0.6}
    return {
        "format": "opd-flowsheet", "version": "0.1", "name": "column", "components": comps,
        "thermo": {"package": package},
        "units": [{"id": "FEED", "type": "feed"},
                  {"id": "T-1", "type": unit_type, "specs": specs or {
                      "number_of_stages": q(N, "1"), "feed_stage": q(feed_stage, "1"),
                      "reflux_ratio": q(R, "1"), "distillate_rate": q(D, "mol/s"), "pressure": q(P, "Pa")},
                   **({"options": options} if options else {})},
                  {"id": "TOP", "type": "product"}, {"id": "BOT", "type": "product"}],
        "streams": [
            {"id": "S1", "from": {"unit": "FEED", "port": "out"}, "to": {"unit": "T-1", "port": "in"},
             "state": {"vapor_fraction": q(0.0, "1"), "pressure": q(P, "Pa"), "molar_flow": q(100.0, "mol/s"), "mole_fractions": z}},
            {"id": "S2", "from": {"unit": "T-1", "port": "distillate"}, "to": {"unit": "TOP", "port": "in"}},
            {"id": "S3", "from": {"unit": "T-1", "port": "bottoms"}, "to": {"unit": "BOT", "port": "in"}},
        ],
    }


def solve(doc):
    result = ENGINE.simulate(doc)
    assert result.converged, [i for i in result.issues if i.severity is adapter.Severity.ERROR]
    return result.document["results"]


def test_profile_satisfies_mesh_equations():
    doc = column_doc()
    th = _Thermo(load(doc))
    z = [0.4, 0.6]
    feed = th.flash(z, P=150000.0, VF=0.0)
    F, N, f = 100.0, 20, 9
    r = solve_column(th, z, F, feed.H, 150000.0, N, f + 1, 2.4, 40.0)
    D, B = r.D, r.B
    for j in range(N):
        # M: component balances, stage j (U_1 = D is the liquid distillate draw).
        for i in range(2):
            inflow = (r.L[j - 1] * r.x[j - 1][i] if j > 0 else 0.0) + (r.V[j + 1] * r.y[j + 1][i] if j + 1 < N else 0.0) \
                + (F * z[i] if j == f else 0.0)
            out = (r.L[j] + (D if j == 0 else 0.0)) * r.x[j][i] + r.V[j] * r.y[j][i]
            assert inflow == pytest.approx(out, abs=1e-6 * F)
        # E: equilibrium y = K x with K recomputed from the property package; S: Σy = Σx = 1.
        lp = th.flasher.liquid.to(T=r.T[j], P=150000.0, zs=r.x[j])
        gp = th.flasher.gas.to(T=r.T[j], P=150000.0, zs=r.y[j])
        K = [math.exp(a - b) for a, b in zip(lp.lnphis(), gp.lnphis())]
        for i in range(2):
            assert r.y[j][i] == pytest.approx(K[i] * r.x[j][i], rel=1e-5, abs=1e-9)
        assert sum(r.x[j]) == pytest.approx(1.0) and sum(r.y[j]) == pytest.approx(1.0, abs=1e-6)
        # H: enthalpy balance on the inner stages.
        if 0 < j < N - 1:
            hin = r.L[j - 1] * r.HL[j - 1] + r.V[j + 1] * r.HV[j + 1] + (F * feed.H if j == f else 0.0)
            hout = r.L[j] * r.HL[j] + r.V[j] * r.HV[j]
            assert hin == pytest.approx(hout, abs=1e-4 * abs(r.Qc))
    # Overall balances.
    assert r.L[N - 1] == pytest.approx(B) and D + B == pytest.approx(F)
    assert F * feed.H + r.Qc + r.Qr == pytest.approx(D * r.HL[0] + B * r.HL[N - 1], rel=1e-9, abs=1e-3)
    assert r.T[0] < r.T[-1]  # cold top, hot bottom
    assert all(r.T[j] <= r.T[j + 1] + 1e-9 for j in range(N - 1))


def test_rigorous_column_reproduces_the_shortcut_design():
    fug_doc = column_doc(unit_type="shortcut_column",
                         specs={"lk_recovery": q(0.98, "1"), "hk_recovery": q(0.98, "1"),
                                "reflux_ratio_factor": q(1.3, "1"), "pressure": q(150000.0, "Pa")},
                         options={"light_key": "benzene", "heavy_key": "toluene"})
    fug = solve(fug_doc)
    c = fug["units"]["T-1"]
    D = fug["streams"]["S2"]["molar_flow"]["value"]
    N = math.ceil(c["stages"]["value"]) + 1  # + total condenser
    f = round(c["feed_stage"]["value"]) + 1
    rig = solve(column_doc(N=N, feed_stage=f, R=c["reflux_ratio"]["value"], D=D))
    xD = rig["streams"]["S2"]["mole_fractions"]["benzene"]
    rec = D * xD / 40.0
    # FUG is approximate (constant α, Gilliland correlation); within a few percent.
    assert rec == pytest.approx(0.98, abs=0.03)
    assert xD == pytest.approx(fug["streams"]["S2"]["mole_fractions"]["benzene"], abs=0.02)
    assert rig["units"]["T-1"]["condenser_duty"]["value"] == pytest.approx(c["condenser_duty"]["value"], rel=0.05)


def test_partial_condenser_balances_vapour_distillate_and_liquid_reflux():
    doc = column_doc(options={"condenser_type": "partial"})
    th = _Thermo(load(doc))
    z, F, P = [0.4, 0.6], 100, 150000
    H_feed = th.flash(z, P=P, VF=0.0).H
    stages = solve_column(th, z, F, H_feed, P, 20, 10, 2.4, 40, partial_condenser=True)
    assert stages.V[0] == pytest.approx(40)
    assert stages.L[0] == pytest.approx(2.4 * 40)
    for i in range(2):
        assert stages.V[1] * stages.y[1][i] == pytest.approx(
            stages.L[0] * stages.x[0][i] + stages.V[0] * stages.y[0][i], abs=1e-5)
        assert F * z[i] == pytest.approx(stages.D * stages.y[0][i] + stages.B * stages.x[-1][i], abs=1e-5)
    assert stages.Qc < 0
    assert stages.V[1] * stages.HV[1] + stages.Qc == pytest.approx(
        stages.L[0] * stages.HL[0] + stages.D * stages.HV[0], abs=0.1)
    assert F * H_feed + stages.Qc + stages.Qr == pytest.approx(
        stages.D * stages.HV[0] + stages.B * stages.HL[-1], abs=0.1)
    distillate = solve(doc)["streams"]["S2"]
    assert distillate["vapor_fraction"]["value"] == 1
    assert distillate["mole_fractions"]["benzene"] == pytest.approx(stages.y[0][0], abs=1e-6)
    assert stages.y[0][0] > stages.x[0][0]


@pytest.mark.parametrize("condenser", ["total", "partial"])
def test_column_balances_three_distinct_feeds(condenser):
    P = 150000.0
    doc = column_doc(feed_stage=6, options={"condenser_type": condenser})
    col = doc["units"][1]
    th = _Thermo(load(doc))
    feed_data = [(6, 100, 0.4, 0.0), (12, 8, 0.2, 0.0), (15, 6, 0.7, 1.0)]
    stage_feeds = {}
    for index, (stage, rate, benzene, vf) in enumerate(feed_data, start=1):
        composition = [benzene, 1 - benzene]
        enthalpy = th.flash(composition, P=P, VF=vf).H
        stage_feeds[stage - 1] = ColumnFeed(stage, rate, composition, enthalpy)
        if index == 1:
            continue
        port = f"in{index}"
        unit_id = f"FEED-{index}"
        doc["units"].append({"id": unit_id, "type": "feed"})
        col["specs"][f"feed_stage_{port}"] = q(stage, "1")
        doc["streams"].append({
            "id": f"S-FEED-{index}", "from": {"unit": unit_id, "port": "out"},
            "to": {"unit": "T-1", "port": port},
            "state": {"vapor_fraction": q(vf, "1"), "pressure": q(P, "Pa"),
                      "molar_flow": q(rate, "mol/s"),
                      "mole_fractions": dict(zip(("benzene", "toluene"), composition))},
        })

    result = solve(doc)
    primary, *extra = stage_feeds.values()
    partial = condenser == "partial"
    r = solve_column(th, primary.composition, primary.flow, primary.enthalpy, P, 20, primary.stage,
                     2.4, 40, partial_condenser=partial, extra_feeds=tuple(extra))
    for j in range(1, 19):
        feed = stage_feeds.get(j)
        for i in range(2):
            added = feed.flow * feed.composition[i] if feed else 0.0
            inflow = r.L[j - 1] * r.x[j - 1][i] + r.V[j + 1] * r.y[j + 1][i] + added
            outflow = r.L[j] * r.x[j][i] + r.V[j] * r.y[j][i]
            assert inflow == pytest.approx(outflow, abs=1e-5)
        energy_in = r.L[j - 1] * r.HL[j - 1] + r.V[j + 1] * r.HV[j + 1]
        energy_in += feed.flow * feed.enthalpy if feed else 0.0
        assert energy_in == pytest.approx(r.L[j] * r.HL[j] + r.V[j] * r.HV[j], abs=0.1)

    top, bottom = (result["streams"][s] for s in ("S2", "S3"))
    assert bottom["molar_flow"]["value"] == pytest.approx(74.0)
    for i, name in enumerate(("benzene", "toluene")):
        amount = sum(f.flow * f.composition[i] for f in stage_feeds.values())
        assert amount == pytest.approx(40 * top["mole_fractions"][name]
                                       + 74 * bottom["mole_fractions"][name], abs=1e-5)
    duties = result["units"]["T-1"]
    feed_energy = sum(f.flow * f.enthalpy for f in stage_feeds.values())
    heat = duties["condenser_duty"]["value"] + duties["reboiler_duty"]["value"]
    top_enthalpy = r.HV[0] if partial else r.HL[0]
    assert feed_energy + heat == pytest.approx(40 * top_enthalpy + 74 * r.HL[-1], abs=0.1)

    del col["specs"]["feed_stage_in3"]
    issues = ENGINE.validate(doc)
    assert any(i.code == "missing_spec" and i.params.get("spec") == "feed_stage_in3" for i in issues)
    col["specs"]["feed_stage_in3"] = q(20, "1")
    issues = ENGINE.validate(doc)
    assert any(i.code == "out_of_range" and i.params.get("spec") == "feed_stage_in3" for i in issues)


def test_more_reflux_gives_purer_distillate():
    lo = solve(column_doc(R=1.8))["streams"]["S2"]["mole_fractions"]["benzene"]
    hi = solve(column_doc(R=4.0))["streams"]["S2"]["mole_fractions"]["benzene"]
    assert hi > lo


def nrtl_column_doc():
    mw = [{"id": "methanol", "name": "methanol", "cas": "67-56-1"}, {"id": "water", "name": "water", "cas": "7732-18-5"}]
    return column_doc(N=15, feed_stage=8, R=1.5, D=29.5, package="NRTL", comps=mw, P=101325.0,
                      z={"methanol": 0.3, "water": 0.7})


def test_nrtl_methanol_water_column():
    res = solve(nrtl_column_doc())
    top, bot = res["streams"]["S2"], res["streams"]["S3"]
    assert top["mole_fractions"]["methanol"] > 0.97 and bot["mole_fractions"]["water"] > 0.98
    # Saturated products: top near methanol's boiling point (64.7 °C); the bottoms boil a few
    # kelvin below water's 100 °C because traces of methanol have a large activity coefficient.
    assert top["temperature"]["value"] == pytest.approx(337.85, abs=1.0)
    assert 365.0 < bot["temperature"]["value"] < 373.15


@pytest.mark.parametrize("force_cold_retry", [False, True])
def test_provisional_nrtl_bubbles_match_full_solve(monkeypatch, force_cold_retry):
    doc = nrtl_column_doc()
    with monkeypatch.context() as cold:
        cold.setattr(_Thermo, "column_bubble_candidate", lambda th: None)
        baseline = solve(doc)

    full_checks = []
    split = bubble_column.splits

    def check(liquid, temperature, pressure, composition):
        full_checks.append((temperature, pressure, composition))
        return force_cold_retry or split(liquid, temperature, pressure, composition)

    monkeypatch.setattr(bubble_column, "splits", check)
    result = solve(doc)
    result.pop("timestamp", None)
    baseline.pop("timestamp", None)
    assert result == baseline
    assert len(full_checks) == (1 if force_cold_retry else 15)


def test_column_input_errors():
    doc = column_doc(N=10, feed_stage=10)
    assert [(i.code, i.params["spec"]) for i in ENGINE.validate(doc)] == [("out_of_range", "feed_stage")]
    result = ENGINE.simulate(column_doc(D=150.0))  # more distillate than feed
    assert not result.converged
    assert [i.code for i in result.issues if i.severity is adapter.Severity.ERROR] == ["column_distillate_rate"]


def test_stage_profiles_are_stored_in_the_results():
    import jsonschema

    doc = column_doc()
    result = ENGINE.simulate(doc)
    prof = result.document["results"]["profiles"]["T-1"]
    assert prof["axis"]["values"] == [float(j) for j in range(1, 21)]
    s = prof["series"]
    assert set(s) == {"temperature", "liquid_flow", "vapor_flow", "x_benzene", "x_toluene", "y_benzene", "y_toluene"}
    assert all(len(v["values"]) == 20 for v in s.values())
    assert s["temperature"]["values"][0] == pytest.approx(result.document["results"]["units"]["T-1"]["top_temperature"]["value"])
    assert s["vapor_flow"]["values"][0] == 0.0  # total condenser
    schema = json.loads((ROOT / "schema" / "flowsheet.schema.json").read_text(encoding="utf-8"))
    jsonschema.validate(result.document, schema)
    assert load(result.document).results.profiles["T-1"].axis.name == "stage"


def test_column_with_liquid_and_vapour_side_draws_closes_material_and_energy_balances():
    doc = column_doc(options={"condenser_type": "partial"})
    side_products = {"liquid_side_draw": ColumnDraw(14, 7, False),
                     "vapor_side_draw": ColumnDraw(5, 5, True)}
    for port, draw in side_products.items():
        product = f"P-{port}"
        doc["units"].append({"id": product, "type": "product"})
        doc["streams"].append({"id": port, "from": {"unit": "T-1", "port": port},
                               "to": {"unit": product, "port": "in"}})
        doc["units"][1]["specs"][f"{port}_stage"] = q(draw.stage, "1")
        doc["units"][1]["specs"][f"{port}_rate"] = q(draw.flow, "mol/s")

    result = solve(doc)
    th = _Thermo(load(doc))
    z, F, P = [0.4, 0.6], 100.0, 150000.0
    feed_enthalpy = th.flash(z, P=P, VF=0.0).H
    r = solve_column(th, z, F, feed_enthalpy, P, 20, 10, 2.4, 40,
                     partial_condenser=True, side_draws=tuple(side_products.values()))
    products = {"S2": (r.HV[0], 40.0), "S3": (r.HL[-1], 48.0)}
    for port, draw in side_products.items():
        j = draw.stage - 1
        outlet = result["streams"][port]
        assert outlet["vapor_fraction"]["value"] == float(draw.vapor)
        assert outlet["temperature"]["value"] == pytest.approx(r.T[j])
        composition = r.y[j] if draw.vapor else r.x[j]
        enthalpy = r.HV[j] if draw.vapor else r.HL[j]
        assert outlet["mole_fractions"]["benzene"] == pytest.approx(composition[0])
        products[port] = (enthalpy, draw.flow)
        for i in range(2):
            incoming = r.L[j - 1] * r.x[j - 1][i] + r.V[j + 1] * r.y[j + 1][i]
            outgoing = r.L[j] * r.x[j][i] + r.V[j] * r.y[j][i] + draw.flow * composition[i]
            assert incoming == pytest.approx(outgoing, abs=1e-5)
        incoming_energy = r.L[j - 1] * r.HL[j - 1] + r.V[j + 1] * r.HV[j + 1]
        outgoing_energy = r.L[j] * r.HL[j] + r.V[j] * r.HV[j] + draw.flow * enthalpy
        assert incoming_energy == pytest.approx(outgoing_energy, abs=0.1)

    for stream_id, (_, rate) in products.items():
        assert result["streams"][stream_id]["molar_flow"]["value"] == pytest.approx(rate)
    for i, component in enumerate(("benzene", "toluene")):
        rate = sum(flow * result["streams"][stream_id]["mole_fractions"][component]
                   for stream_id, (_, flow) in products.items())
        assert F * z[i] == pytest.approx(rate, abs=1e-5)
    duties = result["units"]["T-1"]
    heat = duties["condenser_duty"]["value"] + duties["reboiler_duty"]["value"]
    assert F * feed_enthalpy + heat == pytest.approx(sum(h * f for h, f in products.values()), abs=0.1)

    doc["units"][1]["specs"]["liquid_side_draw_rate"] = q(56, "mol/s")
    run = ENGINE.simulate(doc)
    assert not run.converged
    assert any(issue.code == "column_side_draw_rate" for issue in run.issues)


def test_column_pumparound_closes_the_cooler_recycle():
    doc = column_doc()
    doc["units"][1]["specs"].update({
        "liquid_side_draw_stage": q(12, "1"),
        "liquid_side_draw_rate": q(12, "mol/s"),
        "feed_stage_in2": q(8, "1"),
    })
    doc["units"].append({"id": "COOL", "type": "heater", "specs": {"duty": q(-12000, "W")}})
    doc["streams"].extend([
        {"id": "DRAW", "from": {"unit": "T-1", "port": "liquid_side_draw"},
         "to": {"unit": "COOL", "port": "in"}},
        {"id": "RETURN", "from": {"unit": "COOL", "port": "out"},
         "to": {"unit": "T-1", "port": "in2"}},
    ])
    result = solve(doc)
    streams = result["streams"]
    assert streams["DRAW"]["molar_flow"]["value"] == pytest.approx(12)
    assert streams["RETURN"]["molar_flow"]["value"] == pytest.approx(12)
    assert streams["RETURN"]["temperature"]["value"] < streams["DRAW"]["temperature"]["value"]
    assert streams["S3"]["molar_flow"]["value"] == pytest.approx(60, abs=1e-5)
    for component, amount in (("benzene", 40), ("toluene", 60)):
        outlet = sum(streams[port]["molar_flow"]["value"] * streams[port]["mole_fractions"][component]
                     for port in ("S2", "S3"))
        assert outlet == pytest.approx(amount, abs=5e-5)
    th = _Thermo(load(doc))
    feed_energy = 100 * th.flash([0.4, 0.6], P=150000, VF=0.0).H
    product_energy = 0.0
    for port in ("S2", "S3"):
        stream = streams[port]
        composition = [stream["mole_fractions"][component] for component in ("benzene", "toluene")]
        product_energy += stream["molar_flow"]["value"] * th.flash(composition, P=150000, VF=0.0).H
    units = result["units"]
    net_duty = sum(units["T-1"][key]["value"] for key in ("condenser_duty", "reboiler_duty"))
    assert feed_energy + net_duty + units["COOL"]["duty"]["value"] == pytest.approx(product_energy, abs=2)


def test_thermosiphon_reboiler_reports_circulation_from_boilup_and_vapor_fraction():
    kettle = solve(column_doc())
    doc = column_doc()
    column = doc["units"][1]
    column["options"] = {"reboiler_type": "thermosiphon"}
    column["specs"]["reboiler_vapor_fraction"] = q(0.2, "1")
    thermo = solve(doc)
    results = thermo["units"]["T-1"]
    boilup = results["boilup_rate"]["value"]
    assert results["reboiler_circulation_rate"]["value"] == pytest.approx(5 * boilup)
    assert results["reboiler_liquid_return_rate"]["value"] == pytest.approx(4 * boilup)
    assert results["reboiler_duty"] == kettle["units"]["T-1"]["reboiler_duty"]
    assert thermo["streams"] == kettle["streams"]
    column["specs"]["reboiler_vapor_fraction"] = q(1.0, "1")
    assert any(issue.code == "out_of_range" and issue.params["spec"] == "reboiler_vapor_fraction"
               for issue in ENGINE.validate(doc))


@pytest.mark.parametrize(("metric", "product", "stream", "adjusted", "bound_name", "bounds", "unit", "expected"), [
    ("purity", "distillate", "S2", "reflux_ratio", "target_reflux", (1.8, 3.4), "1", 2.4),
    ("recovery", "bottoms", "S3", "distillate_rate", "target_distillate", (35, 45), "mol/s", 40),
])
def test_column_solves_for_product_purity_or_recovery(metric, product, stream, adjusted, bound_name, bounds, unit, expected):
    component = "benzene" if metric == "purity" else "toluene"
    state = solve(column_doc())["streams"][stream]
    target = state["mole_fractions"][component]
    if metric == "recovery":
        target *= state["molar_flow"]["value"] / 60.0
    doc = column_doc(options={"column_target_metric": metric, "column_target_product": product,
                              "column_target_component": component})
    specs = doc["units"][1]["specs"]
    specs.pop(adjusted)
    specs.update({"column_target_fraction": q(target, "1"), f"{bound_name}_min": q(bounds[0], unit),
                  f"{bound_name}_max": q(bounds[1], unit)})
    result = solve(doc)["units"]["T-1"]
    assert result[adjusted]["value"] == pytest.approx(expected, abs=1e-5)
    assert result["column_target_achieved"]["value"] == pytest.approx(target, abs=1e-6)
    specs["column_target_fraction"] = q(0.001, "1")
    assert any(issue.code == "column_target_unreachable" for issue in ENGINE.simulate(doc).issues)


def test_scoped_column_target_reuse_keeps_results_and_trace(monkeypatch):
    from opd_engine.adapters import reference

    doc = column_doc(options={"column_target_metric": "purity", "column_target_product": "distillate",
                              "column_target_component": "benzene"})
    specs = doc["units"][1]["specs"]
    specs.pop("reflux_ratio")
    target = solve(column_doc())["streams"]["S2"]["mole_fractions"]["benzene"]
    specs.update(column_target_fraction=q(target, "1"),
                 target_reflux_min=q(1.8, "1"), target_reflux_max=q(3.4, "1"))
    calculate = reference.solve_column
    calls = []

    def counted(*args, **kwargs):
        calls.append(args[7])
        return calculate(*args, **kwargs)

    def numeric_results():
        result = solve(doc)
        result.pop("timestamp", None)
        return result

    monkeypatch.setattr(reference, "solve_column", counted)
    baseline = numeric_results()
    default_calls = calls[:]
    assert len(default_calls) - len(set(default_calls)) == 3
    calls.clear()
    with reference.reuse_column_targets():
        assert numeric_results() == baseline
        assert calls == list(dict.fromkeys(default_calls))
        calls.clear()
        assert numeric_results() == baseline
        assert not calls
        renamed = copy.deepcopy(doc)
        renamed["units"][1]["id"] = "T-2"
        for stream in renamed["streams"]:
            for end in ("from", "to"):
                if stream[end]["unit"] == "T-1":
                    stream[end]["unit"] = "T-2"
        assert solve(renamed)["units"]["T-2"] == baseline["units"]["T-1"]
        assert not calls
        specs["column_target_fraction"] = q(target - 0.001, "1")
        assert numeric_results() != baseline
        assert calls
    specs["column_target_fraction"] = q(target, "1")
    calls.clear()
    assert numeric_results() == baseline
    assert calls == default_calls
