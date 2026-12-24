import json
import math

import pytest

from opd_engine.runtime import hoc_json
from opd_engine.adapters.hoc import second_virial, vapor


def pair(i, j, eta):
    return dict(i=i, j=j, epsilon_over_k=300, sigma=3e-10, shape=0,
                reduced_dipole=.1, association=eta)


def test_hand_calculation():
    terms = second_virial(300, 300, 3e-10, 0, .1, 0)
    scale = 2*math.pi/3 * 6.02214076e23 * (3e-10)**3
    assert terms["free"]/scale == pytest.approx(-.365)
    assert terms["bound"]/scale == pytest.approx(-.305*math.exp(1.992))
    assert terms["chemical"] == 0


def test_mixture():
    pairs = [pair(0,0,0), pair(0,1,1), pair(1,1,1.5)]
    y = [.3,.7]
    r = json.loads(hoc_json(json.dumps(dict(temperature=400, pressure=1e5, fractions=y, pairs=pairs))))
    assert r["pairs"][1]["chemical"] < 0
    assert sum(a*b for a,b in zip(y,r["ln_phi"])) == pytest.approx(r["Z"]-1)
    assert vapor(400, 0, y, pairs)["ln_phi"] == [0,0]
    with pytest.raises(ValueError):
        vapor(400, 1e5, y, pairs[1:])
    with pytest.raises(ValueError):
        vapor(400, 1e5, y, pairs + pairs[:1])
