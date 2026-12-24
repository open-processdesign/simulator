"""T312 builder checks for the SI data the adapter must supply."""

import json
import math
from types import SimpleNamespace

import jsonschema
import pytest

from opd_engine import unit_traces as tr
from opd_engine.adapters.trace import q
from test_trace import SCHEMA, steps, val
from test_distillation_column import column_doc as rigorous_doc
from test_equilibrium_reactor import WGS, WGS_RXN, doc as equilibrium_doc
from test_heat_exchanger_co_current import co
from test_kinetic_reactors import ISOM, R, reactor_doc
from test_multiphase import separation
from test_pressure_equipment import ENGINE, pressure_case
from test_splitter_yield import split
from test_units_t09 import column_doc as shortcut_doc


def state(P=100_000, H=0, F=10, T=300, VF=0, zs=None):
    return SimpleNamespace(P=P, H=H, F=F, T=T, VF=VF, zs=zs)


def unit(options=None, **specs):
    return SimpleNamespace(options=options or {}, specs={k: SimpleNamespace(value=v) for k, v in specs.items()})


def build(builder, *args):
    result = tr._build(builder, args)
    assert result is not None
    json.dumps(result, allow_nan=False)
    jsonschema.validate(result, {"$defs": SCHEMA["$defs"], "$ref": "#/$defs/trace"})
    return result["steps"]


def test_valve():
    feed, out = state(P=200_000, H=13), state(P=140_000, H=13)
    pressure, throttling, flash = build(tr._valve, unit(pressure_drop=60_000), feed, out)
    # Pressure following the 60 kPa drop is 140 kPa and enthalpy is conserved.
    assert val(pressure, "pressure") == 140_000
    assert val(throttling, "enthalpy_out") == feed.H
    assert flash["values"]["temperature"] == q(out.T, "K")


def test_pump():
    feed, out = state(), state(P=400_000, H=6.75)
    steps = build(tr._pump, unit(pressure_increase=300_000), feed, out, 18e-6, 0.8, 67.5, 6.75)
    # 10 mol/s of liquid at 18 mL/mol, raised 300 kPa at 80%, needs 67.5 W.
    assert val(steps[1], "power") == 67.5
    assert val(steps[2], "enthalpy_out") == 6.75
    assert steps[-1]["values"]["temperature"] == q(out.T, "K")


@pytest.mark.parametrize(("expanding", "h_s", "delta", "power", "key"), [
    (False, 400, 500, 5000, "machine.compression_work"),
    (True, -400, -320, 3200, "machine.expansion_work"),
])
def test_isentropic_machines(expanding, h_s, delta, power, key):
    feed, out = state(VF=1), state(P=80_000 if expanding else 120_000, H=delta, VF=1)
    steps = build(tr._isentropic, unit(pressure=out.P), feed, out, 0.8, power,
                  (12, 310, h_s, delta, delta), expanding)
    # The 400 J/mol isentropic change gives 500 J/mol consumed at 80% in
    # compression or 320 J/mol recovered at 80% in expansion.
    assert val(steps[1], "isentropic_enthalpy") == h_s
    assert steps[2]["key"] == key
    assert val(steps[2], "power") == power
    assert steps[-1]["values"]["temperature"] == q(out.T, "K")


def test_polytropic_compressor():
    feed, out = state(H=20, VF=1), state(P=200_000, H=120, VF=1, T=310)
    steps = build(tr._polytropic, unit(pressure=out.P), feed, out, 0.8, 1000, 120)
    # The integration yields a 100 J/mol rise, so 10 mol/s requires 1000 W.
    assert val(steps[1], "enthalpy_out") == 120
    assert val(steps[2], "power") == 1000
    assert steps[-1]["values"]["temperature"] == q(out.T, "K")


def test_countercurrent_exchanger():
    hot, cold = state(T=400, H=100), state(T=300)
    hot_out, cold_out = state(T=380, H=50), state(T=320, H=50)
    # Equal terminal differences of 80 K give UA = 500 W / 80 K = 6.25 W/K.
    results = {"duty": q(500, "W"), "hot_outlet_temperature": q(380, "K"),
               "cold_outlet_temperature": q(320, "K"), "approach_hot_end": q(80, "K"),
               "approach_cold_end": q(80, "K"), "lmtd": q(80, "K"), "zones": q(1, "1"),
               "minimum_approach": q(80, "K"), "mean_temperature_difference": q(80, "K"), "ua": q(6.25, "W/K")}
    profile = {"axis": {"values": [0, 500]}, "series": {
        "hot_temperature": {"values": [380, 400]}, "cold_temperature": {"values": [300, 320]},
    }}
    steps = build(tr._exchanger, unit(hot_outlet_temperature=380), hot, cold, hot_out, cold_out, results, profile)
    assert val(steps[1], "lmtd") == 80
    assert steps[-1]["table"]["rows"][-1]["values"] == [500, 400, 320]
    assert steps[-1]["values"]["ua"] == results["ua"]


def test_component_separator():
    feed = state(zs=[0.4, 0.6])
    outlets = {"top": state(F=3, H=20), "bottom": state(F=7, H=10)}
    steps = build(tr._component_split, unit({"recoveries": {"a": 0.75}}), feed, outlets,
                  ["a", "b"], [4, 6], [3, 0], [1, 6], 300, 100_000, 130, 130)
    # Of 4 mol/s of a, 3 leaves at the top and 1 at the bottom.
    assert steps[1]["table"]["rows"][0]["values"] == [0.75, 4, 3, 1]
    assert val(steps[-1], "duty") == 3 * 20 + 7 * 10


@pytest.mark.parametrize("vapor", [0, 2])
def test_decanter_and_three_phase_flash(vapor):
    feed = state(zs=[0.5, 0.5])
    outlet = {"light_liquid": state(F=4), "heavy_liquid": state(F=6 - vapor)}
    if vapor:
        outlet["vapor"] = state(F=vapor, VF=1)
    fractions = [(label, item.F / 10) for label, item in outlet.items()]
    steps = build(tr._multiphase, unit(), feed, outlet, "NRTL", 300, 100_000, vapor / 10, 3, 30, fractions)
    assert steps[1]["key"] == ("separator.three_phase" if vapor else "separator.decanter")
    # A light-liquid mole fraction of the feed of 0.4 gives 4 mol/s.
    assert steps[1]["table"]["rows"][0]["values"] == [0.4, 4]
    assert val(steps[-1], "duty") == 30


def test_pipe():
    feed, out = state(), state(P=99_700)
    profile = [{"position": z, "P": P, "x": 0, "velocity": 0.4} for z, P in [(0, feed.P), (10, out.P)]]
    solved = {"profile": profile, "segments": 1, "friction": 100, "elevation": 150,
              "fittings": 50, "fittings_k": 0.5}
    steps = build(tr._pipe, feed, out, unit(pipe_length=10, pipe_diameter=0.01).specs, 0.018,
                  "Beggs-Brill", solved, q(300, "Pa"))
    assert steps[0]["table"]["rows"][1]["values"] == [10, 99_700, 0, 0.4]
    # The drop is 100 + 150 + 50 Pa, leaving 99.7 kPa.
    assert val(steps[-1], "pressure_drop") == 300
    assert val(steps[-1], "pressure") == 99_700


def test_missing_or_nonfinite_data_discards_the_optional_trace():
    feed = state()
    assert tr._build(tr._valve, (unit(), feed, state(T=math.nan))) is None
    assert tr._build(tr._valve, (unit(), feed, state(T=None))) is None


def checked(document, uid):
    json.dumps(document, allow_nan=False)
    jsonschema.validate(document, SCHEMA)
    res = document["results"]
    return res, steps(res, uid), res["traces"][uid]["steps"][-1]["values"]


def solved(doc, uid):
    result = ENGINE.simulate(doc)
    assert result.converged, result.issues
    return checked(result.document, uid)


@pytest.mark.parametrize(("kind", "p1", "p2", "key"), [
    ("valve", 200_000, 140_000, "valve.isenthalpic"),
    ("pump", 100_000, 400_000, "pump.work"),
    ("compressor", 100_000, 300_000, "machine.isentropic_state"),
    ("expander", 300_000, 100_000, "machine.isentropic_state"),
    ("polytropic_compressor", 100_000, 400_000, "machine.polytropic_state"),
    ("multistage_compressor", 100_000, 400_000, "machine.intercooled_stages"),
])
def test_solved_pressure_equipment(kind, p1, p2, key):
    specs = {"pressure": q(p2, "Pa"), "efficiency": q(0.8, "1")} if kind != "valve" else {
        "pressure_drop": q(p1 - p2, "Pa")}
    if kind == "multistage_compressor":
        specs.update(number_of_stages=q(2, "1"), intercool_temperature=q(300, "K"))
    doc = pressure_case(kind, specs, pressure=p1, component="water" if kind == "pump" else "nitrogen")
    res, s, last = solved(doc, "E")
    assert last["temperature"] == res["units"]["E"]["temperature"]
    item = s[key]
    if kind == "valve":
        # Ideal nitrogen at fixed enthalpy stays at 300 K through the 60 kPa drop.
        assert val(s["common.pressure_drop"], "pressure") == 140_000
        assert last["temperature"]["value"] == pytest.approx(300)
    elif kind == "pump":
        # 10 mol/s at ~18 mL/mol and 300 kPa rise, with 80% efficiency, needs ~67.5 W.
        assert val(item, "power") == pytest.approx(67.5, rel=0.02)
    elif kind == "polytropic_compressor":
        # Constant Cp: 300 * 4^(2/(7 * 0.8)) gives T2 and Cp(T2 - 300) gives the rise.
        assert val(item, "enthalpy_out") - val(item, "enthalpy_in") == pytest.approx(
            29.1 * (300 * 4**(2 / 5.6) - 300), rel=0.02)
    elif kind == "multistage_compressor":
        # Two equal pressure ratios put the first outlet at sqrt(100 * 400) kPa.
        assert item["table"]["rows"][0]["values"][1] == pytest.approx(200_000)
        assert last["power"] == res["units"]["E"]["power"]
    else:
        # Ideal diatomic nitrogen: T2s = T1*(P2/P1)^(2/7).
        assert val(item, "isentropic_temperature") == pytest.approx(300 * (p2 / p1)**(2 / 7), rel=0.006)


def test_solved_exchanger():
    res, s, last = solved(co({"hot_outlet_temperature": q(340, "K")}, zones=1), "E-1")
    # Inlet approach 100 K and outlet approach about 16 K from 2*60/5 = 24 K cold rise.
    assert val(s["exchanger.lmtd_co_current"], "lmtd") == pytest.approx((100 - 16) / math.log(100 / 16), rel=0.01)
    assert last["ua"] == res["units"]["E-1"]["ua"]


def test_solved_component_separator():
    result = split({"benzene": 0.95, "toluene": 0.02})
    assert result["converged"], result["issues"]
    res, s, last = checked(result["document"], "U")
    # 95% of 4 mol/s benzene goes to the top.
    assert s["separator.recoveries"]["table"]["rows"][0]["values"] == pytest.approx([0.95, 4, 3.8, 0.2])
    assert last["duty"] == res["units"]["U"]["duty"]


@pytest.mark.parametrize("kind", ["decanter", "three_phase_flash"])
def test_solved_multiphase(kind):
    vapor = kind == "three_phase_flash"
    doc = separation(kind, "UNIFAC", {"butanol": 0.25, "water": 0.70, "ethanol": 0.05} if vapor else
                     {"butanol": 0.25, "water": 0.75}, temperature=361 if vapor else 298.15,
                     pressure=86_250 if vapor else 100_000)
    res, s, last = solved(doc, "D")
    streams = res["streams"]
    y = streams["vapor"]["mole_fractions"]["butanol"] if vapor else 0
    v = streams["vapor"]["molar_flow"]["value"] if vapor else 0
    xl, xh = [streams[p]["mole_fractions"]["butanol"] for p in ("light_liquid", "heavy_liquid")]
    key = "separator.three_phase" if vapor else "separator.decanter"
    rates = {row["label"]: row["values"][1] for row in s[key]["table"]["rows"]}
    # For 1 mol/s feed, solve 0.25 = v*y + L*xl + (1-v-L)*xh.
    assert rates["light_liquid"] == pytest.approx((0.25 - v*y - (1-v)*xh) / (xl-xh), abs=1e-6)
    assert last["duty"] == res["units"]["D"]["duty"]


def test_solved_pipe():
    doc = pressure_case("pipe", {"pipe_diameter": q(0.01, "m"), "pipe_length": q(10, "m")},
                        component="water", flow=0.03, temperature=298.15, pressure=200_000)
    res, s, last = solved(doc, "E")
    # Hagen-Poiseuille with 0.890 mPa s and ~18 mL/mol at 25 C.
    drop = 128 * 0.000890 * 10 * (0.03 * 18e-6) / (math.pi * 0.01**4)
    assert val(s["pipe.pressure_balance"], "friction") == pytest.approx(drop, rel=0.04)
    assert last["pressure_drop"] == res["units"]["E"]["pressure_drop"]


@pytest.mark.parametrize("kind", ["conversion_reactor", "cstr", "pfr"])
def test_solved_reactors(kind):
    specs = {"temperature": q(400, "K")}
    if kind == "conversion_reactor":
        reaction = {"stoichiometry": ISOM["stoichiometry"], "key": "nbutane", "conversion": 0.25}
        key, expected = "reactor.conversion", 0.25  # 1 mol/s feed times 25%.
    else:
        specs["volume"] = q(0.05, "m3")
        reaction = ISOM
        key = f"reactor.{kind}_gas"
        # Equimolar ideal gas: tau = V*P/(F*R*T), then solve the first-order balance.
        kt = 0.5 * 0.05 * 2e5 / (R * 400)
        expected = kt / (1 + kt) if kind == "cstr" else -math.expm1(-kt)
    res, s, last = solved(reactor_doc(kind, specs, [reaction]), "R-1")
    assert s[key]["table"]["rows"][0]["values"][-1] == pytest.approx(expected, rel=1e-6)
    assert last["duty"] == res["units"]["R-1"]["duty"]


def test_solved_equilibrium():
    # Equimolar reactants, no products, K=4: x²/(5-x)² = 4, hence x=10/3 mol/s.
    reaction = {**WGS_RXN, "ln_k": {"a": math.log(4)}}
    doc = equilibrium_doc(WGS, [reaction], {"co": 0.5, "h2o": 0.5}, {"temperature": q(700, "K")}, T=700)
    res, s, last = solved(doc, "R-1")
    assert s["reactor.equilibrium_gas"]["table"]["rows"][0]["values"] == pytest.approx([4, 10/3])
    assert last["duty"] == res["units"]["R-1"]["duty"]


def test_solved_shortcut():
    res, s, last = solved(shortcut_doc(), "T-1")
    fenske = s["column.fenske"]
    # Each key has 95% recovery, giving a product of recovery odds of 19².
    assert val(fenske, "minimum_stages") == pytest.approx(math.log(361) / math.log(val(fenske, "relative_volatility")))
    assert last["reboiler_duty"] == res["units"]["T-1"]["reboiler_duty"]


def test_solved_rigorous():
    res, s, last = solved(rigorous_doc(N=10, feed_stage=5), "T-1")
    # With 40 mol/s distillate and reflux ratio 2.4, reflux is 96 mol/s.
    assert s["column.bubble_point_stages"]["table"]["rows"][0]["values"][1] == pytest.approx(96)
    rows = s["column.total_duties"]["table"]["rows"]
    assert sum(row["values"][1] for row in rows) == pytest.approx(sum(row["values"][2] for row in rows))
    # Sum (outflow - inflow)*h and subtract condenser duty to obtain reboiler duty.
    net_h = sum((outgoing - incoming) * h for _, incoming, outgoing, h in (r["values"] for r in rows))
    assert last["reboiler_duty"]["value"] == pytest.approx(net_h - last["condenser_duty"]["value"])
    assert last["condenser_duty"] == res["units"]["T-1"]["condenser_duty"]
    assert last["reboiler_duty"] == res["units"]["T-1"]["reboiler_duty"]


def test_failed_builder_does_not_fail_solve(monkeypatch):
    def fail(*args):
        raise ValueError("trace")

    monkeypatch.setattr(tr, "_valve", fail)
    result = ENGINE.simulate(pressure_case("valve", {"pressure": q(80_000, "Pa")}))
    assert result.converged and "E" not in result.document["results"].get("traces", {})
