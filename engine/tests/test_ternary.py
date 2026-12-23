"""Ternary liquid–liquid diagrams, extraction stages and residue curves (T152A)."""

import numpy as np
import pytest

pytest.importorskip("thermo")

from opd_engine.adapters.reference import _Thermo
from opd_engine.models import Flowsheet
from opd_engine.runtime import diagram

ATM = 101325.0
CAS = {"acetone": "67-64-1", "water": "7732-18-5", "mibk": "108-10-1", "butanol": "71-36-3", "benzene": "71-43-2",
       "toluene": "108-88-3", "xylene": "106-42-3", "chloroform": "67-66-3", "methanol": "67-56-1", "ethanol": "64-17-5"}
WAM = ("water", "acetone", "mibk")
ACM = ("acetone", "chloroform", "methanol")


def doc(package, *names):
    return {"components": [{"id": n, "name": n, "cas": CAS[n]} for n in names], "thermo": {"package": package}}


def thermo(package, *names):
    return _Thermo(Flowsheet.model_validate({"format": "opd-flowsheet", "version": "0.1", "name": "t", "units": [],
                                             "streams": [], **doc(package, *names)}))


def run(package, names, type_, **request):
    return diagram(doc(package, *names), {"type": type_, "components": list(names), **request})


def ok(result):
    assert result["ok"], result["issues"]
    return result


def codes(result):
    return [i["code"] for i in result["issues"]]


def lines(result, names):
    c = result["columns"]
    return [np.array([c[f"x{p}_{n}"]["values"] for n in names]).T for p in (1, 2)]


def test_tie_lines_reach_a_plait_point():
    r = ok(run("UNIFAC", WAM, "ternary_lle", temperature=298.15, pressure=ATM))
    a, b = lines(r, WAM)
    model = thermo("UNIFAC", *WAM).flasher.liquid.GibbsExcessModel
    for x, y in zip(a[1:], b[1:]):
        gx, gy = (np.array(model.to_T_xs(298.15, list(z)).gammas()) for z in (x, y))
        assert x * gx == pytest.approx(y * gy, rel=1e-6)
        assert x.sum() == pytest.approx(1) and y.sum() == pytest.approx(1)
    assert a[0][1] == b[0][1] == 0  # starts on the water–MIBK edge
    plait = [r["plait_points"][0][n]["value"] for n in WAM]
    assert plait == pytest.approx(list((a[-1] + b[-1]) / 2), abs=5e-3) and sum(plait) == pytest.approx(1)
    assert codes(r) == []


def test_tie_lines_agree_with_the_flash():
    r = ok(run("UNIFAC", WAM, "ternary_lle", temperature=298.15))
    a, b = lines(r, WAM)
    k = len(a) // 2
    res = thermo("UNIFAC", *WAM).multiphase_flash(list((a[k] + b[k]) / 2), 298.15, ATM)
    phases = sorted((list(p.zs) for p in (res.liquid0, res.liquid1)), key=lambda z: z[0])
    assert phases[0] == pytest.approx(list(min(a[k], b[k], key=lambda z: z[0])), abs=1e-4)
    assert phases[1] == pytest.approx(list(max(a[k], b[k], key=lambda z: z[0])), abs=1e-4)


def test_band_between_two_edges():
    # Water splits with butanol and with benzene: one band, no plait point.
    names = ("water", "butanol", "benzene")
    r = ok(run("UNIFAC", names, "ternary_lle", temperature=298.15))
    a, b = lines(r, names)
    assert set(r["columns"]["region"]["values"]) == {1.0} and r["plait_points"] == [None]
    assert [a[0][2], b[0][2], a[-1][1], b[-1][1]] == pytest.approx([0] * 4, abs=1e-12)


def test_boiling_is_flagged():
    assert codes(ok(run("UNIFAC", WAM, "ternary_lle", temperature=370.0, pressure=ATM))) == ["ternary_boiling"]


def extraction(ratio, goal, **change):
    return {"solute": "acetone", "feed": {"water": 0.85, "acetone": 0.15}, "solvent": {"mibk": 1.0},
            "solvent_ratio": ratio, "raffinate_fraction": goal, **change}


def test_extraction_agrees_with_a_cascade_of_flashes():
    # Two countercurrent stages converged by substitution with the simulator's own three-phase flash.
    th = thermo("UNIFAC", *WAM)

    def stage(flow):
        res = th.multiphase_flash(list(flow / flow.sum()), 298.15, ATM)
        phases = [(np.array(p.zs), beta) for p, beta in zip((res.liquid0, res.liquid1), res.betas_liquids)]
        water, organic = sorted(phases, key=lambda p: -p[0][0])
        return water[0] * water[1] * flow.sum(), organic[0] * organic[1] * flow.sum()

    feed, solvent = np.array([0.85, 0.15, 0.0]), np.array([0.0, 0.0, 0.3])
    second = solvent
    for _ in range(40):
        first_raffinate, first_extract = stage(feed + second)
        raffinate, second = stage(first_raffinate + solvent)
    goal = raffinate[1] / raffinate.sum()
    e = ok(run("UNIFAC", WAM, "ternary_lle", temperature=298.15, extraction=extraction(0.3, goal)))["extraction"]
    assert e["stages"]["value"] == pytest.approx(2.0, abs=0.01)
    assert e["raffinate"]["value"] == pytest.approx(raffinate.sum(), rel=2e-3)
    assert e["extract"]["value"] == pytest.approx(first_extract.sum(), rel=2e-3)
    assert e["columns"]["extract_acetone"]["values"][0] == pytest.approx(first_extract[1] / first_extract.sum(), rel=5e-3)


def test_less_solvent_needs_more_stages():
    stages = [ok(run("UNIFAC", WAM, "ternary_lle", temperature=298.15, extraction=extraction(s, 0.01)))["extraction"]["stages"]["value"]
              for s in (1.0, 0.3, 0.05)]
    assert stages == sorted(stages)


@pytest.mark.parametrize("package,names,request_,code", [
    ("UNIFAC", WAM, {"components": ["water", "acetone"], "temperature": 298.15}, "ternary_components"),
    ("IDEAL", WAM, {"temperature": 298.15}, "ternary_method"),
    ("UNIFAC", ("benzene", "toluene", "xylene"), {"temperature": 298.15}, "ternary_no_split"),
    ("UNIFAC", WAM, {"temperature": 298.15, "extraction": extraction(100, 0.01)}, "extraction_one_phase"),
    ("UNIFAC", WAM, {"temperature": 298.15, "extraction": extraction(0.3, 0.2)}, "extraction_input"),
    ("UNIFAC", WAM, {"temperature": 298.15, "extraction": extraction(0.3, 0.01, feed={"water": 0.5})}, "extraction_input"),
    ("UNIFAC", WAM, {"temperature": 298.15, "extraction": extraction(0.3, 0.001, solvent={"mibk": 0.9, "acetone": 0.1})}, "extraction_pinch"),
    ("UNIFAC", WAM, {"temperature": 298.15, "extraction": extraction(0.3, 0.01, solute="mibk", feed={"water": 0.9, "mibk": 0.1})}, "extraction_region"),
])
def test_invalid_lle_requests(package, names, request_, code):
    r = run(package, names, "ternary_lle", **request_)
    assert not r["ok"] and codes(r) == [code]


def points(result, names):
    return {tuple(n for n in names if p["composition"][n]["value"] > 0): p for p in result["singular_points"]}


def test_ideal_residue_curves():
    names = ("benzene", "toluene", "xylene")
    r = ok(run("IDEAL", names, "residue_curves", pressure=ATM))
    p = points(r, names)
    assert {k[0]: v["type"] for k, v in p.items()} == {"benzene": "unstable_node", "toluene": "saddle", "xylene": "stable_node"}
    assert r["consistent"] and len(r["curves"]) == 10
    for curve in r["curves"]:
        T = curve["columns"]["temperature"]["values"]
        assert all(b >= a - 1e-6 for a, b in zip(T, T[1:]))  # the still always gets hotter


def test_residue_curve_is_tangent_to_liquid_minus_vapour():
    names = ("benzene", "toluene", "xylene")
    c = ok(run("IDEAL", names, "residue_curves", pressure=ATM, starts=[[1 / 3, 1 / 3, 1 / 3]]))["curves"][0]["columns"]
    x, T = np.array([c[f"x_{n}"]["values"] for n in names]), c["temperature"]["values"]
    th = thermo("IDEAL", *names)
    for k in range(20, 60, 3):
        res = th.flash_raw(list((x[:, k] + x[:, k + 1]) / 2), P=ATM, VF=0.0)
        drift, chord = np.array(res.liquid0.zs) - np.array(res.gas.zs), x[:, k + 1] - x[:, k]
        assert T[k] - 0.01 <= res.T <= T[k + 1] + 0.01
        assert chord @ drift / np.linalg.norm(chord) / np.linalg.norm(drift) == pytest.approx(1, abs=1e-3)


def test_acetone_chloroform_methanol_map():
    # Four azeotropes at 1 atm (Gmehling, Azeotropic Data): 64.5, 55.4, 53.4 °C and the saddle at 57.5 °C.
    r = ok(run("NRTL", ACM, "residue_curves", pressure=ATM))
    p = points(r, ACM)
    found = {k: (round(v["temperature"]["value"] - 273.15, 1), v["type"]) for k, v in p.items() if v["azeotrope"]}
    expected = {("acetone", "chloroform"): (64.5, "stable_node"), ("acetone", "methanol"): (55.4, "unstable_node"),
                ("chloroform", "methanol"): (53.4, "unstable_node"), ACM: (57.5, "saddle")}
    assert set(found) == set(expected)
    for key, (T, kind) in expected.items():
        assert found[key][0] == pytest.approx(T, abs=0.5) and found[key][1] == kind
    assert r["consistent"] and codes(r) == []
    assert sum(c["kind"] == "boundary" for c in r["curves"]) == 4


def test_liquid_split_is_flagged():
    r = ok(run("UNIFAC", ("water", "ethanol", "benzene"), "residue_curves", pressure=ATM))
    assert "diagram_two_liquids" in codes(r)


@pytest.mark.parametrize("package,request_,code", [
    ("PR", {"pressure": ATM}, "ternary_method"),
    ("IDEAL", {"pressure": 0}, "out_of_range"),
    ("IDEAL", {"pressure": ATM, "starts": [[0.5, 0.6, 0.1]]}, "ternary_starts"),
    ("IDEAL", {"pressure": 9e6}, "diagram_no_equilibrium"),
])
def test_invalid_residue_requests(package, request_, code):
    r = run(package, ("benzene", "toluene", "xylene"), "residue_curves", **request_)
    assert not r["ok"] and codes(r) == [code]
