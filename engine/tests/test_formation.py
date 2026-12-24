"""Formation data of the components (T184)."""

import pytest

pytest.importorskip("thermo")

from opd_engine.adapters.reference import _Thermo  # noqa: E402
from opd_engine.data.formation import FORMATION  # noqa: E402
from opd_engine.models import Flowsheet  # noqa: E402
from opd_engine.runtime import simulate  # noqa: E402

q = lambda v, u: {"value": v, "unit": u}  # noqa: E731


def flowsheet(components, stoichiometry=None):
    """Isothermal reactor with full conversion of the first component."""
    ids = [f"c{k}" for k in range(len(components))]
    doc = {"format": "opd-flowsheet", "version": "0.1", "name": "t", "units": [], "streams": [], "thermo": {"package": "IDEAL"},
           "components": [{"id": i, "name": n, "cas": cas} for i, (n, cas) in zip(ids, components)]}
    if stoichiometry:
        feed = {i: max(-n, 0) for i, n in zip(ids, stoichiometry)}
        doc["units"] = [{"id": "F", "type": "feed"}, {"id": "P", "type": "product"},
                        {"id": "R", "type": "conversion_reactor", "specs": {"temperature": q(600.0, "K")},
                         "options": {"reactions": [{"stoichiometry": dict(zip(ids, stoichiometry)), "key": ids[0], "conversion": 1.0}]}}]
        doc["streams"] = [
            {"id": "S1", "from": {"unit": "F", "port": "out"}, "to": {"unit": "R", "port": "in"},
             "state": {"temperature": q(600.0, "K"), "pressure": q(1e5, "Pa"), "molar_flow": q(sum(feed.values()), "mol/s"),
                       "mole_fractions": {i: n / sum(feed.values()) for i, n in feed.items()}}},
            {"id": "S2", "from": {"unit": "R", "port": "out"}, "to": {"unit": "P", "port": "in"}}]
    return doc


def constants(cas):
    return _Thermo(Flowsheet.model_validate(flowsheet([("x", cas)]))).constants


@pytest.mark.parametrize(("lower", "higher"), [
    ("112-95-8", "629-94-7"),    # eicosane, heneicosane
    ("112-31-2", "112-44-7"),    # decanal, undecanal
    ("591-78-6", "110-43-0"),    # 2-hexanone, 2-heptanone
])
def test_homologues_differ_by_a_methylene_group(lower, higher):
    # −20.6 kJ/mol per CH2 in the gas at 298 K (Benson). TRC's values at 0 K break the series.
    assert constants(higher).Hfgs[0] - constants(lower).Hfgs[0] == pytest.approx(-20.6e3, abs=3e3)


@pytest.mark.parametrize(("cas", "Hf"), [
    ("542-92-7", 134.3e3),   # cyclopentadiene (NIST WebBook 134–139)
    ("75-76-3", -286.6e3),   # tetramethylsilane (JANAF)
    ("2189-60-8", -96.1e3),  # 1-phenyloctane; API TDB has +538.8
])
def test_contradicted_entries_are_replaced(cas, Hf):
    assert constants(cas).Hfgs[0] == pytest.approx(Hf, abs=500)


def test_undisputed_values_are_untouched():
    c = constants("71-43-2")
    assert "71-43-2" not in FORMATION and c.Hfgs[0] == pytest.approx(82.9e3, abs=500) and c.Gfgs[0] == pytest.approx(129.7e3, abs=700)


def test_missing_entropy_is_filled_and_consistent():
    H, G, *_ = FORMATION["78-83-1"] if "78-83-1" in FORMATION else next(v for v in FORMATION.values() if v[3] == "Joback")
    cas = next(k for k, v in FORMATION.items() if v[:2] == (H, G))
    c = constants(cas)
    assert c.Gfgs[0] == G and c.Sfgs[0] == pytest.approx((H - G) / 298.15)


def test_a_reactor_with_estimated_data_says_so():
    estimate = next(cas for cas, v in FORMATION.items() if v[2] == "Joback")
    note = lambda out: [i for i in out["issues"] if i["code"] == "estimated_formation_data"]  # noqa: E731
    # Only the component that reacts is named.
    out = simulate(flowsheet([("benzene", "71-43-2"), ("hydrogen", "1333-74-0"), ("cyclohexane", "110-82-7"), ("x", estimate)], [-1, -3, 1, 0]))
    assert out["converged"], out["issues"]
    assert not note(out)
    out = simulate(flowsheet([("x", estimate), ("y", estimate)], [-1, 1]))
    assert note(out)[0]["params"]["components"] == "x, y"


def test_measured_liquids_come_before_estimates():
    """T369, T370: ΔHf of the liquid from the table plus the heat of vaporization; glycidol was 71 kJ/mol off with Joback's epoxide ring."""
    from chemicals.reaction import Hfg, Hfl

    from opd_engine.adapters.correlations import property_data
    from opd_engine.adapters.formation import estimated
    from opd_engine.models import Component

    liquids = {cas: row for cas, row in FORMATION.items() if row[2].endswith("liquid")}
    assert len(liquids) >= 10
    for cas, (H, *_) in liquids.items():
        _, props = property_data([Component(id="a", name="a", cas=cas)])
        source = "CRC" if liquids[cas][2].startswith("CRC") else "WEBBOOK"
        assert H == pytest.approx(Hfl(cas, method=source) + props.EnthalpyVaporizations[0](298.15), abs=50), cas
    # Water opens the rings of propylene oxide and glycidol with nearly the same heat; all the other values are gas data (ATcT, CRC Handbook).
    water, glycol, glycerol, oxide = (Hfg(c) for c in ("7732-18-5", "57-55-6", "56-81-5", "75-56-9"))
    propylene_oxide, glycidol = glycol - water - oxide, glycerol - water - FORMATION["556-52-5"][0]
    assert glycidol == pytest.approx(propylene_oxide, abs=5e3)
    assert not estimated("26171-83-5") or FORMATION["26171-83-5"][3] == "Joback"  # its entropy still is an estimate
