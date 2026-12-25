"""Estimates of pairs from PC-SAFT with a published k_ij, and separations far from the measurements of a pair (T1345)."""

import copy
import csv
import json
from pathlib import Path

import numpy as np
import pytest

pytest.importorskip("thermo")

from chemicals import Pc, Tc, omega  # noqa: E402
from scipy.optimize import least_squares  # noqa: E402
from thermo import ChemicalConstantsPackage, PRMIX, SRKMIX  # noqa: E402

from opd_engine import runtime  # noqa: E402
from opd_engine.adapter import Severity  # noqa: E402
from opd_engine.adapters import activity_estimates, cubic_kij, pcsaft_pairs, saft, vle_data  # noqa: E402
from opd_engine.adapters.group_models import binary_model  # noqa: E402
from opd_engine.adapters.reference import ReferenceAdapter  # noqa: E402

CYCLOHEXANE, CHLOROBENZENE, BENZENE = "110-82-7", "108-90-7", "71-43-2"


def _measured_pairs(model, step):
    """Pairs whose parameters were fitted to measurements and that also have a published k_ij of PC-SAFT."""
    known = saft._pcsaft_pairs()
    pairs = [(i, j) for i, j, name in vle_data._rows() if name == model and frozenset((i, j)) in known]
    return sorted(pairs)[::step]


def _rms(difference):
    return float(np.sqrt(np.mean(np.square(difference))))


def test_estimates_are_closer_to_measurements_than_unifac():
    """ln γ against NRTL parameters fitted to vapour–liquid measurements, over the whole composition."""
    errors = []
    for cas in _measured_pairs("NRTL", 12):
        T = pcsaft_pairs.temperature(*cas)
        fit = vle_data.activity("NRTL", *cas, wide=False)
        measured = activity_estimates._nrtl(*fit.b, fit.alpha, T)
        ours = pcsaft_pairs.ln_gammas(*cas, T)
        groups = binary_model(*cas, True, T)
        if ours is None or groups is None or groups[1]:
            continue
        unifac = np.log(np.array([groups[0].to_T_xs(T, [float(x), float(1 - x)]).gammas() for x in pcsaft_pairs.X]).T.reshape(-1))
        errors.append((_rms(ours - measured), _rms(unifac - measured)))
    ours, unifac = np.median(errors, axis=0)
    assert len(errors) > 50
    assert ours < 0.08 and ours < 0.85 * unifac


@pytest.mark.parametrize("package", ["PR", "SRK"])
def test_cubic_kij_is_near_the_measured_one(package):
    """Without the estimate these pairs would have k_ij = 0."""
    errors = []
    for cas in _measured_pairs(package, 12):
        found = pcsaft_pairs.kij(package, *cas)
        if found is not None and cubic_kij.eppr78(*cas) is None:
            measured = vle_data.kij(package, *cas)[0]
            errors.append((abs(found - measured), abs(measured)))
    ours, zero = np.median(errors, axis=0)
    assert len(errors) > 60
    assert ours < 0.01 and ours < 0.35 * zero


@pytest.mark.parametrize("package, equation", [("PR", PRMIX), ("SRK", SRKMIX)])
def test_cubic_activity_agrees_with_thermo(package, equation):
    cas, T, kij = (CYCLOHEXANE, CHLOROBENZENE), 380.0, 0.03

    def ln_phi(x):
        phase = equation(Tcs=[Tc(c) for c in cas], Pcs=[Pc(c) for c in cas], omegas=[omega(c) for c in cas], zs=[x, 1 - x],
                         kijs=[[0, kij], [kij, 0]], T=T, P=pcsaft_pairs._P)
        return np.array(phase.lnphis_l)

    pure = ln_phi(1 - 1e-9)[0], ln_phi(1e-9)[1]
    expected = (np.array([ln_phi(float(x)) for x in pcsaft_pairs.X]) - pure).T.reshape(-1)
    assert pcsaft_pairs._cubic_ln_gammas(package, cas, T, kij) == pytest.approx(expected, abs=2e-5)


def test_activity_coefficients_follow_gibbs_and_duhem():
    """x₁ d ln γ₁ + x₂ d ln γ₂ = 0, so the integral of ln(γ₁/γ₂) over x is zero (constant T; the effect of the volumes is small)."""
    g1, g2 = np.array(pcsaft_pairs.ln_gammas(CYCLOHEXANE, CHLOROBENZENE, 380.0)).reshape(2, -1)
    x = pcsaft_pairs.X
    excess = x * g1 + (1 - x) * g2
    slope = np.gradient(excess, x)
    assert slope[3:6] == pytest.approx((g1 - g2)[3:6], abs=0.02)
    assert g1[0] > g1[4] > g1[-1] > -1e-3 and g2[-1] > g2[4] > g2[0] > -1e-3


def test_order_of_the_pair_changes_nothing():
    there = np.array(pcsaft_pairs.ln_gammas(CYCLOHEXANE, CHLOROBENZENE, 380.0)).reshape(2, -1)
    back = np.array(pcsaft_pairs.ln_gammas(CHLOROBENZENE, CYCLOHEXANE, 380.0)).reshape(2, -1)
    assert there == pytest.approx(back[::-1, ::-1], abs=1e-9)
    assert pcsaft_pairs.kij("PR", CYCLOHEXANE, CHLOROBENZENE) == pytest.approx(pcsaft_pairs.kij("PR", CHLOROBENZENE, CYCLOHEXANE), abs=2e-4)


def test_no_estimate_without_a_published_value_or_near_a_critical_point():
    assert saft.published_kij("71-43-2", "0-00-0") is None and pcsaft_pairs.kij("PR", "71-43-2", "0-00-0") is None
    assert pcsaft_pairs.ln_gammas(CYCLOHEXANE, CHLOROBENZENE, 0.91 * min(Tc(CYCLOHEXANE), Tc(CHLOROBENZENE))) is None
    methane = "74-82-8"
    assert saft.published_kij(methane, BENZENE) is not None and pcsaft_pairs.kij("PR", methane, BENZENE) is None


def test_pairs_with_water_keep_unifac():
    """γ of toluene at infinite dilution in water at 25 °C is 8954 (10.1016/j.fluid.2006.02.022); PC-SAFT is 90 times too low there."""
    water, toluene = "7732-18-5", "108-88-3"
    assert saft.published_kij(water, toluene) is not None and pcsaft_pairs.ln_gammas(toluene, water, 298.15) is None
    guess = activity_estimates.estimate("NRTL", toluene, water)
    assert "UNIFAC" in guess.reference
    assert activity_estimates._nrtl(*guess.b, guess.alpha, 298.15, np.array([1e-9]))[0] == pytest.approx(np.log(8954), abs=0.7)


def test_pairs_with_contradicted_measurements_are_left_out():
    """D790: the boiling points of these pairs miss measured activity coefficients by a factor of 3 to 20."""
    for pair in (("67-68-5", "78-93-3"), ("67-63-0", "872-50-4")):
        assert saft.published_kij(*pair) is not None and pcsaft_pairs.ln_gammas(*pair, 350.0) is pcsaft_pairs.ln_gammas(*pair[::-1], 350.0) is None


def test_dilute_solutes_no_fit_has_seen():
    """`data/dilute_pairs.csv`: one point of each of the 142 series of the NIST ThermoML archive (doi 10.18434/mds2-2422) for a pair
    without water that has a published k_ij and no table of its own; nearly all at infinite dilution, from gas chromatography."""
    errors = []
    with open(Path(__file__).parent / "data" / "dilute_pairs.csv", encoding="utf-8") as file:
        for row in csv.DictReader(file):
            cas, T = (row["solute_cas"], row["solvent_cas"]), float(row["temperature_K"])
            x = np.array([max(float(row["solute_mole_fraction"]), 1e-7)])
            at = pcsaft_pairs.temperature(*cas)
            groups = binary_model(*cas, True, at)[0]
            unifac = np.log(np.array([groups.to_T_xs(at, [float(v), float(1 - v)]).gammas() for v in pcsaft_pairs.X]).T.reshape(-1))
            found = []
            for wanted in (pcsaft_pairs.ln_gammas(*cas, at), unifac):
                fit = min((least_squares(lambda b: activity_estimates._nrtl(*b, 0.3, at) - wanted, start, x_scale=300.0)
                           for start in activity_estimates._STARTS), key=lambda f: f.cost)
                found.append(abs(activity_estimates._nrtl(*fit.x, 0.3, T, x)[0] - np.log(float(row["activity_coefficient"]))))
            errors.append(found)
    ours, unifac = np.median(errors, axis=0)
    assert len(errors) == 142
    assert ours < 0.23 and ours < 0.8 * unifac


@pytest.mark.parametrize("package", ["NRTL", "WILSON", "UNIQUAC", "PR", "SRK"])
def test_the_app_names_the_source(package):
    doc = {"components": [{"id": "c", "name": "Cyclohexane", "cas": CYCLOHEXANE}, {"id": "m", "name": "Chlorobenzene", "cas": CHLOROBENZENE}],
           "thermo": {"package": package}}
    assert {(r["source"], r["reference"]) for r in runtime.binary_parameters(doc)} == {("estimated", pcsaft_pairs.REFERENCE)}


# --- separations far outside the measurements -------------------------------------------------

ETHYLBENZENE, XYLENE = "100-41-4", "108-38-3"
FLASH_DRUM = json.loads((Path(__file__).resolve().parents[2] / "examples" / "flash-drum.opd.json").read_text(encoding="utf-8"))


def _flash(T, heavy=CHLOROBENZENE, package="UNIQUAC", feed=350.0, **thermo):
    """Half of ethylbenzene and another substance, flashed at T and a pressure between the two of an ideal mixture."""
    doc = copy.deepcopy(FLASH_DRUM)
    doc["components"] = [{"id": "e", "name": "Ethylbenzene", "cas": ETHYLBENZENE}, {"id": "m", "name": "other", "cas": heavy}]
    doc["thermo"] = {"package": package, **thermo}
    _, props = ChemicalConstantsPackage.from_IDs([ETHYLBENZENE, heavy])
    p1, p2 = (curve(T) for curve in props.VaporPressures)
    P = ((p1 + p2) / 2 + 2 / (1 / p1 + 1 / p2)) / 2
    doc["units"][1]["specs"] = {"temperature": {"value": T, "unit": "K"}, "pressure": {"value": P, "unit": "Pa"}}
    doc["streams"][0]["state"].update(temperature={"value": feed, "unit": "K"}, mole_fractions={"e": 0.5, "m": 0.5})
    return doc


def _range_notes(doc):
    result = ReferenceAdapter().simulate(doc)
    assert result.converged, result.issues
    return [i for i in result.issues if i.code == "fitted_range"]


def test_a_separation_far_from_the_measurements_is_reported():
    low, high = vle_data.activity("UNIQUAC", ETHYLBENZENE, CHLOROBENZENE).span
    assert (low, high) == (362.0, 409.0)
    (note,) = _range_notes(_flash(low - vle_data.FAR - 1))
    assert note.severity is Severity.WARNING
    assert (note.params["i"], note.params["j"], note.params["min"], note.params["max"]) == ("e", "m", low, high)
    assert {"S2", "S3"} <= set(note.params["streams"].split(", "))
    assert len(_range_notes(_flash(high + vle_data.FAR + 1))) == 1


def test_no_warning_near_the_measurements_or_for_a_cold_feed():
    low, high = vle_data.activity("UNIQUAC", ETHYLBENZENE, CHLOROBENZENE).span
    assert not _range_notes(_flash(low - vle_data.FAR + 1)) and not _range_notes(_flash(high + vle_data.FAR - 1))
    assert not _range_notes(_flash(385.0, feed=290.0))  # a liquid feed 72 K below them, but nothing separates there


def test_no_warning_for_own_values_or_equations_of_state():
    own = [{"i": i, "j": j, "name": "uniquac_b", "value": 10.0, "source": "user"} for i, j in (("e", "m"), ("m", "e"))]
    assert not _range_notes(_flash(300.0, binary_parameters=own))
    assert not _range_notes(_flash(300.0, package="PR"))


@pytest.mark.parametrize("package, model", [("NRTL", "NRTL"), ("WILSON", "Wilson")])
def test_the_other_two_models_say_it_too(package, model):
    fit = vle_data.activity(model, ETHYLBENZENE, XYLENE)
    assert fit is not None
    assert _range_notes(_flash(fit.span[0] - vle_data.FAR - 1, XYLENE, package))
    assert not _range_notes(_flash(sum(fit.span) / 2, XYLENE, package))
