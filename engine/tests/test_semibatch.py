"""Batch reactor with feeds, withdrawal, jacket and coil (T404-T406)."""

import math

import pytest

pytest.importorskip("thermo")

import test_batch
from test_batch import column, document, ok, thermo

from opd_engine.runtime import batch

test_batch.CAS.update(po="75-56-9", pg="57-55-6", methanol="67-56-1")
LIQUID = {"type": "reactor", "pressure": 3e5, "phase": "liquid", "temperature": 300.0}
NONE = [{"stoichiometry": {"nbutane": -1, "ibutane": 1}, "k0": 1e-30, "orders": {"nbutane": 1}}]
BUT = document("IDEAL", "nbutane", "ibutane")


def value(r, name):
    return r["values"][name]["value"]


def test_first_order_with_a_feed():
    """dn_A/dt = F − k n_A for any volume: n_A = F/k + (n0 − F/k) e^(−kt), then plain decay after the feed ends."""
    law = {"stoichiometry": {"nbutane": -1, "ibutane": 1}, "k0": 0.01, "orders": {"nbutane": 1}}
    r = ok(batch(BUT, {**LIQUID, "charge": {"nbutane": 100.0, "ibutane": 50.0}, "time": 400.0, "reactions": [law], "feeds": [{"flows": {"nbutane": 2.0}, "temperature": 300.0, "end": 200.0}]}))
    middle = 200 + (100 - 200) * math.exp(-2)
    t = column(r, "time")
    assert column(r, "n_nbutane")[t.index(200.0)] == pytest.approx(middle, rel=1e-6)
    assert column(r, "n_nbutane")[-1] == pytest.approx(middle * math.exp(-2), rel=1e-6)
    assert value(r, "conversion_nbutane") == pytest.approx(1 - middle * math.exp(-2) / 500, rel=1e-6)
    assert abs(value(r, "mass_error")) < 1e-9 and value(r, "mass_in") == pytest.approx(550 * 0.0581222, rel=1e-4)
    th = thermo("IDEAL", "nbutane", "ibutane")
    x = [column(r, f"n_{n}")[-1] / 550 for n in ("nbutane", "ibutane")]
    assert column(r, "volume")[-1] == pytest.approx(550 * th.flasher.liquid.to(T=300.0, P=3e5, zs=x).V(), rel=1e-9)


def test_wash_out_and_emptying():
    """Without reaction a content that is replaced at constant volume dilutes as e^(−qt/V); a withdrawal alone empties the vessel."""
    th = thermo("IDEAL", "nbutane", "ibutane")
    v = {n: th.flasher.liquid.to(T=300.0, P=3e5, zs=z).V() for n, z in (("nbutane", [1.0, 0.0]), ("ibutane", [0.0, 1.0]))}
    rate = 1e-4
    r = ok(batch(BUT, {**LIQUID, "charge": {"nbutane": 100.0}, "time": 100.0, "reactions": NONE, "feeds": [{"flows": {"ibutane": rate / v["ibutane"]}, "temperature": 300.0}], "withdrawal": {"rate": rate}}))
    V = 100 * v["nbutane"]
    assert column(r, "volume") == pytest.approx([V] * len(column(r, "volume")), rel=1e-3)
    assert column(r, "n_nbutane")[-1] == pytest.approx(100 * math.exp(-rate * 100 / V), rel=1e-3)
    empty = batch(BUT, {**LIQUID, "charge": {"nbutane": 100.0}, "time": 1000.0, "reactions": NONE, "withdrawal": {"rate": rate}})
    assert empty["issues"][0]["code"] == "semibatch_empty"


JACKET = {"coefficient": 400.0, "area": 2.0, "inlet_temperature": 280.0, "flow": 0.5, "heat_capacity": 4180.0}


@pytest.mark.parametrize("kind", ["jacket", "coil"])
def test_cooling_without_reaction(kind):
    """∫ n Cp dT / Q(T) = t, with Q of the effectiveness of a mixed jacket or a coil."""
    r = ok(batch(BUT, {**LIQUID, "charge": {"nbutane": 500.0}, "time": 600.0, "energy": "duty", "reactions": NONE, "jacket": {**JACKET, "kind": kind}}))
    wc, UA = 0.5 * 4180.0, 800.0
    share = wc * (1 - math.exp(-UA / wc)) if kind == "coil" else wc * UA / (wc + UA)
    th = thermo("IDEAL", "nbutane", "ibutane")
    H = lambda T: th.flasher.liquid.to(T=T, P=3e5, zs=[1.0, 0.0]).H()
    T = column(r, "temperature")
    from scipy.integrate import quad

    needed = quad(lambda x: 500 * (H(x + 0.01) - H(x - 0.01)) / 0.02 / (share * (x - 280.0)), T[-1], 300.0)[0]
    assert needed == pytest.approx(600.0, rel=1e-4)
    assert column(r, "heat")[-1] == pytest.approx(500 * (H(T[-1]) - H(300.0)), rel=1e-6)
    out = column(r, "coolant")[-1]
    assert wc * (out - 280.0) == pytest.approx(-column(r, "duty")[-1], rel=1e-9)


def test_coolant_held_in_the_jacket_delays_the_cooling():
    ask = {**LIQUID, "charge": {"nbutane": 500.0}, "time": 600.0, "energy": "duty", "reactions": NONE}
    quick, slow = (ok(batch(BUT, {**ask, "jacket": {**JACKET, "mass": m, **({"start_temperature": 300.0} if m else {})}})) for m in (0.0, 200.0))
    assert column(slow, "coolant")[0] == 300.0 and column(slow, "temperature")[10] > column(quick, "temperature")[10] + 0.5
    # over the whole run: heat of the contents = heat to the coolant that left and the coolant held
    t, T = column(slow, "time"), column(slow, "coolant")
    left = sum(0.5 * 4180.0 * ((a + b) / 2 - 280.0) * (v - u) for u, v, a, b in zip(t, t[1:], T, T[1:]))
    assert -column(slow, "heat")[-1] == pytest.approx(left + 200 * 4180.0 * (T[-1] - 300.0), rel=2e-3)
    metal = ok(batch(BUT, {**ask, "jacket": JACKET, "wall_heat_capacity": 1e5}))
    assert column(metal, "temperature")[-1] > column(quick, "temperature")[-1] + 1


def test_published_start_up_of_a_cooled_reactor():
    """Propylene glycol from propylene oxide in methanol and water (Fogler's CSTR as in the COMSOL model library), fed and drained at the same rate.

    The reference settles at 337 K with 472 mol/m³ of oxide; it takes −84.67 kJ/mol for the reaction. The formation enthalpies of the liquids in
    the CRC Handbook give −91.9 kJ/mol, and so does the engine since T1260 (before, the glycol evaporated with 62 instead of 71 kJ/mol, which
    met the reference by chance). The end is therefore compared with a steady balance written here, with that heat of reaction."""
    from chemicals import Hfl

    v = 3.47e-3
    r = ok(batch(document("IDEAL", "po", "water", "pg", "methanol"), {
        "type": "reactor", "charge": {"water": 55273 * 1.89}, "temperature": 297.0, "pressure": 3e5, "time": 4 * 3600.0, "phase": "liquid", "energy": "duty",
        "reactions": [{"stoichiometry": {"po": -1, "water": -1, "pg": 1}, "k0": 4.71e9, "Ea": 75358.0, "orders": {"po": 1}}],
        "feeds": [{"flows": {"po": 2903 * v, "water": 36291 * v, "methanol": 3629 * v}, "temperature": 297.0}], "withdrawal": {"rate": v},
        "jacket": {"kind": "coil", "coefficient": 8441.0, "area": 1.0, "inlet_temperature": 289.0, "flow": 126 * 0.018015, "heat_capacity": 75.4 / 0.018015}}))
    heat = -(Hfl("57-55-6") - Hfl("75-56-9") - Hfl("7732-18-5"))
    assert heat == pytest.approx(91.9e3, abs=100)
    # flows times heat capacities of the liquids as in Fogler's example, J/(mol K); coil as the engine has it
    carried, coolant = v * (2903 * 146.5 + 36291 * 75.4 + 3629 * 81.6), 126 * 75.4
    cooled = coolant * (1 - math.exp(-8441.0 / coolant))

    def oxide(T):
        return 2903 / (1 + 4.71e9 * math.exp(-75358.0 / (8.314462618 * T)) * 1.89 / v)

    low, high = 325.0, 360.0  # the only steady state between them is stable
    for _ in range(50):
        T = 0.5 * (low + high)
        low, high = (T, high) if v * (2903 - oxide(T)) * heat > carried * (T - 297.0) + cooled * (T - 289.0) else (low, T)
    assert column(r, "temperature")[-1] == pytest.approx(T, abs=1.0) and value(r, "highest_temperature") > 345
    assert column(r, "n_po")[-1] / column(r, "volume")[-1] == pytest.approx(oxide(column(r, "temperature")[-1]), rel=0.03)
    assert abs(value(r, "mass_error")) < 1e-9


def test_controlled_exotherm_and_overflow():
    law = {"stoichiometry": {"nbutane": -1, "ibutane": 1}, "k0": 0.002, "orders": {"nbutane": 1}}
    ask = {**LIQUID, "charge": {"ibutane": 200.0}, "time": 3000.0, "energy": "duty", "reactions": [law], "feeds": [{"flows": {"nbutane": 0.2}, "temperature": 290.0, "end": 1500.0}], "vessel_volume": 0.04}
    rule = {"setpoint": 300.0, "gain": 40.0, "integral_time": 100.0, "lowest": 275.0, "highest": 330.0}
    held = ok(batch(BUT, {**ask, "jacket": {**JACKET, "diameter": 0.4, "area": None, "control": rule}}))
    free = ok(batch(BUT, ask))
    assert max(abs(T - 300.0) for T in column(held, "temperature")) < 0.5 < max(abs(T - 300.0) for T in column(free, "temperature"))
    assert column(held, "temperature")[-1] == pytest.approx(300.0, abs=0.02)
    assert min(column(held, "coolant_inlet")) >= 275.0
    assert [i["code"] for i in held["issues"]] == ["semibatch_overflow"]


def test_gas_fed_into_a_closed_vessel_warms():
    """Filling at constant volume: the energy brought in is an enthalpy, that of the contents an internal energy."""
    r = ok(batch(BUT, {"type": "reactor", "phase": "gas", "charge": {"nbutane": 1.0}, "temperature": 400.0, "pressure": 1e5, "time": 100.0, "energy": "duty", "reactions": NONE, "feeds": [{"flows": {"nbutane": 0.05}, "temperature": 400.0}]}))
    th = thermo("IDEAL", "nbutane", "ibutane")
    U = lambda T: th.flasher.gas.to(T=T, P=1e5, zs=[1.0, 0.0]).H() - 8.314462618 * T
    T = column(r, "temperature")[-1]
    assert 6 * U(T) == pytest.approx(U(400.0) + 5 * (U(400.0) + 8.314462618 * 400.0), abs=0.5)
    assert column(r, "pressure")[-1] == pytest.approx(1e5 * 6 * T / 400.0, rel=1e-6)


@pytest.mark.parametrize(("change", "code"), [
    ({"feeds": [{"flows": {"argon": 1.0}, "temperature": 300.0}]}, "semibatch_feed"), ({"feeds": [{"flows": {}, "temperature": 300.0}]}, "semibatch_feed"),
    ({"withdrawal": {"rate": 1e-5, "start": 50.0, "end": 20.0}}, "out_of_range"), ({"jacket": JACKET, "energy": "isothermal"}, "semibatch_isothermal_jacket"),
    ({"jacket": {**JACKET, "kind": "x"}}, "invalid_option")])
def test_input_problems(change, code):
    r = batch(BUT, {**LIQUID, "charge": {"nbutane": 100.0}, "time": 100.0, "energy": "duty", "reactions": NONE, **change})
    assert not r["ok"] and r["issues"][0]["code"] == code
