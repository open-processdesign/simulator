"""Estimated NRTL, Wilson and UNIQUAC parameters (T181)."""

import math

import pytest

pytest.importorskip("thermo")

import numpy as np  # noqa: E402
from thermo import NRTL, UNIQUAC, Wilson  # noqa: E402

from opd_engine import runtime  # noqa: E402
from opd_engine.adapters import activity_estimates as estimates  # noqa: E402

CAS = {"acetone": "67-64-1", "hexane": "110-54-3", "ethyl acetate": "141-78-6", "cyclohexane": "110-82-7",
       "2-propanol": "67-63-0", "toluene": "108-88-3", "water": "7732-18-5", "ethanol": "64-17-5",
       "benzene": "71-43-2", "nitrogen": "7727-37-9", "acetaldehyde": "75-07-0"}


def document(package, *names, **thermo):
    return {"components": [{"id": n.replace(" ", "_").replace("2-propanol", "ipa"), "name": n, "cas": CAS[n]} for n in names],
            "thermo": {"package": package, **thermo}}


@pytest.mark.parametrize("package", ["NRTL", "WILSON", "UNIQUAC"])
@pytest.mark.parametrize(("light", "heavy", "T", "x"), [
    # CRC Handbook and Lange's Handbook, as listed in Wikipedia, "Azeotrope tables"; from weight %.
    # Ethyl acetate and cyclohexane come out 1.4 K too low, the other two within 1.3 K.
    ("acetone", "hexane", 49.8, 0.681),
    ("ethyl acetate", "cyclohexane", 72.8, 0.529),
    ("2-propanol", "hexane", 62.7, 0.300),
])
def test_azeotropes_of_pairs_without_data(package, light, heavy, T, x):
    doc = document(package, light, heavy)
    rows = runtime.binary_parameters(doc)
    assert {r["source"] for r in rows} == {"estimated"} and {r["reference"] for r in rows} == {"PC-SAFT, Rehner et al. 2023"}
    i, j = (c["id"] for c in doc["components"])
    result = runtime.diagram(doc, {"type": "txy", "i": i, "j": j, "pressure": 101325})
    (azeotrope,) = result["azeotropes"]
    assert azeotrope["temperature"]["value"] == pytest.approx(T + 273.15, abs=1.5)
    assert azeotrope["x"]["value"] == pytest.approx(x, abs=0.05)
    note = next(issue for issue in result["issues"] if issue["code"] == "estimated_binary_parameters")
    assert note["severity"] == "info" and note["params"]["count"] == 1


def test_formulas_agree_with_thermo():
    T, x = 330.0, estimates._X
    size = ((2.1, 0.92), (1.97, 1.4))
    models = [
        (NRTL(T=T, xs=[0.5, 0.5], tau_bs=[[0, 300.0], [-50.0, 0]], alpha_cs=[[0, 0.3], [0.3, 0]]),
         estimates._nrtl(300.0, -50.0, 0.3, T)),
        (Wilson(T=T, xs=[0.5, 0.5], lambda_as=[[0, 0.2], [-0.2, 0]], lambda_bs=[[0, -200.0], [-90.0, 0]]),
         estimates._wilson(-200.0, -90.0, (0.2, -0.2), T)),
        (UNIQUAC(T=T, xs=[0.5, 0.5], rs=list(size[0]), qs=list(size[1]), tau_bs=[[0, -150.0], [40.0, 0]]),
         estimates._uniquac(-150.0, 40.0, size, T))]
    for model, ours in models:
        gammas = np.array([model.to_T_xs(T, [float(v), float(1 - v)]).gammas() for v in x])
        assert ours == pytest.approx(np.log(gammas).T.reshape(-1), abs=1e-9)


def test_another_measured_table_comes_before_unifac():
    # The Wilson table has 520 pairs, the NRTL table 658: a pair of the second only.
    from thermo.interaction_parameters import IPDB

    pair = next(k for k in IPDB.tables["ChemSep NRTL"] if k not in IPDB.tables["ChemSep Wilson"] and "67-64-1" in k)
    assert estimates.estimate("Wilson", *pair.split()).reference == "ChemSep NRTL"


def test_wrong_table_is_not_a_source():
    # UNIQUAC of ChemSep for acetaldehyde and water is far from UNIFAC and from the other tables.
    cas = CAS["acetaldehyde"], CAS["water"]
    size = ((1.8991, 0.92), (1.796, 1.4))
    T = 330.0
    table = estimates._uniquac(*estimates._table("UNIQUAC", cas, "bij"), size, T)
    predicted, reference = estimates._target("Wilson", cas, size, T) if not estimates._table("NRTL", cas, "bij") \
        else (estimates._measured("Wilson", cas, size, T)[0], "Dortmund UNIFAC")
    assert reference == "Dortmund UNIFAC"
    assert math.sqrt(np.mean((table - predicted) ** 2)) > 1


def test_wilson_gives_no_estimate_for_two_liquids():
    rows = runtime.binary_parameters(document("WILSON", "benzene", "water"))
    assert {r["source"] for r in rows} == {"missing"}
    rows = runtime.binary_parameters(document("NRTL", "benzene", "water"))
    assert {r["source"] for r in rows} == {"estimated"}


def test_estimated_nrtl_separates_benzene_and_water():
    doc = document("NRTL", "benzene", "water")
    b = {(r["i"], r["name"]): r["value"] for r in runtime.binary_parameters(doc)}
    alpha = b[("benzene", "nrtl_alpha")]
    model = NRTL(T=298.15, xs=[0.5, 0.5], tau_bs=[[0, b[("benzene", "nrtl_b")]], [b[("water", "nrtl_b")], 0]],
                 alpha_cs=[[0, alpha], [alpha, 0]])
    # 1/γ∞ is about the solubility: benzene in water 0.0004, water in benzene 0.003 (mole fractions).
    first, second = (model.to_T_xs(298.15, xs).gammas() for xs in ([1e-9, 1 - 1e-9], [1 - 1e-9, 1e-9]))
    assert 1e2 < first[0] < 1e4 and 30 < second[1] < 1e4


def test_order_document_then_database_then_estimate():
    entry = {"i": "acetone", "j": "hexane", "name": "nrtl_b", "value": 123.0, "source": "user"}
    rows = {(r["i"], r["j"], r["name"]): r for r in runtime.binary_parameters(
        document("NRTL", "acetone", "hexane", "water", "nitrogen", binary_parameters=[entry]))}
    assert rows[("acetone", "hexane", "nrtl_b")] == {**entry}
    assert rows[("hexane", "acetone", "nrtl_b")]["source"] == "estimated"  # editing one value keeps the other
    assert rows[("acetone", "water", "nrtl_b")]["source"] == "database"
    assert rows[("acetone", "nitrogen", "nrtl_b")]["source"] == "missing"  # no groups for a permanent gas
