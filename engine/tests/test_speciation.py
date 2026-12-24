"""Species, pH and charge of mixed solutions against standards that are not in the data of the model (T348)."""

import math
import random

import pytest

from opd_engine.adapters.pitzer import WATER, charge, equilibrate, log_k
from opd_engine.data.electrolytes import SPECIES
from opd_engine.electrolytes import SUBSTANCES, _amounts

#: Standard pH, OIML R 54 (1981), table 1; NIST's certificate of SRM 191d agrees within 0.002 from 10 to 35 °C with an uncertainty of 0.010.
CARBONATE = dict(zip(range(0, 55, 5), (10.317, 10.245, 10.179, 10.118, 10.062, 10.012, 9.966, 9.925, 9.889, 9.856, 9.828)))
LIME = dict(zip(range(0, 65, 5), (13.423, 13.207, 13.003, 12.810, 12.627, 12.454, 12.289, 12.133, 11.984, 11.841, 11.705, 11.574, 11.449)))  # saturated at 25 °C


def solve(salts, celsius, **more):
    return equilibrate(_amounts([(SUBSTANCES[f], m) for f, m in salts]), 1.0, celsius + 273.15, **more)


@pytest.mark.parametrize("celsius,pH", CARBONATE.items())
def test_carbonate_buffer(celsius, pH):
    assert solve([("NaHCO3", 0.025), ("Na2CO3", 0.025)], celsius, precipitate=False).pH == pytest.approx(pH, abs=0.025)


@pytest.mark.parametrize("celsius,pH", LIME.items())
def test_lime_water(celsius, pH):
    """The molality is that of the model's own saturation at 25 °C, as the standard is made."""
    dissolved = 0.1 - solve([("Ca(OH)2", 0.1)], 25.0).solids["Portlandite"]
    assert dissolved == pytest.approx(0.0203, rel=0.06)
    assert solve([("Ca(OH)2", dissolved)], celsius, precipitate=False).pH == pytest.approx(pH, abs=0.05)


def test_charge_mass_action_and_elements_of_random_mixtures():
    """Independent of the solver: the reactions are evaluated again from the molalities and activity coefficients it returns."""
    rnd = random.Random(5)
    salts = ["NaCl", "KCl", "MgCl2", "CaCl2", "Na2SO4", "NaHCO3", "Na2CO3", "HCl", "NaOH", "NH4Cl", "NH3", "CO2", "NaF"]
    for _ in range(25):
        mix = [(f, 10 ** rnd.uniform(-4, -0.3)) for f in rnd.sample(salts, 5)]
        s = solve(mix, rnd.uniform(0, 90), precipitate=False)
        m, ln_a = dict(zip(s.names, s.molality)), {}
        for name, value, gamma in zip(s.names, s.molality, s.ln_gamma):
            if value > 0:
                ln_a[name] = math.log(value) + gamma
        ln_a["H2O"] = s.ln_water
        size = sum(abs(charge(i)) * n for i, n in m.items())
        assert abs(sum(charge(i) * n for i, n in m.items())) < 1e-6 * size
        for name, (reaction, constant, *_) in SPECIES.items():
            if name in ln_a and all(i in ln_a for i in reaction):
                assert ln_a[name] - sum(n * ln_a[i] for i, n in reaction.items()) == pytest.approx(log_k(constant, s.T) * math.log(10), abs=1e-5), name
        fed = _amounts([(SUBSTANCES[f], n) for f, n in mix])
        for ion in ("Na+", "Cl-", "K+"):
            assert m.get(ion, 0) * s.water == pytest.approx(fed.get(ion, 0), rel=1e-6, abs=1e-12)
        carbon = sum(m.get(i, 0) for i in ("CO3-2", "HCO3-", "CO2", "MgCO3")) * s.water
        assert carbon == pytest.approx(fed.get("CO3-2", 0) + fed.get("HCO3-", 0) + fed.get("CO2", 0), rel=1e-6, abs=1e-9)
        assert s.water == pytest.approx(1.0, abs=0.05) and WATER == pytest.approx(55.508, rel=1e-4)
