"""Solution traces ("show the calculation", T130).

Every number in a trace must agree with the solve it describes: the Rachford–Rice root
with the flash vapour fraction, K = y/x with the outlet streams, the balances with the
unit results. The traces must also fit the OPD schema and model.
"""

from __future__ import annotations

import copy
import json
from pathlib import Path

import jsonschema
import pytest

pytest.importorskip("thermo")

from opd_engine.adapters import trace as tr  # noqa: E402
from opd_engine.models import load  # noqa: E402

from test_reference_adapter import FLASH_DRUM, bt_feed, feed_doc, q, run, stream  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
SCHEMA = json.loads((ROOT / "schema" / "flowsheet.schema.json").read_text(encoding="utf-8"))


def steps(res: dict, uid: str) -> dict[str, dict]:
    return {s["key"]: s for s in res["traces"][uid]["steps"]}


def val(step: dict, name: str) -> float:
    return step["values"][name]["value"]


def test_flash_trace_matches_the_solve():
    res, result = run(copy.deepcopy(FLASH_DRUM))
    jsonschema.validate(result.document, SCHEMA)
    load(result.document)  # the model accepts traces too
    trace = res["traces"]["F-101"]
    assert {"felder", "seader_flash", "rachford_rice", "peng_robinson"} <= set(trace["references"])
    s = steps(res, "F-101")
    assert list(s)[:2] == ["common.pressure_spec", "common.flash_pt"]
    unit = res["units"]["F-101"]
    VF = unit["vapor_fraction"]["value"]

    # K-values are the ratio of the outlet compositions.
    vap, liq = stream(res, "S2"), stream(res, "S3")
    table = s["flash.k_values_eos"]["table"]
    assert [c["name"] for c in table["columns"]] == ["z", "x", "y", "K"]
    for row in table["rows"]:
        z, x, y, K = row["values"]
        assert x == pytest.approx(liq["x"][row["label"]], rel=1e-12)
        assert y == pytest.approx(vap["x"][row["label"]], rel=1e-12)
        assert K == pytest.approx(y / x, rel=1e-12)

    # Rachford–Rice with those K-values gives the engine's vapour fraction.
    rr = s["flash.rachford_rice"]
    assert val(rr, "vapor_fraction") == pytest.approx(VF, abs=1e-9)
    iterations = rr["table"]["rows"]
    assert iterations[0]["values"][0] == 0.5 and abs(iterations[-1]["values"][1]) < 1e-10

    mb = s["flash.material_balance"]
    assert val(mb, "vapor_flow") == pytest.approx(vap["F"], rel=1e-9)
    assert val(mb, "liquid_flow") == pytest.approx(liq["F"], rel=1e-9)
    eb = s["common.energy_balance"]
    assert val(eb, "molar_flow") * (val(eb, "enthalpy_out") - val(eb, "enthalpy_in")) == pytest.approx(
        unit["duty"]["value"], rel=1e-9)
    assert val(eb, "duty") == unit["duty"]["value"]


@pytest.mark.parametrize("package, family, ref", [("IDEAL", "ideal", "raoult"),
                                                  ("NRTL", "activity", "nrtl")])
def test_flash_trace_names_the_k_value_model(package, family, ref):
    doc = copy.deepcopy(FLASH_DRUM)
    doc["thermo"] = {"package": package}
    res, _ = run(doc)
    assert f"flash.k_values_{family}" in steps(res, "F-101")
    assert ref in res["traces"]["F-101"]["references"]


def test_single_phase_flash_has_no_rachford_rice():
    units = [{"id": "FEED", "type": "feed"}, {"id": "F1", "type": "flash",
             "specs": {"temperature": q(450.0, "K"), "pressure": q(101325.0, "Pa")}},
             {"id": "V", "type": "product"}, {"id": "L", "type": "product"}]
    streams = [bt_feed("S1", "F1"),
               {"id": "S2", "from": {"unit": "F1", "port": "vapor"}, "to": {"unit": "V", "port": "in"}},
               {"id": "S3", "from": {"unit": "F1", "port": "liquid"}, "to": {"unit": "L", "port": "in"}}]
    res, _ = run(feed_doc(units, streams))
    s = steps(res, "F1")
    assert "flash.single_phase_vapor" in s
    assert "flash.rachford_rice" not in s and not any(k.startswith("flash.k_values") for k in s)


def heater_doc(specs: dict) -> dict:
    units = [{"id": "FEED", "type": "feed"}, {"id": "H1", "type": "heater", "specs": specs},
             {"id": "P", "type": "product"}]
    streams = [bt_feed("S1", "H1"),
               {"id": "S2", "from": {"unit": "H1", "port": "out"}, "to": {"unit": "P", "port": "in"}}]
    return feed_doc(units, streams)


def test_heater_trace_duty_mode_and_pressure_drop():
    res, _ = run(heater_doc({"duty": q(5.0e5, "W"), "pressure_drop": q(2.0e4, "Pa")}))
    s = steps(res, "H1")
    assert list(s) == ["common.pressure_drop", "common.flash_duty", "common.energy_balance"]
    assert val(s["common.pressure_drop"], "pressure") == pytest.approx(101325.0 - 2.0e4)
    fd = s["common.flash_duty"]
    # h_out = h_in + Q/F, then a P–H flash.
    assert val(fd, "enthalpy_out") == pytest.approx(val(fd, "enthalpy_in") + 5.0e5 / val(fd, "molar_flow"), rel=1e-6)
    assert val(fd, "temperature") == pytest.approx(stream(res, "S2")["T"])


def test_heater_trace_temperature_mode():
    res, _ = run(heater_doc({"temperature": q(330.0, "K")}))
    s = steps(res, "H1")
    assert list(s) == ["common.pressure_same", "common.flash_pt", "common.energy_balance"]
    assert val(s["common.energy_balance"], "duty") == res["units"]["H1"]["duty"]["value"] < 0


def test_mixer_and_splitter_traces():
    units = [{"id": "FA", "type": "feed"}, {"id": "FB", "type": "feed"},
             {"id": "M1", "type": "mixer"},
             {"id": "SP", "type": "splitter", "specs": {"split_out1": q(0.3, "1")}},
             {"id": "P1", "type": "product"}, {"id": "P2", "type": "product"}]
    streams = [bt_feed("A", "M1", F=60.0, zb=0.8, port="in1", feed_id="FA"),
               bt_feed("B", "M1", T=360.0, P=90000.0, F=40.0, zb=0.1, port="in2", feed_id="FB"),
               {"id": "M", "from": {"unit": "M1", "port": "out"}, "to": {"unit": "SP", "port": "in"}},
               {"id": "O1", "from": {"unit": "SP", "port": "out1"}, "to": {"unit": "P1", "port": "in"}},
               {"id": "O2", "from": {"unit": "SP", "port": "out2"}, "to": {"unit": "P2", "port": "in"}}]
    res, _ = run(feed_doc(units, streams))
    m = steps(res, "M1")
    rows = {r["label"]: r["values"] for r in m["mixer.material_balance"]["table"]["rows"]}
    assert rows == {"A": [60.0], "B": [40.0]}
    assert val(m["mixer.material_balance"], "molar_flow") == pytest.approx(100.0)
    comp = {r["label"]: r["values"][0] for r in m["mixer.composition"]["table"]["rows"]}
    assert comp["benzene"] == pytest.approx((60 * 0.8 + 40 * 0.1) / 100)
    assert val(m["mixer.pressure_lowest"], "pressure") == 90000.0
    assert val(m["common.flash_ph"], "temperature") == pytest.approx(stream(res, "M")["T"])

    s = steps(res, "SP")
    rows = {r["label"]: r["values"] for r in s["splitter.fractions"]["table"]["rows"]}
    assert rows["O1"] == pytest.approx([0.3, 30.0]) and rows["O2"] == pytest.approx([0.7, 70.0])
    assert val(s["splitter.rest"], "fraction") == pytest.approx(0.7)


def test_rachford_rice_without_two_phase_root():
    assert tr.rachford_rice([0.5, 0.5], [2.0, 3.0]) == ([], None)  # all K > 1: vapour
    assert tr.rachford_rice([0.5, 0.5], [0.2, 0.5]) == ([], None)  # all K < 1: liquid


def test_rachford_rice_binary_closed_form():
    # Binary: f(β) = 0 is linear after clearing denominators: β = −(z1·a + z2·b)/(a·b), a = K1 − 1, b = K2 − 1.
    z1, K1, K2 = 0.4, 2.5, 0.4
    z2 = 1 - z1
    exact = -(z1 * (K1 - 1) + z2 * (K2 - 1)) / ((K1 - 1) * (K2 - 1))
    _, beta = tr.rachford_rice([z1, z2], [K1, K2])
    assert beta == pytest.approx(exact, rel=1e-9)


def test_every_traced_step_has_an_equation_in_the_web_catalog():
    import re
    catalog = (ROOT / "web" / "src" / "results" / "traceCatalog.ts").read_text(encoding="utf-8")
    known = set(re.findall(r'"([a-z_]+\.[a-z_]+)": \{', catalog))
    res, _ = run(copy.deepcopy(FLASH_DRUM))
    keys = {s["key"] for t in res["traces"].values() for s in t["steps"]}
    source = (ROOT / "engine" / "opd_engine" / "adapters" / "reference.py").read_text(encoding="utf-8")
    keys |= set(re.findall(r'"((?:common|mixer|splitter|flash)\.[a-z_]+)"', source))
    keys |= {f"flash.k_values_{f}" for f in ("ideal", "activity", "eos")}
    assert keys - {"flash.k_values_"} <= known
