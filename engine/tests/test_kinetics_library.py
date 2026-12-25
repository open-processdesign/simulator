import json
import math

import pytest

pytest.importorskip("thermo")

from chemicals import identifiers

from opd_engine.adapters.equilibrium import correlation_ln_k, ln_k
from opd_engine.adapters.kinetics import R_GAS, KineticsError, check_feed, parse_rate_laws, rates
from opd_engine.adapters.reference import ReferenceAdapter, _check_kinetics, _Thermo
from opd_engine.kinetics_library import kinetics_library
from opd_engine.models import Unit, load


def test_kinetics_records():
    result = kinetics_library({})
    json.dumps(result, allow_nan=False)
    assert result["ok"] and result["records"]
    records = result["records"]
    assert len(records) == 14
    assert len({r["id"] for r in records}) == len(records)
    for record in records:
        for source in (record["source"], record["cas_source"]):
            assert all(source[k] for k in ("publisher", "title", "year", "url", "attribution", "location"))
            assert source["license"] in {"CC BY 4.0", "CC BY 3.0", "MIT", "US government public domain"}
        assert record["components"].keys() >= record["stoichiometry"].keys()
        assert all(identifiers.CAS_from_any(name) == cas for cas, name in record["components"].items())
        assert set(record["validity"]) == {"temperature", "pressure", "concentration"}
        assert all(record[k] for k in ("published_units", "si_units", "conditions"))
        assert {"uncertainty", "catalyst", "solvent"} <= record.keys()
        reaction = record["reaction"]
        unit = Unit(id="reactor", type="pfr", options={"phase": record["phase"], "reactions": [reaction]})
        assert not _check_kinetics(unit, list(record["components"]))


def test_additional_ester_units():
    record, = kinetics_library({"component": "methyl palmitate"})["records"]
    # 4.22 m^6/(kmol s kg) = 0.00422 m^6/(mol s kg); 45,400 kJ/kmol = 45,400 J/mol.
    assert record["reaction"]["k0"] == pytest.approx(0.00422)
    assert record["reaction"]["Ea"] == 45400


def test_kinetics_units_and_reactor():
    ids = {"143-07-7": "acid", "67-56-1": "alcohol", "111-82-0": "ester", "7732-18-5": "water"}
    result = kinetics_library({"component": "LAURIC ACID", "phase": "liquid", "catalyst": "amberlyst-15",
                               "temperature": 350, "component_ids": ids})
    reaction = result["records"][0]["reaction"]
    # Table 1: 0.164/1000 and 0.134/1000 m^6/(mol s kg); 36,500 kJ/kmol = 36,500 J/mol.
    assert reaction["k0"] == pytest.approx(0.000164)
    assert reaction["reverse"]["k0"] == pytest.approx(0.000134)
    assert reaction["Ea"] == 36500 and reaction["reverse"]["Ea"] == 36600
    assert reaction["stoichiometry"] == {"acid": -1, "alcohol": -1, "ester": 1, "water": 1}
    unit = Unit(id="reactor", type="pfr", options={"phase": "liquid", "reactions": [reaction]})
    assert not _check_kinetics(unit, list(ids.values()))
    laws = parse_rate_laws([reaction], list(ids.values()))
    # 0.5 / 0.001 = 500 mol/m³ of each reactant; catalyst density = 2 kg/m³.
    expected = 82 * math.exp(-36500 / (R_GAS * 350))
    assert rates(laws, 350, 100000, [0.5, 0.5, 0, 0], 0.001, 2) == pytest.approx([expected])
    assert rates(laws, 350, 100000, [0, 0, 0.5, 0.5], 0.001, 2)[0] < 0


def test_kinetics_range():
    assert kinetics_library({"temperature": 343.15})["records"][0]["reaction"]
    result = kinetics_library({"component": "111-82-0", "temperature": 400})
    assert result["ok"] and result["records"][0]["reaction"] is None
    assert result["issues"][0]["severity"] == "warning"
    assert result["issues"][0]["code"] == "out_of_range"


@pytest.mark.parametrize("request_data", [None, {"temperature": float("nan")}, {"phase": "solid"},
                                           {"component_ids": {"143-07-7": "only_one"}}])
def test_kinetics_bad_input(request_data):
    result = kinetics_library(request_data)
    json.dumps(result, allow_nan=False)
    assert not result["ok"]
    assert result["issues"][0]["code"] == "invalid_option"
    if request_data and "phase" in request_data:
        assert "liquid" in result["issues"][0]["params"]["option"]


# ---- laws in partial pressures (D800). IDS stand for the CAS numbers, so that the numbers below can be read.

IDS = {"630-08-0": "co", "124-38-9": "co2", "1333-74-0": "h2", "7732-18-5": "h2o", "74-82-8": "ch4", "67-56-1": "meoh", "7664-41-7": "nh3", "7727-37-9": "n2"}
R = 8.314462618


def gas_records(*keys):
    records = {r["id"]: r for r in kinetics_library({"phase": "gas", "component_ids": IDS})["records"]}
    return [records[k] for k in keys]


def rate(record, T, bar):
    """mol/(s kg) at partial pressures in bar, through the reactor's own rate function."""
    names = list(IDS.values())
    law = parse_rate_laws([record["reaction"]], names)
    P = sum(bar.values())
    return rates(law, T, P * 1e5, [bar.get(n, 0.0) / P for n in names], 1.0)[0]


def test_methanol_rates_from_the_printed_equations():
    """Equations 3 to 8 in bar, retyped; the second set is printed in kPa, h and kmol."""
    T, p = 520.0, {"co2": 3.0, "h2": 40.0, "co": 4.0, "h2o": 0.4, "meoh": 0.6, "n2": 2.0}
    for who, (B1, B2) in {"vanden_bussche": (36696, -94765), "mignard": (40000, -98084)}.items():
        methanol, shift = gas_records(f"methanol_from_carbon_dioxide_{who}", f"reverse_water_gas_shift_{who}")
        if who == "vanden_bussche":
            u, A, C, pk, K1 = 1.0, (1.07, 1.22e10), (3453.38, 0.499, 6.62e-11), p, 10 ** (3066 / T - 10.592)
        else:
            u, A, C, pk, K1 = 1000 / 3600, (3.852e-4, 4.392e8), (3453.38, 4.99e-2, 6.62e-13), {c: 100 * v for c, v in p.items()}, 10 ** (3066 / T - 14.592)
        D = 1 + C[0] * pk["h2o"] / pk["h2"] + C[1] * math.exp(17197 / (R * T)) * pk["h2"] ** 0.5 + C[2] * math.exp(124119 / (R * T)) * pk["h2o"]
        r1 = u * A[0] * math.exp(B1 / (R * T)) * pk["co2"] * pk["h2"] * (1 - pk["h2o"] * pk["meoh"] / (pk["h2"] ** 3 * pk["co2"] * K1)) / D**3
        r2 = u * A[1] * math.exp(B2 / (R * T)) * pk["co2"] * (1 - 10 ** (2073 / T - 2.029) * pk["h2o"] * pk["co"] / (pk["co2"] * pk["h2"])) / D
        assert rate(methanol, T, p) == pytest.approx(r1, rel=1e-6)
        assert rate(shift, T, p) == pytest.approx(r2, rel=1e-6)


def test_reforming_rates_from_the_printed_equations():
    T, p = 900.0, {"ch4": 2.0, "h2o": 7.0, "h2": 3.0, "co": 0.3, "co2": 0.8}
    D = 1 + 8.23e-5 * math.exp(70700 / (R * T)) * p["co"] + 6.12e-9 * math.exp(82900 / (R * T)) * p["h2"] + 6.65e-4 * math.exp(38300 / (R * T)) * p["ch4"] \
        + 1.77e5 * math.exp(-88700 / (R * T)) * p["h2o"] / p["h2"]
    K3 = math.exp(4400 / T - 4.036)
    K4 = math.exp(-22430 / T + 26.078)
    K2 = K4 / K3
    r2 = 1.17e15 * math.exp(-240100 / (R * T)) / p["h2"] ** 2.5 * (p["ch4"] * p["h2o"] - p["h2"] ** 3 * p["co"] / K2) / D**2
    r3 = 5.43e5 * math.exp(-67100 / (R * T)) / p["h2"] * (p["co"] * p["h2o"] - p["h2"] * p["co2"] / K3) / D**2
    r4 = 2.83e14 * math.exp(-243900 / (R * T)) / p["h2"] ** 3.5 * (p["ch4"] * p["h2o"] ** 2 - p["h2"] ** 4 * p["co2"] / K4) / D**2
    for key, expected in (("methane_steam_reforming_nickel", r2), ("water_gas_shift_nickel", r3), ("methane_to_carbon_dioxide_nickel", r4)):
        record, = gas_records(key)
        assert rate(record, T, p) == pytest.approx(expected, rel=1e-6)


def test_other_rates_by_hand():
    ammonia, = gas_records("ammonia_decomposition_ruthenium")
    # 2.10e-3 mol/(g s Pa^0.234), 0.6 and 0.3 bar
    assert rate(ammonia, 673.15, {"nh3": 0.6, "h2": 0.3, "n2": 0.1}) == pytest.approx(1000 * 2.10e-3 * math.exp(-60500 / (R * 673.15)) * 6e4**1.410 * 3e4**-1.176, rel=1e-9)
    soap, = kinetics_library({"component": "sodium acetate"})["records"]
    for T, k in ((298.0, 6.864), (308.0, 10.643)):  # dm³/(mol min), both printed
        assert soap["reaction"]["k0"] * math.exp(-soap["reaction"]["Ea"] / (R * T)) * 60e3 == pytest.approx(k, rel=2e-3)
    ester, = kinetics_library({"catalyst": "NaHSO4"})["records"]
    assert (ester["reaction"]["k0"], ester["reaction"]["reverse"]["k0"], ester["reaction"]["per"]) == (0.68, 0.17, "volume")


@pytest.mark.parametrize("key,temperatures,limit", [
    ("methanol_from_carbon_dioxide_vanden_bussche", (453, 553), 0.2), ("reverse_water_gas_shift_vanden_bussche", (453, 553), 0.06),
    ("methane_steam_reforming_nickel", (700, 1000), 0.06), ("water_gas_shift_nickel", (700, 1000), 0.04), ("methane_to_carbon_dioxide_nickel", (700, 1000), 0.06)])
def test_printed_equilibrium_constants_agree_with_formation_data(key, temperatures, limit):
    """A slip of sign or unit in a constant would be a factor of ten or more. The misprint of equation 9 (30.144) is 3 %."""
    record, = gas_records(key)
    components = [{"id": IDS[c], "name": n, "cas": c} for c, n in record["components"].items()]
    th = _Thermo(load({"format": "opd-flowsheet", "version": "0.1", "name": "K", "components": components, "thermo": {"package": "IDEAL"}, "units": [], "streams": []}))
    nu = [record["reaction"]["stoichiometry"].get(c, 0) for c in th.ids]
    for T in temperatures:
        assert correlation_ln_k(record["equilibrium"]["ln_k"], T) == pytest.approx(ln_k(th, nu, T), abs=limit)


def reactor(records, kind, feed, T, P, F, mass):
    q = lambda v, u: {"value": v, "unit": u}  # noqa: E731
    components = {c: n for r in records for c, n in r["components"].items()}
    state = {"temperature": q(T, "K"), "pressure": q(P, "Pa"), "molar_flow": q(F, "mol/s"), "mole_fractions": {IDS[c]: feed.get(IDS[c], 0.0) for c in components}}
    return ReferenceAdapter().simulate({
        "format": "opd-flowsheet", "version": "0.1", "name": "published law", "thermo": {"package": "IDEAL"}, "components": [{"id": IDS[c], "name": n, "cas": c} for c, n in components.items()],
        "units": [{"id": "F", "type": "feed"}, {"id": "R", "type": kind, "specs": {"catalyst_mass": q(mass, "kg"), "temperature": q(T, "K")}, "options": {"phase": "gas", "reactions": [r["reaction"] for r in records]}}, {"id": "P", "type": "product"}],
        "streams": [{"id": "S1", "from": {"unit": "F", "port": "out"}, "to": {"unit": "R", "port": "in"}, "state": state}, {"id": "S2", "from": {"unit": "R", "port": "out"}, "to": {"unit": "P", "port": "in"}}]})


NICKEL = ("methane_steam_reforming_nickel", "water_gas_shift_nickel", "methane_to_carbon_dioxide_nickel")
WET_GAS = {"ch4": 0.24, "h2o": 0.70, "h2": 0.05, "co2": 0.01}


@pytest.mark.parametrize("kind", ["pfr", "cstr"])
def test_a_large_reformer_ends_at_the_printed_equilibrium(kind):
    result = reactor(gas_records(*NICKEL), kind, WET_GAS, 1000.0, 20e5, 1.0, 5000.0)
    assert result.converged
    p = {c: 20 * x for c, x in result.document["results"]["streams"]["S2"]["mole_fractions"].items()}
    assert p["h2"] ** 3 * p["co"] / (p["ch4"] * p["h2o"]) == pytest.approx(math.exp(30.114 - 26830 / 1000), rel=2e-3)
    assert p["h2"] * p["co2"] / (p["co"] * p["h2o"]) == pytest.approx(math.exp(4400 / 1000 - 4.036), rel=2e-3)


def test_small_reformer_is_differential():
    """10 mg convert what the rates at the feed give, though hydrogen stands there with the power −2.5 and −3.5."""
    records = gas_records(*NICKEL)
    result = reactor(records, "pfr", WET_GAS, 900.0, 20e5, 1000.0, 1e-5)
    p = {c: 20 * x for c, x in WET_GAS.items()}
    for k, record in enumerate(records, start=1):
        assert result.document["results"]["units"]["R"][f"extent_{k}"]["value"] == pytest.approx(1e-5 * rate(record, 900.0, p), rel=1e-3)


def test_a_feed_without_the_component_of_a_negative_order_is_refused():
    for feed, records in (({"nh3": 1.0}, gas_records("ammonia_decomposition_ruthenium")), ({"ch4": 0.3, "h2o": 0.7}, gas_records(*NICKEL)),
                          ({"co2": 1.0}, gas_records("methanol_from_carbon_dioxide_mignard"))):
        result = reactor(records, "pfr", feed, 673.15, 1e5, 1.0, 1.0)
        assert not result.converged
        assert [(i.code, i.params["component"]) for i in result.issues if i.severity.value == "error"] == [("order_needs_component", "h2")]
    # A power law of positive orders runs in any feed, and a missing adsorbate only leaves its term out.
    law = parse_rate_laws([{"stoichiometry": {"a": -1, "b": 1}, "k0": 1.0, "orders": {"a": 1}, "adsorption": {"terms": [{"K0": 1.0, "orders": {"b": 1}}]}}], ["a", "b"])
    check_feed(law, ["a", "b"], [1.0, 0.0])
    law[0].orders[1] = -0.5
    with pytest.raises(KineticsError, match="order_needs_component"):
        check_feed(law, ["a", "b"], [1.0, 0.0])


def test_an_adsorption_term_that_grows_without_limit_stops_the_reaction():
    shift, = gas_records("reverse_water_gas_shift_vanden_bussche")
    assert rate(shift, 520.0, {"co2": 10.0, "h2o": 5.0, "co": 1e-9}) == pytest.approx(0.0, abs=1e-4)
    assert rate(shift, 520.0, {"co2": 10.0, "h2o": 0.1, "h2": 30.0}) > 1e-3
