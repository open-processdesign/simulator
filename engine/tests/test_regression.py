"""Binary-parameter regression (T150A)."""

import json
import math

import pytest

pytest.importorskip("thermo")

from opd_engine.adapters.reference import binary_parameter_table  # noqa: E402
from opd_engine.models import BinaryParameter, load
from opd_engine.regression import _bubble, _with_parameters
from opd_engine.runtime import binary_parameters, regress, regress_json

CAS = {"ethanol": "64-17-5", "water": "7732-18-5", "mek": "78-93-3", "toluene": "108-88-3"}
# Methyl ethyl ketone (1) – toluene (2) at 50 °C: P/kPa, x1, y1 (Smith, Van Ness & Abbott,
# Introduction to Chemical Engineering Thermodynamics, Table 12.1).
MEK_TOLUENE = [(12.30, 0.0, 0.0), (15.51, 0.0895, 0.2716), (18.61, 0.1981, 0.4565), (21.63, 0.3193, 0.5934),
               (24.01, 0.4232, 0.6815), (25.92, 0.5119, 0.7440), (27.96, 0.6096, 0.8050), (30.12, 0.7135, 0.8639),
               (31.75, 0.7934, 0.9048), (34.15, 0.9102, 0.9590), (36.09, 1.0, 1.0)]


def document(package, *names, parameters=()):
    return {"components": [{"id": n, "name": n, "cas": CAS[n]} for n in names],
            "thermo": {"package": package, "binary_parameters": list(parameters)}}


def mek_request(with_y=True):
    return {"i": "mek", "j": "toluene", "data": [
        {"temperature": 323.15, "pressure": P * 1e3, "x": x, **({"y": y} if with_y else {})} for P, x, y in MEK_TOLUENE]}


def margules_fit(P1, P2):
    from scipy.optimize import least_squares

    def residuals(A):
        out = []
        for P, x, y in MEK_TOLUENE[1:-1]:
            p1 = x * P1 * math.exp((1 - x) ** 2 * (A[0] + 2 * (A[1] - A[0]) * x))
            p2 = (1 - x) * P2 * math.exp(x ** 2 * (A[1] + 2 * (A[0] - A[1]) * (1 - x)))
            out += [((p1 + p2) / (P * 1e3) - 1) / 0.01, (p1 / (p1 + p2) - y) / 0.01]
        return out

    return least_squares(residuals, (0.0, 0.0)).x


def codes(result):
    return {i["code"] for i in result["issues"]}


@pytest.mark.parametrize("package,name,true", [
    ("NRTL", "nrtl_b", (-50.0, 650.0)), ("WILSON", "wilson_b", (-190.0, -480.0)),
    ("UNIQUAC", "uniquac_b", (-60.0, -110.0)), ("PR", "kij", (-0.08,)), ("SRK", "kij", (-0.06,)),
    ("PCSAFT", "kij", (0.02,)), ("CPA", "kij", (-0.12,))])
def test_known_parameters_are_recovered(package, name, true):
    doc = document(package, "ethanol", "water")
    fs = load({"format": "opd-flowsheet", "version": "0.1", "name": "t", "units": [], "streams": [], **doc})
    fixed = [BinaryParameter(i="ethanol", j="water", name="nrtl_alpha", value=0.3, source="user")] if name == "nrtl_b" else []
    if name == "wilson_b":  # the fit keeps the a_ij of the pair
        fixed = [BinaryParameter(i=r["i"], j=r["j"], name="wilson_a", value=r["value"], source="user") for r in binary_parameter_table(fs) if r["name"] == "wilson_a"]
    th = _with_parameters(fs, name, true, fixed)
    data = []
    # One k_ij: four points are enough and make the PC-SAFT fit faster.
    points = (0.05, 0.2, 0.5, 0.9) if package in ("PCSAFT", "CPA") else (0.05, 0.1, 0.2, 0.35, 0.5, 0.7, 0.9)
    for x in points:
        P, y = _bubble(th, 343.15, x)
        data.append({"temperature": 343.15, "pressure": P, "x": x, "y": y})
    r = regress(doc, {"i": "ethanol", "j": "water", "data": data, "alpha": 0.3})
    assert r["ok"], r["issues"]
    # PC-SAFT and CPA are fitted to four points, which pins k_ij a little less tightly.
    tolerance = 1e-4 if package in ("PCSAFT", "CPA") else 1e-5
    assert [p["value"] for p in r["parameters"] if p["name"] == name] == pytest.approx(true, rel=tolerance)


@pytest.mark.parametrize("package", ["NRTL", "WILSON", "UNIQUAC"])
def test_published_data_and_infinite_dilution_activity_coefficients(package):
    r = regress(document(package, "mek", "toluene"), mek_request())
    assert r["ok"], r["issues"]
    assert r["pressure_deviation"] < 0.012 and r["vapor_deviation"] < 0.006
    # A separate two-parameter Margules fit of the same data gives ln γ1∞ and ln γ2∞. It uses the
    # database vapour pressures too: MEK's is 1.6 % below the measured one, which moves ln γ2∞
    # from 0.19 (textbook: 0.198) to 0.27.
    pure = [r["columns"]["pressure_calculated"]["values"][k] for k in (-1, 0)]
    expected = margules_fit(*pure)
    doc = document(package, "mek", "toluene", parameters=r["parameters"])
    th = _with_parameters(load({"format": "opd-flowsheet", "version": "0.1", "name": "t", "units": [], "streams": [], **doc}),
                          "none", (), [BinaryParameter(**p) for p in r["parameters"]])
    gammas = lambda x: th.flasher.liquid.to(T=323.15, P=1e5, zs=[x, 1 - x]).gammas()
    assert math.log(gammas(1e-9)[0]) == pytest.approx(expected[0], abs=0.03)
    assert math.log(gammas(1 - 1e-9)[1]) == pytest.approx(expected[1], abs=0.03)


def test_pressure_data_alone_predict_the_vapour():
    r = regress(document("NRTL", "mek", "toluene"), mek_request(with_y=False))
    assert r["vapor_deviation"] is None
    assert r["columns"]["y_calculated"]["values"] == pytest.approx([y for _, _, y in MEK_TOLUENE], abs=0.012)


def test_consistent_data_get_the_best_index():
    # Published low-pressure data; and data made from a model, which are consistent by construction.
    r = regress(document("NRTL", "mek", "toluene"), mek_request())
    assert r["consistency"]["index"] <= 2 and "regression_inconsistent" not in codes(r)
    fs = load({"format": "opd-flowsheet", "version": "0.1", "name": "t", "units": [], "streams": [],
               **document("NRTL", "ethanol", "water")})
    th = _with_parameters(fs, "nrtl_b", (100.0, 500.0), [])
    data = [{"temperature": 343.15, "pressure": P, "x": x, "y": y}
            for x in (0.05, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 0.95) for P, y in [_bubble(th, 343.15, x)]]
    for package in ("NRTL", "PR"):  # the test does not depend on the fitted model
        r = regress(document(package, "ethanol", "water"), {"i": "ethanol", "j": "water", "data": data})
        assert r["consistency"]["rms"] < 0.01 and r["consistency"]["index"] == 1


def test_a_systematic_error_in_y_is_found():
    request = mek_request()
    for point in request["data"][1:-1]:
        point["y"] -= 0.04
    r = regress(document("NRTL", "mek", "toluene"), request)
    # d ln(γ1/γ2) = dy / (y (1 − y)), at least 0.16 here.
    assert r["consistency"]["rms"] > 0.15 and "regression_inconsistent" in codes(r)


def test_too_few_vapour_points_give_no_consistency_result():
    assert regress(document("NRTL", "mek", "toluene"), mek_request(with_y=False))["consistency"] is None
    request = mek_request()
    request["data"] = request["data"][:5]
    assert regress(document("NRTL", "mek", "toluene"), request)["consistency"] is None


def test_fitted_parameters_can_be_used_as_document_parameters():
    doc = document("NRTL", "mek", "toluene")
    r = regress(doc, mek_request())
    doc["thermo"]["binary_parameters"] = r["parameters"]
    assert {row["source"] for row in binary_parameters(doc)} == {"regression"}


def test_a_model_that_cannot_describe_the_data_is_reported():
    data = [{"temperature": 343.15, "pressure": P, "x": x} for P, x in ((2e5, 0.1), (3e4, 0.4), (4e5, 0.6), (5e4, 0.9))]
    r = regress(document("PR", "ethanol", "water"), {"i": "ethanol", "j": "water", "data": data})
    assert "regression_poor_fit" in codes(r)


@pytest.mark.parametrize("package,change,code", [
    ("IDEAL", {}, "regression_package"),
    ("NRTL", {"data": []}, "regression_too_few"),
    ("NRTL", {"data": [{"temperature": 323.15, "pressure": 1e4, "x": 1.2}]}, "regression_data"),
    ("NRTL", {"data": "x"}, "regression_data"),
    ("NRTL", {"j": "argon"}, "unknown_component"),
    ("NRTL", {"alpha": -1}, "out_of_range"),
])
def test_invalid_requests(package, change, code):
    r = json.loads(regress_json(json.dumps(document(package, "mek", "toluene")), json.dumps({**mek_request(), **change})))
    assert not r["ok"] and code in codes(r)
