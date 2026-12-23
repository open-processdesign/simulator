"""Material and energy balance check (T146)."""

import json
from pathlib import Path
from types import SimpleNamespace

import jsonschema
import pytest

pytest.importorskip("thermo")

from opd_engine.adapters.balance import balance_issues, flowsheet_balance
from opd_engine.models import load
from opd_engine.runtime import simulate

ROOT = Path(__file__).resolve().parents[2]
SCHEMA = json.loads((ROOT / "schema" / "flowsheet.schema.json").read_text(encoding="utf-8"))
EXAMPLES = sorted((ROOT / "examples").glob("*.opd.json"))


def q(value, unit):
    return {"value": value, "unit": unit}


@pytest.mark.parametrize("path", EXAMPLES, ids=lambda p: p.name.split(".")[0])
def test_every_example_closes(path):
    out = simulate(json.loads(path.read_text(encoding="utf-8")))
    assert out["converged"]
    jsonschema.validate(out["document"], SCHEMA)
    load(out["document"])
    balance = out["document"]["results"]["balance"]
    for entry in (balance["overall"], *balance["units"].values()):
        assert abs(entry["mass_error"]["value"]) < 1e-6
        assert abs(entry["energy_error"]["value"]) < 1e-6
    assert not [i for i in out["issues"] if "balance_open" in i["code"]]


def machine(kind, inlet, specs):
    return simulate({
        "format": "opd-flowsheet", "version": "0.1", "name": kind,
        "components": [{"id": "nitrogen", "name": "nitrogen", "cas": "7727-37-9"}], "thermo": {"package": "PR"},
        "units": [{"id": "F", "type": "feed"}, {"id": "U", "type": kind, "specs": specs}, {"id": "P", "type": "product"}],
        "streams": [{"id": "S1", "from": {"unit": "F", "port": "out"}, "to": {"unit": "U", "port": "in"},
                     "state": {"temperature": q(400.0, "K"), "pressure": q(inlet, "Pa"), "molar_flow": q(10.0, "mol/s"),
                               "mole_fractions": {"nitrogen": 1.0}}},
                    {"id": "S2", "from": {"unit": "U", "port": "out"}, "to": {"unit": "P", "port": "in"}}]})


@pytest.mark.parametrize("kind,inlet,specs,work_sign", [
    ("compressor", 1e5, {"pressure": q(4e5, "Pa")}, 1),
    ("expander", 4e5, {"pressure": q(1e5, "Pa")}, -1),
    ("multistage_compressor", 1e5, {"pressure": q(9e5, "Pa"), "number_of_stages": q(3, "1"),
                                    "intercool_temperature": q(400.0, "K")}, 1),
])
def test_work_and_intercooling_have_the_right_sign(kind, inlet, specs, work_sign):
    out = machine(kind, inlet, specs)
    assert out["converged"], out["issues"]
    entry = out["document"]["results"]["balance"]["units"]["U"]
    assert entry["work"]["value"] * work_sign > 0
    assert entry["heat"]["value"] < 0 if kind == "multistage_compressor" else entry["heat"]["value"] == 0
    assert abs(entry["energy_error"]["value"]) < 1e-6


def test_reactor_generation_is_reported_per_component():
    out = simulate(json.loads((ROOT / "examples" / "water-gas-shift-equilibrium.opd.json").read_text(encoding="utf-8")))
    parts = out["document"]["results"]["balance"]["components"]
    generated = [c["generated"]["value"] for c in parts.values()]
    assert max(generated) > 0 > min(generated)
    assert sum(generated) == pytest.approx(0, abs=1e-9)  # the shift reaction keeps the number of moles


def test_an_open_balance_is_reported():
    doc = load({"format": "opd-flowsheet", "version": "0.1", "name": "leak",
                "components": [{"id": "a", "name": "a", "cas": "7727-37-9"}], "thermo": {"package": "PR"},
                "units": [{"id": "F", "type": "feed"}, {"id": "V", "type": "valve"}, {"id": "P", "type": "product"}],
                "streams": [{"id": "S1", "from": {"unit": "F", "port": "out"}, "to": {"unit": "V", "port": "in"}},
                            {"id": "S2", "from": {"unit": "V", "port": "out"}, "to": {"unit": "P", "port": "in"}}]})
    th = SimpleNamespace(ids=["a"], constants=SimpleNamespace(MWs=[28.0], Hfgs=[0.0]))
    state = lambda F, H: SimpleNamespace(F=F, zs=[1.0], H=H)  # noqa: E731
    balance = flowsheet_balance(doc, th, {"S1": state(10.0, 100.0), "S2": state(9.0, 200.0)}, {})
    assert balance["units"]["V"]["mass_error"]["value"] == pytest.approx(-0.1)
    codes = {i.code for i in balance_issues(balance)}
    assert codes == {"mass_balance_open", "energy_balance_open", "mass_balance_open_overall", "energy_balance_open_overall"}
