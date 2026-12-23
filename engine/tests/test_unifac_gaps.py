"""Missing UNIFAC interactions and group assignments (T185)."""

import numpy as np
import pytest

pytest.importorskip("thermo")

from thermo.unifac import UNIFAC_group_assignment_DDBST  # noqa: E402

from opd_engine import runtime  # noqa: E402
from opd_engine.adapters import activity_estimates as estimates  # noqa: E402
from opd_engine.adapters import group_models  # noqa: E402
from opd_engine.adapters.reference import _Thermo  # noqa: E402
from opd_engine.data import unifac_groups  # noqa: E402
from opd_engine.models import Flowsheet  # noqa: E402

CAS = {"acrylonitrile": "107-13-1", "styrene": "100-42-5", "ethylbenzene": "100-41-4", "methanol": "67-56-1",
       "halothane": "151-67-7", "ethanol": "64-17-5", "water": "7732-18-5",
       "limonene": "5989-27-5", "epoxybutane": "106-88-7"}


def flasher(package, *names):
    return _Thermo(Flowsheet.model_validate({
        "format": "opd-flowsheet", "version": "0.1", "name": "t", "units": [], "streams": [], "thermo": {"package": package},
        "components": [{"id": n, "name": n, "cas": CAS[n]} for n in names]}))


@pytest.mark.parametrize(("package", "first", "second"), [
    ("UNIFAC_DORTMUND", "acrylonitrile", "styrene"), ("UNIFAC_DORTMUND", "acrylonitrile", "ethylbenzene"),
    ("UNIFAC_DORTMUND", "methanol", "halothane"), ("UNIFAC", "methanol", "halothane")])
def test_pairs_with_a_gap_follow_the_measured_table(package, first, second):
    # ChemSep's NRTL parameters are fitted to measurements. An ideal solution is 0.3 to 0.7 off.
    cas, T = (CAS[first], CAS[second]), 333.15
    b, alpha = estimates._table("NRTL", cas, "bij"), estimates._table("NRTL", cas, "alphaij")
    measured = estimates._nrtl(*b, alpha[0], T)
    th = flasher(package, first, second)
    gammas = [th.flasher.liquid.to(T=T, P=1e5, zs=[float(x), float(1 - x)]).gammas() for x in estimates._X]
    error = np.sqrt(np.mean((np.log(np.array(gammas)).T.reshape(-1) - measured) ** 2))
    assert error < 0.2 and error < 0.5 * np.sqrt(np.mean(measured ** 2))
    assert [i.code for i in th.issues] == ["unifac_completed"]


def test_published_interactions_stay_in_use_without_a_gap():
    th = flasher("UNIFAC_DORTMUND", "ethanol", "water")
    assert not th.issues
    published = group_models.model([group_models.groups(CAS[n], True) for n in ("ethanol", "water")], True, 350.0, False)
    assert th.flasher.liquid.to(T=350.0, P=1e5, zs=[0.3, 0.7]).gammas() == pytest.approx(published.to_T_xs(350.0, [0.3, 0.7]).gammas())


def test_the_completed_tables_have_no_gap():
    for dortmund, table in ((False, group_models.unifac_data.UF2IP), (True, group_models.unifac_data.DOUF2IP)):
        mains = {g.main_group_id for g in group_models.subgroups(dortmund).values()}
        assert all(b in table[a] for a in mains for b in mains if a != b)


def test_groups_by_structure_only_fill_what_ddbst_lacks():
    # Limonene: CH2=C, CH=C, 2 CH3, 3 CH2, 1 CH.
    assert sorted(group_models.groups(CAS["limonene"], False).values()) == [1, 1, 1, 2, 3]
    assert not group_models.groups(CAS["epoxybutane"], False)  # a strained ring is no ether group
    for table, name in ((unifac_groups.UNIFAC, "UNIFAC"), (unifac_groups.DORTMUND, "MODIFIED_UNIFAC")):
        assert not any(UNIFAC_group_assignment_DDBST(cas, name) for cas in table)


def test_nrtl_estimate_uses_the_completed_table_last():
    rows = runtime.binary_parameters({"thermo": {"package": "WILSON"}, "components": [
        {"id": n, "name": n, "cas": CAS[n]} for n in ("limonene", "acrylonitrile")]})
    assert {(r["source"], r["reference"]) for r in rows} <= {("estimated", "Dortmund UNIFAC 2.0"), ("estimated", "UNIFAC"), ("estimated", "UNIFAC 2.0")}
