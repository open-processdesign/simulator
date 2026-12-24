"""Mixtures and limits of the transport properties, and the measured diffusion and solubility records (T622 to T626).

The mixing rules are typed again here from their equations; pure values come from the correlations in use, which `test_transport.py` compares with
reference equations. Diffusion: Wasik and McCulloh, J. Res. NBS 73A (1969) 207, table 1 and text. Solubility: ideal solubility from the heat of fusion.
"""

import math

import pytest

pytest.importorskip("thermo")

from test_transport import CAS, thermo_of

from opd_engine.adapters import transport
from opd_engine.adapters.reference import stream_properties
from opd_engine.diffusion_data import diffusion_data
from opd_engine.solubility_data import solubility_data


CAS.update({"SO2": "7446-09-5", "DME": "115-10-6"})


def weights(th, zs):
    m = [z * M for z, M in zip(zs, th.constants.MWs)]
    return [x / sum(m) for x in m]


# ------------------------------------------------------------------ density and viscosity (T622)


def test_thin_gas_mixture_is_ideal():
    """At 1 kPa: ρ = P M/(R T) and a viscosity without any effect of the pressure."""
    th = thermo_of("PR", "methane", "CO2", "propane")
    zs, T, P = [0.5, 0.3, 0.2], 320.0, 1e3
    state = th.flash(zs, T=T, P=P)
    state.F = 1.0
    s = stream_properties(th, state)
    M = sum(z * m for z, m in zip(zs, th.constants.MWs)) / 1e3
    assert s["density"]["value"] == pytest.approx(P * M / (8.314462618 * T), rel=1e-4)
    assert s["viscosity"]["value"] == pytest.approx(th.props.ViscosityGasMixture.mixture_property(T, 1.0, zs, weights(th, zs)), rel=1e-4)


# Nitrogen and carbon dioxide at 292.15 K: mole fraction of CO₂, measured viscosity and the one of Brokaw's equation, µP; NASA TN D-4496, table I
NITROGEN_CO2 = [(1.0, 146.65, 146.65), (.8131, 152.70, 151.29), (.6882, 156.70, 154.56), (.5057, 162.35, 159.62), (.3101, 168.08, 165.42), (.1607, 172.02, 170.14),
                (.0738, 174.07, 173.01), (0.0, 175.52, 175.52)]


@pytest.mark.parametrize(("x", "measured", "printed"), NITROGEN_CO2)
def test_viscosity_of_nitrogen_and_carbon_dioxide(x, measured, printed):
    """T1324: 3 % against the measurement, and the printed result of the equation within the 0.7 % by which our pure values differ. Before, 4 % high in the middle."""
    th = thermo_of("PR", "nitrogen", "CO2")
    zs = [1 - x, x]
    found = th.props.ViscosityGasMixture.mixture_property(292.15, 1e3, zs, weights(th, zs)) * 1e7
    pure = [th.props.ViscosityGasMixture.mixture_property(292.15, 1e3, z, z) * 1e7 for z in ([1.0, 0.0], [0.0, 1.0])]
    assert found == pytest.approx(measured, rel=0.03)
    assert found == pytest.approx(printed * ((1 - x) * pure[0] / 175.52 + x * pure[1] / 146.65), rel=2e-3)


# Mole fraction of nitrogen in oxygen, µPa s at 300 K: J. Phys. Chem. Ref. Data, doi 10.1063/1.555748, table 3
@pytest.mark.parametrize(("x", "mu"), [(0.0, 20.76), (0.2, 20.23), (0.4, 19.67), (0.6, 19.09), (0.8, 18.50), (1.0, 17.90)])
def test_viscosity_of_nitrogen_and_oxygen(x, mu):
    th = thermo_of("PR", "nitrogen", "oxygen")
    assert th.props.ViscosityGasMixture.mixture_property(300.0, 1e3, [x, 1 - x], [x, 1 - x]) * 1e6 == pytest.approx(mu, rel=0.01)


def test_polar_gases_get_their_polar_parameters():
    """δ of ammonia near 0.7, of water near 0.95, none for nitrogen; the correction is a few per cent and symmetric."""
    th = thermo_of("PR", "ammonia", "water", "nitrogen")
    model = th.props.ViscosityGasMixture
    assert [model._polarity(i)[0] for i in range(3)] == pytest.approx([0.7, 0.95, 0.0], abs=0.05)
    other = thermo_of("PR", "nitrogen", "SO2", "DME")  # 0.42 and 0.19 in the DIPPR manual (worked example of `chemicals`)
    assert [other.props.ViscosityGasMixture._polarity(i)[0] for i in (1, 2)] == pytest.approx([0.42, 0.19], abs=0.04)
    zs = [0.5, 0.0, 0.5]
    mu = [p.T_dependent_property(400.0) for p in th.props.ViscosityGases]
    from chemicals.viscosity import Wilke

    assert model.mixture_property(400.0, 1e3, zs, zs) == pytest.approx(Wilke([0.5, 0.5], [mu[0], mu[2]], [17.03, 28.01]), rel=0.06)


def test_viscosity_of_a_thin_gas_mixture_follows_wilke():
    """Wilke's equation, a rule other than the one in use, agrees within 3 % for gases of similar size."""
    th = thermo_of("PR", "nitrogen", "oxygen", "CO2")
    zs, T = [0.5, 0.2, 0.3], 350.0
    mu, M = [p.T_dependent_property(T) for p in th.props.ViscosityGases], th.constants.MWs

    def phi(i, j):
        return (1 + math.sqrt(mu[i] / mu[j]) * (M[j] / M[i]) ** 0.25) ** 2 / math.sqrt(8 * (1 + M[i] / M[j]))

    wilke = sum(z * mu[i] / sum(zs[j] * phi(i, j) for j in range(3)) for i, z in enumerate(zs))
    assert th.props.ViscosityGasMixture.mixture_property(T, 1e3, zs, weights(th, zs)) == pytest.approx(wilke, rel=0.03)


def test_liquid_mixture_under_pressure():
    """Toluene and heptane: denser and more viscous at 500 bar, between the pure liquids, ln μ linear in the mole fractions but for the term
    fitted to the pair (D432), which takes 5 % off."""
    th = thermo_of("PR", "toluene", "n-heptane")
    mu = th.props.ViscosityLiquidMixture
    for P in (1e5, 5e7):
        ends = [mu.mixture_property(300.0, P, z, z) for z in ([1.0, 0.0], [0.0, 1.0])]
        assert mu.base.mixture_property(300.0, P, [0.25, 0.75], [0.25, 0.75]) == pytest.approx(ends[0] ** 0.25 * ends[1] ** 0.75, rel=1e-9)
        assert 0.93 < mu.mixture_property(300.0, P, [0.25, 0.75], weights(th, [0.25, 0.75])) / (ends[0] ** 0.25 * ends[1] ** 0.75) < 0.97
    zs = [0.5, 0.5]
    assert mu.mixture_property(300.0, 5e7, zs, zs) > 1.3 * mu.mixture_property(300.0, 1e5, zs, zs)
    low, high = th.liquid_volume(zs, 300.0, 1e5), th.liquid_volume(zs, 300.0, 5e7)
    assert 0.92 < high / low < 0.97  # the two pure liquids: 0.963 and 0.946 (reference equations of test_transport)


def test_order_of_the_components_does_not_matter():
    a, b = thermo_of("PR", "methane", "CO2", "propane"), thermo_of("PR", "propane", "CO2", "methane")
    zs = [0.5, 0.3, 0.2]
    for name, T, P in (("ViscosityGasMixture", 350.0, 5e6), ("ThermalConductivityGasMixture", 350.0, 5e6)):
        x, y = (getattr(th.props, name).mixture_property(T, P, z, weights(th, z)) for th, z in ((a, zs), (b, zs[::-1])))
        assert x == pytest.approx(y, rel=1e-9)


# ------------------------------------------------------------------ thermal conductivity (T623)


def test_conductivity_of_a_thin_gas_mixture_follows_wassiljewa():
    """Wassiljewa's equation with the factors of Mason and Saxena, a rule other than the one in use: 5 % for nitrogen, CO₂ and methane."""
    th = thermo_of("PR", "nitrogen", "CO2", "methane")
    zs, T = [0.4, 0.3, 0.3], 350.0
    k, mu = ([p.T_dependent_property(T) for p in row] for row in (th.props.ThermalConductivityGases, th.props.ViscosityGases))
    M = th.constants.MWs

    def factor(i, j):
        return (1 + math.sqrt(mu[i] / mu[j]) * (M[j] / M[i]) ** 0.25) ** 2 / math.sqrt(8 * (1 + M[i] / M[j]))

    expected = sum(z * k[i] / sum(zs[j] * factor(i, j) for j in range(3)) for i, z in enumerate(zs))
    assert th.props.ThermalConductivityGasMixture.mixture_property(T, 1e3, zs, weights(th, zs)) == pytest.approx(expected, rel=0.05)


def test_filippov_and_vredeveld_by_hand():
    """Two liquids: w₁k₁ + w₂k₂ − 0.72 w₁w₂|k₂ − k₁|. Three: (Σ w/k²)^(−½). Both lie below the average by mass."""
    pair = thermo_of("NRTL", "ethanol", "water")
    k1, k2 = (p.T_dependent_property(300.0) for p in pair.props.ThermalConductivityLiquids)
    model = pair.props.ThermalConductivityLiquidMixture
    for w in (0.2, 0.5, 0.8):
        x = w / 46.069 / (w / 46.069 + (1 - w) / 18.015)
        assert model.mixture_property(300.0, 1e5, [x, 1 - x], [w, 1 - w]) == pytest.approx(w * k1 + (1 - w) * k2 - 0.72 * w * (1 - w) * (k2 - k1), rel=1e-3)
    three = thermo_of("PR", "toluene", "n-heptane", "benzene")
    ks = [p.T_dependent_property(300.0) for p in three.props.ThermalConductivityLiquids]
    ws = [0.5, 0.3, 0.2]
    found = three.props.ThermalConductivityLiquidMixture.mixture_property(300.0, 1e5, [0.4, 0.4, 0.2], ws)
    assert found == pytest.approx(sum(w / k**2 for w, k in zip(ws, ks)) ** -0.5, rel=2e-3)
    assert min(ks) < found < sum(w * k for w, k in zip(ws, ks))


def test_pressure_raises_the_conductivity_of_gas_and_liquid():
    gas, liquid = thermo_of("PR", "methane", "CO2"), thermo_of("PR", "toluene", "n-heptane")
    zs = [0.6, 0.4]
    a = [gas.props.ThermalConductivityGasMixture.mixture_property(350.0, P, zs, weights(gas, zs)) for P in (1e3, 1e5, 5e6, 1.5e7)]
    b = [liquid.props.ThermalConductivityLiquidMixture.mixture_property(300.0, P, zs, weights(liquid, zs)) for P in (1e5, 1e7, 5e7)]
    assert a == sorted(a) and b == sorted(b)
    assert a[1] == pytest.approx(a[0], rel=5e-3) and 1.05 < b[2] / b[0] < 1.2


def test_a_liquid_above_the_critical_temperature_of_one_component_has_no_jump():
    """Dissolved ethane: just below and above its critical temperature the effect of pressure on its own value goes to zero."""
    th = thermo_of("PR", "ethane", "decane")
    Tc = th.constants.Tcs[0]
    model = th.props.ThermalConductivityLiquidMixture
    assert model._pressure(0, Tc + 1, 1e7) == 1.0
    assert th.props.ThermalConductivityLiquidMixture._pressure(1, Tc + 1, 1e7) > 1.0


# ------------------------------------------------------------------ surface tension (T624)


def test_hydrocarbons_follow_winterfeld_scriven_and_davis():
    """σ^½ averaged with the volumes of the pure liquids: (Σ x V √σ / Σ x V)². The terms fitted to the pairs (D432) change it by up to 3 %."""
    th = thermo_of("PR", "benzene", "toluene", "n-heptane")
    for zs in ([0.5, 0.5, 0.0], [0.2, 0.3, 0.5]):
        s, V = ([p.T_dependent_property(300.0) for p in row] for row in (th.props.SurfaceTensions, th.props.VolumeLiquids))
        expected = (sum(z * v * math.sqrt(a) for z, v, a in zip(zs, V, s)) / sum(z * v for z, v in zip(zs, V))) ** 2
        model = th.props.SurfaceTensionMixture
        assert model.base.mixture_property(300.0, 1e5, zs, weights(th, zs)) == pytest.approx(expected, rel=2e-3)
        assert model.mixture_property(300.0, 1e5, zs, weights(th, zs)) == pytest.approx(expected, rel=0.03)


def test_surface_tension_falls_with_temperature():
    for package, names, zs in (("PR", ("benzene", "toluene"), [0.5, 0.5]), ("NRTL", ("ethanol", "water"), [0.2, 0.8])):
        th = thermo_of(package, *names)
        values = [th.props.SurfaceTensionMixture.mixture_property(T, 1e5, zs, weights(th, zs)) for T in (290.0, 310.0, 330.0, 350.0)]
        assert values == sorted(values, reverse=True) and values[-1] > 0


def test_tamura_solves_its_equation():
    """ψ from the result put back into the printed equation (Kleinheins et al., eqs. 14 and 15)."""
    T, xw, sw, so, Vw, Vo, q = 298.15, 0.9, 0.0720, 0.0218, 18.07e-6, 58.7e-6, 2
    sigma = transport.tamura(T, xw, sw, so, Vw, Vo, q)
    psi = (sigma**0.25 - so**0.25) / (sw**0.25 - so**0.25)
    w, o = xw * Vw * 1e6, (1 - xw) * Vo * 1e6
    right = math.log10(w**q / o * (w + o) ** (1 - q)) + 0.441 * q / T * (so * 1e3 * (Vo * 1e6) ** (2 / 3) / q - sw * 1e3 * (Vw * 1e6) ** (2 / 3))
    assert math.log10(psi**q / (1 - psi)) == pytest.approx(right, abs=1e-6)


def test_glycol_in_water_follows_its_measurements():
    """Two OH groups: Tamura's equation has no q for it, so the rule of the hydrocarbons is used, with a term fitted to the pair (D432)."""
    th = thermo_of("NRTL", "glycol", "water")
    model = th.props.SurfaceTensionMixture
    zs = [0.3, 0.7]
    assert 0.94 < model.mixture_property(300.0, 1e5, zs, weights(th, zs)) / model.base.mixture_property(300.0, 1e5, zs, weights(th, zs)) < 0.97


# ------------------------------------------------------------------ diffusion records (T625)

HELIUM = "7440-59-7"
# Typed from table 1: K, cm²/s at 1 atm, 90 % limits
TABLE = {"7440-37-1": [(77.2, .0710, .0009), (298, .7335, .004), (334, .8890, .006), (357, .9917, .006)],
         "7727-37-9": [(77.2, .0725, .001), (321, .8171, .005), (348, .9251, .007), (370, 1.030, .006)],
         "7439-90-9": [(298, .6491, .004), (322, .7372, .004), (341, .813, .005), (366, .904, .006)],
         "7782-44-7": [(298, .7361, .005), (320, .8472, .006)]}
# Powers of the temperature that the authors fitted above room temperature, and the 25 °C values in their text
POWER = {"7440-37-1": (1.72, 0.03), "7439-90-9": (1.71, 0.06), "7727-37-9": (1.69, 0.06)}


@pytest.mark.parametrize("cas", TABLE)
def test_records_are_those_of_the_table(cas):
    rows = diffusion_data({"a": cas, "b": HELIUM, "solvent": HELIUM})["records"]
    assert [(r["temperature"], r["published"]["value"], r["uncertainty"]["value"]) for r in rows] == TABLE[cas]
    assert all(r["coefficient_m2_s"] == pytest.approx(r["published"]["value"] / 1e4) and r["uncertainty"]["confidence_level"] == 0.9 for r in rows)


@pytest.mark.parametrize("cas", POWER)
def test_records_rise_with_the_power_the_authors_give(cas):
    rows = [r for r in diffusion_data({"a": cas, "b": HELIUM})["records"] if r["temperature"] > 200]
    first, last = rows[0], rows[-1]
    power = math.log(last["coefficient_m2_s"] / first["coefficient_m2_s"]) / math.log(last["temperature"] / first["temperature"])
    m, spread = POWER[cas]
    assert power == pytest.approx(m, abs=spread + 0.05)


def test_records_agree_with_another_laboratory():
    """Walker and Westenberg at 25 °C, quoted in the paper: 0.725 cm²/s for argon and helium. The record at 298 K is 1.2 % higher."""
    row = diffusion_data({"a": "7440-37-1", "b": HELIUM, "temperature": 298})["records"][0]
    assert row["published"]["value"] == pytest.approx(0.725, rel=0.015)


@pytest.mark.parametrize("cas", TABLE)
def test_equations_against_the_records(cas):
    """Room temperature and above: Fuller and Chapman–Enskog within 8 % (Fuller for krypton 9 %). At 77 K Fuller is outside its range and the record says by how much."""
    for r in diffusion_data({"a": cas, "b": HELIUM})["records"]:
        for name, c in r["comparisons"].items():
            assert c["relative_deviation"] == pytest.approx(c["coefficient_m2_s"] / r["coefficient_m2_s"] - 1)
            if r["temperature"] > 200:
                assert abs(c["relative_deviation"]) < (0.09 if (cas, name) == ("7439-90-9", "gas_fuller") else 0.08), (name, r["temperature"])


def test_a_pair_without_measurements_names_those_that_have_them():
    r = diffusion_data({"a": "74-82-8", "b": HELIUM})
    assert not r["ok"] and all(sorted((cas, HELIUM)) in r["available"]["pair"] for cas in TABLE)


# ------------------------------------------------------------------ solubility records (T626)


def points(solvent, **more):
    return solubility_data({"solvent": solvent, **more})["records"][0]["points"]


def test_naphthalene_in_benzene_is_nearly_ideal():
    """ln x = −ΔHfus/R (1/T − 1/Tm), with the heat of fusion and melting point of the property data: within 5 %; and the slope gives the heat back."""
    from opd_engine.adapters.correlations import property_data
    from opd_engine.models import Component

    c, _ = property_data([Component(id="n", name="naphthalene", cas="91-20-3")])
    rows = points("71-43-2")
    for p in rows:
        assert p["mole_fraction"] == pytest.approx(math.exp(-c.Hfus_Tms[0] / 8.314462618 * (1 / p["temperature"] - 1 / c.Tms[0])), rel=0.05)
    a, b = rows[0], rows[-1]
    heat = 8.314462618 * math.log(b["mole_fraction"] / a["mole_fraction"]) / (1 / a["temperature"] - 1 / b["temperature"])
    assert heat == pytest.approx(c.Hfus_Tms[0], rel=0.05)


def test_worse_solvents_dissolve_less_and_take_more_heat():
    """Benzene, cyclohexane, hexane, ethanol: the solubility falls and its rise with temperature is steeper than ideal."""
    at = [points(s, temperature=299.0)[0]["mole_fraction"] for s in ("71-43-2", "110-82-7", "110-54-3", "64-17-5")]
    assert at == sorted(at, reverse=True)
    slope = [math.log(points(s, temperature=313.0)[0]["mole_fraction"] / points(s, temperature=298.0)[0]["mole_fraction"]) for s in ("71-43-2", "110-82-7", "110-54-3")]
    assert slope[0] < min(slope[1:])


@pytest.mark.parametrize("solvent", ["71-43-2", "110-82-7", "110-54-3"])
def test_ends_of_a_regression_are_included_and_nothing_beyond(solvent):
    for T, inside in ((298.0, True), (313.0, True), (297.99, False), (313.01, False)):
        r = solubility_data({"solvent": solvent, "temperature": T})
        assert r["ok"] and bool(r["records"]) == inside and bool(r["issues"]) != inside


def test_records_tell_measured_values_from_regressions():
    """The four liquids of the IUPAC volume; the others are fits to the archive of ThermoML (T378)."""
    records = [r for r in solubility_data({})["records"] if r["kind"] != "fitted"]
    kinds = {r["solvent"]["name"]: (r["kind"], r["source"]["year"], r["temperature_range"]) for r in records}
    assert len(kinds) == 4 and kinds["ethanol"] == ("measured", 1930, [288.9, 320.2])
    assert {k for n, (k, *_) in kinds.items() if n != "ethanol"} == {"regression"}
    assert all(r["source"]["url"].startswith("https://srdata.nist.gov/solubility/") and r["source"]["licence"] for r in records)
