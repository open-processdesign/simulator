"""Error statistics of the published cases (T1403, D903)."""

import json
import math
import statistics as st

import pytest

pytest.importorskip("thermo")

from chemicals import Pc, Tc, omega
from test_evidence_ranges import CASES, EXAMPLES, ROOT
from thermo import PRMIX

from opd_engine.__main__ import errors_markdown
from opd_engine.adapters import cubic_kij
from opd_engine.evidence.errors import quantity, statistics
from opd_engine.runtime import benchmark, evidence_errors, evidence_errors_json, tool_json


@pytest.fixture(scope="module")
def run():
    """Fast cases of several kinds, solved."""
    names = ("propane-butane-273k", "propane-butane-313k", "hydrate-natural-gas", "hydrate-co2-h2s", "dwsim-heater-valve-drum", "dwsim-gas-compressor", "isentropic-compression-srk",
             "gas-diffusion-helium", "carbonate-ph", "evaporator-single")
    return [{"case": CASES[n], "answer": benchmark(EXAMPLES.get(CASES[n].get("example")), CASES[n])} for n in names]


def group(lines, **wanted):
    found = [x for x in lines if all(x[k] == v for k, v in wanted.items())]
    assert len(found) == 1, (wanted, found)
    return found[0]


def check(line, errors):
    assert line["points"] == len(errors)
    assert line["mean_absolute"] == pytest.approx(st.fmean(abs(e) for e in errors), rel=1e-6)
    assert line["root_mean_square"] == pytest.approx(math.sqrt(st.fmean(e * e for e in errors)), rel=1e-6)
    assert line["bias"] == pytest.approx(st.fmean(errors), rel=1e-6, abs=1e-12)
    assert abs(line["largest"]["error"]) == pytest.approx(max(map(abs, errors)), rel=1e-6)


def bubble_pressure(cas, x, T):
    """Pa; successive substitution on the fugacities of Peng–Robinson, without the engine's flash."""
    kij = cubic_kij.kij("PR", *cas).value
    constants = dict(Tcs=[Tc(c) for c in cas], Pcs=[Pc(c) for c in cas], omegas=[omega(c) for c in cas], kijs=[[0, kij], [kij, 0]])
    P, y = 3e5, list(x)
    for _ in range(300):
        liquid, gas = PRMIX(T=T, P=P, zs=x, **constants), PRMIX(T=T, P=P, zs=y, **constants)
        y = [a * math.exp((liquid if hasattr(liquid, "lnphis_l") else gas).lnphis_l[i] - (gas.lnphis_g if hasattr(gas, "lnphis_g") else gas.lnphis_l)[i])
             for i, a in enumerate(x)]
        total = sum(y)
        P, y = P * total, [v / total for v in y]
    assert total == pytest.approx(1, abs=1e-10)
    return P


def test_bubble_pressures_recalculated_without_the_runner(run):
    errors = []
    for name in ("propane-butane-273k", "propane-butane-313k"):
        case = CASES[name]
        for point in case["points"]:
            P = bubble_pressure([c["cas"] for c in case["components"]], [point["x"][c["id"]] for c in case["components"]], case["fixed"]["temperature"]["value"])
            errors.append((P / 1e3 - point["pressure"]) / point["pressure"])
    check(group(statistics(run), quantity="bubble_pressure", method="PR", evidence="experiment"), errors)


def test_hydrate_temperatures_recalculated_without_the_runner(run):
    errors = []
    for name in ("hydrate-natural-gas", "hydrate-co2-h2s"):
        for r in CASES[name]["runs"]:
            answer = json.loads(tool_json("gas_hydrate", json.dumps(r["document"]), json.dumps(r["request"])))
            errors.append(answer["values"]["hydrate_temperature"]["value"] - r["checks"][0]["reference"])
    check(group(statistics(run), quantity="temperature", method="gas_hydrate"), errors)


def test_kinds_of_evidence_are_never_pooled(run):
    lines = statistics(run)
    for x in lines:
        assert {CASES[c]["source"]["kind"] for c in x["cases"]} == {x["evidence"]}
    power = [x for x in lines if x["quantity"] == "duty_or_power"]
    assert {(x["method"], x["evidence"]) for x in power} == {("PR", "simulator"), ("SRK", "standard")}
    assert {x["method"] for x in lines if x["quantity"] == "diffusion"} == {"gas_chapman_enskog", "gas_fuller"}
    # Nothing is lost on the way.
    assert sum(x["points"] + x["without_value"] + x["near_zero"] for x in lines) == sum(len(r["answer"]["rows"]) for r in run)


def row(reference, value, unit="kmol/h", path="streams.S1.molar_flow", **more):
    return {"label": {"en": "a", "tr": "a"}, "model": "PR", "quantity": None, "reference": reference, "value": value, "unit": unit, "path": path, **more}


def made(*rows):
    return statistics([{"case": {"id": "c", "group": "units", "source": {"kind": "simulator"}}, "answer": {"rows": list(rows)}}])


def test_near_zero_and_missing_answers_are_counted_not_averaged():
    line, = made(row(100, 101), row(0, 0.1), row(0.5, 5), row(50, None))
    assert (line["points"], line["near_zero"], line["without_value"]) == (1, 2, 1) and line["mean_absolute"] == pytest.approx(0.01)
    empty, = made(row(50, None))
    assert empty["points"] == 0 and empty["mean_absolute"] is None and empty["largest"] is None
    # A small volume in m³/kg is no small quantity.
    assert made(row(53.0, 53.0, "m3/kg", "streams.S1.volumetric_flow"), row(0.001, 0.00101, "m3/kg", "streams.S2.volumetric_flow"))[0]["points"] == 2


def test_scales():
    assert made(row(200, 209, "degF", "streams.S1.temperature"))[0]["bias"] == pytest.approx(5)  # K
    fraction, = made(row(4.0, 6.0, "%", "streams.S1.mass_fractions.a"), row(0.5, 0.48, "1", "streams.S1.mole_fractions.a"))
    assert fraction["scale"] == "1" and fraction["mean_absolute"] == pytest.approx(0.02) and fraction["bias"] == pytest.approx(0)


def test_every_compared_value_has_a_quantity():
    names = {quantity({"quantity": None, "path": c["path"], "unit": c["unit"]}) for case in CASES.values() for r in case.get("runs") or [case] for c in r.get("checks", [])}
    words = json.loads((ROOT / "web" / "locales" / "tools.json").read_text(encoding="utf-8"))["evidence"]["errors"]
    assert names <= set(words["quantities"])
    methods = {c["calculation"] for c in CASES.values() if c["kind"] == "calculation"} - {"diffusion"}
    assert methods <= set(words["methods"])


def test_the_app_and_the_command_line_give_the_same(run):
    answer = evidence_errors({"results": run})
    assert answer["statistics"] == statistics(run)
    assert json.loads(evidence_errors_json(json.dumps({"results": run}))) == json.loads(json.dumps(answer))
    table = errors_markdown([(r["case"], r["answer"]) for r in run])
    assert "| vle | bubble pressure | PR | experiment | 10 |" in table and len(table.splitlines()) == 2 + len(answer["statistics"])
