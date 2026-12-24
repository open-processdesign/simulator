import json
import math

import pytest

from opd_engine.adapters.reference import _Thermo
from opd_engine.envelope_lines import envelope_lines
from opd_engine.models import load


COMPONENTS = [{"id": "e", "name": "Ethane", "cas": "74-84-0"},
              {"id": "p", "name": "Propane", "cas": "74-98-6"}]


@pytest.mark.parametrize("package", ["PR", "SRK"])
def test_quality_lines_join_critical_locus_and_close_balance(package):
    doc = {"format": "opd-flowsheet", "version": "0.1", "name": "Binary", "components": COMPONENTS,
           "thermo": {"package": package}, "units": [], "streams": []}
    result = envelope_lines(doc, {"mole_fractions": {"e": 0.5, "p": 0.5}, "qualities": [0, 0.5, 1],
                                  "critical_locus": True, "locus_points": 11})
    assert result["ok"], result
    assert len(result["critical_locus"]) == 1
    locus = result["critical_locus"][0]["points"]
    assert len(locus) == 11
    th = _Thermo(load(doc))
    for point, index in ((locus[0], 1), (locus[-1], 0)):
        assert point["temperature"] == th.constants.Tcs[index]
        assert point["pressure"] == th.constants.Pcs[index]
    center = locus[5]
    assert [line["label"] for line in result["lines"]] == ["bubble", "quality", "dew"]
    for line in result["lines"]:
        q, points = line["quality"], line["points"]
        assert len(points) > 5
        if q in (0, 1):
            expected = th.flash_raw([0.5, 0.5], P=1e5, VF=q)
            assert points[0]["temperature"] == pytest.approx(expected.T, abs=1e-3)
            assert points[0]["pressure"] == pytest.approx(expected.P)
        for a, b in zip(points, points[1:]):
            assert abs(math.log(a["pressure"] / b["pressure"])) < 0.2
        for point in points:
            T, P, x, y = (point[key] for key in ("temperature", "pressure", "liquid", "vapor"))
            # One mole of 50/50 feed has 0.5 mol of each component.
            assert [(1 - q) * a + q * b for a, b in zip(x, y)] == pytest.approx([0.5, 0.5], abs=1e-7)
            assert sum(x) == pytest.approx(1, abs=1e-7)
            assert sum(y) == pytest.approx(1, abs=1e-7)
            liquid = th.flasher.liquid.to(T=T, P=P, zs=x)
            gas = th.flasher.gas.to(T=T, P=P, zs=y)
            assert liquid.fugacities() == pytest.approx(gas.fugacities(), rel=2e-7)
            assert liquid.V() < gas.V()
        assert line["stop"]["reason"] == "near_critical"
        assert points[-1]["temperature"] == pytest.approx(center["temperature"], abs=0.2)
        assert points[-1]["pressure"] == pytest.approx(center["pressure"], rel=0.005)
    json.dumps(result, allow_nan=False)


def test_end_of_a_line_does_not_depend_on_its_start():
    doc = {"components": COMPONENTS, "thermo": {"package": "PR"}}
    for start in (91300, 96500, 101000):  # these ended up to 0.21 K away from the critical point
        result = envelope_lines(doc, {"mole_fractions": {"e": 0.5, "p": 0.5}, "qualities": [0, 1], "start_pressure": start,
                                      "critical_locus": True, "locus_points": 11})
        center = result["critical_locus"][0]["points"][5]
        for line in result["lines"]:
            assert line["points"][-1]["temperature"] == pytest.approx(center["temperature"], abs=0.12)


@pytest.mark.parametrize(("options", "code"), [
    ({"mole_fractions": {"e": 1}}, "envelope_needs_mixture"),
    ({"mole_fractions": {"e": 0.5, "p": float("inf")}}, "out_of_range"),
    ({"mole_fractions": {"e": 0.5, "p": 0.5}, "qualities": [1.5]}, "out_of_range"),
    ({"critical_locus": True, "locus_points": 2}, "invalid_option"),
])
def test_bad_input(options, code):
    result = envelope_lines({"components": COMPONENTS}, options)
    assert not result["ok"]
    assert result["issues"][0]["code"] == code
    json.dumps(result, allow_nan=False)
