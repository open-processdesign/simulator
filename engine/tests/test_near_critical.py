"""Density of saturated liquids near the critical point (T1300). References: CoolProp 8.1 (reference equations), mol/m³ → m³/mol."""

import pytest

pytest.importorskip("thermo")

from opd_engine.adapters.near_critical import molar_volume  # noqa: E402

# reduced temperature: molar volume of the saturated liquid
REFERENCE = {
    "water": [(595.33, 2.72290e-05), (614.74, 2.97568e-05), (627.68, 3.24427e-05)],
    "propane": [(340.30, 1.07283e-04), (351.40, 1.16269e-04), (358.79, 1.25577e-04)],
    "hexane": [(467.19, 1.92366e-04), (482.43, 2.09141e-04), (492.59, 2.26693e-04)],
    "benzene": [(517.06, 1.36032e-04), (533.92, 1.47619e-04), (545.16, 1.59834e-04)],
    "toluene": [(544.41, 1.65216e-04), (562.16, 1.79646e-04), (574.00, 1.94658e-04)],
    "ammonia": [(373.12, 3.72735e-05), (385.28, 4.07302e-05), (393.39, 4.43576e-05)],
    "CO2": [(279.80, 4.97304e-05), (288.92, 5.40365e-05), (295.00, 5.84842e-05)],
    "methanol": [(472.31, 5.81138e-05), (487.71, 6.33556e-05), (497.98, 6.92941e-05)],
    "ethanol": [(473.53, 8.31438e-05), (488.97, 9.00413e-05), (499.27, 9.77946e-05)],
    "acetone": [(467.45, 1.09541e-04), (482.70, 1.19059e-04), (492.86, 1.28732e-04)],
}


@pytest.mark.parametrize("name", REFERENCE)
def test_saturated_liquid_up_to_the_critical_point(name):
    from thermo import ChemicalConstantsPackage

    constants, properties = ChemicalConstantsPackage.from_IDs([name])
    Tc, Vc, correlation = constants.Tcs[0], constants.Vcs[0], properties.VolumeLiquids[0]
    for T, V in REFERENCE[name]:
        assert molar_volume(correlation, T, Tc, Vc) == pytest.approx(V, rel=0.012)
    assert molar_volume(correlation, 0.89 * Tc, Tc, Vc) == correlation.T_dependent_property(0.89 * Tc)
    steps = [molar_volume(correlation, 0.9 * Tc * (1 + s * 1e-7), Tc, Vc) for s in (-1, 1)]
    assert steps[0] == pytest.approx(steps[1], rel=1e-6)
    assert molar_volume(correlation, 0.99999 * Tc, Tc, Vc) == pytest.approx(Vc, rel=0.05)


def test_density_of_hot_water_in_a_stream():
    """IAPWS: 481.5 kg/m³ for the saturated liquid at 640 K; it was 21 % too heavy."""
    from test_val_equations import method

    P = method("NRTL", "ethanol", "water").props.VaporPressures[1](640.0)
    assert 0.018015 / method("NRTL", "ethanol", "water").liquid_volume([0.0, 1.0], 640.0, P) == pytest.approx(481.5, rel=0.02)
