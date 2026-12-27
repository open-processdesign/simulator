"""The data file on the property methods (T1412) against the engine that applies them."""

import json
import typing

import pytest

pytest.importorskip("thermo")

from thermo.phases import IdealGas

from opd_engine.adapters import gerg_mixture, reference, saft, steam
from opd_engine.liquid_stability import _CAN_SPLIT
from opd_engine.methods import catalogue
from opd_engine.models import ThermoPackage, load

METHODS = catalogue()["methods"]
SOURCES = catalogue()["sources"]
WATER, ETHANOL, HEXANE, HEPTANE = ("water", "7732-18-5"), ("ethanol", "64-17-5"), ("hexane", "110-54-3"), ("heptane", "142-82-5")


def sheet(package, *components, **thermo):
    return load({"format": "opd-flowsheet", "version": "0.1", "name": "t", "units": [], "streams": [],
                 "components": [{"id": n, "name": n, "cas": c} for n, c in components], "thermo": {"package": package, **thermo}})


def limits(package, code):
    return [row for row in METHODS[package]["limits"] if row["code"] == code]


def test_covers_every_method_the_app_offers():
    assert set(METHODS) == set(typing.get_args(ThermoPackage)) == reference.THERMO_PACKAGES | {"PITZER"}


def test_every_statement_has_a_source():
    used = {catalogue()["families"]["source"]}
    for row in METHODS.values():
        assert row["source"] in SOURCES
        assert (row["range"]["source"] is None) == (row["range"]["temperature"] is None and row["range"]["pressure_max"] is None)
        used |= {row["source"], *(limit["source"] for limit in row["limits"]), *filter(None, [row["range"]["source"]])}
        assert all(limit["effect"] in ("cannot", "approximate") for limit in row["limits"])
        assert len({json.dumps(limit) for limit in row["limits"]}) == len(row["limits"])
    assert used == set(SOURCES)
    assert all(source["text"] for source in SOURCES.values())


@pytest.mark.parametrize("package", sorted(set(METHODS) - {"PITZER", "IAPWS97", "KVALUE"}))
def test_vapour_is_what_the_engine_uses(package):
    pair = (("methane", "74-82-8"), ("propane", "74-98-6")) if package == "GERG2008" else (HEXANE, HEPTANE)
    thermo = reference._Thermo(sheet(package, *pair))
    assert isinstance(thermo.flasher.gas, IdealGas) == (METHODS[package]["vapour"] == "ideal_gas")


def test_liquids_agree_with_the_engine():
    two = {p for p, row in METHODS.items() if row["liquids"] == 2}
    assert _CAN_SPLIT <= two and reference._MULTIPHASE_PACKAGES <= two
    assert two - _CAN_SPLIT <= reference.EOS_PACKAGES | {"FLORY"}
    assert {p for p, row in METHODS.items() if row["liquids"] == 1} == {p for p in METHODS if limits(p, "one_liquid")}


def test_water_and_hexane_split_only_where_the_file_says_two_liquids():
    for package in ("NRTL", "UNIQUAC", "PR", "PSRK", "WILSON", "IDEAL"):
        state = reference._Thermo(sheet(package, WATER, HEXANE)).flash_raw([.5, .5], T=298.15, P=101325.0)
        assert len(state.liquids) == METHODS[package]["liquids"], package


def test_names_of_the_binary_parameters():
    for package, row in METHODS.items():
        fs = sheet(package, ETHANOL, WATER) if not limits(package, "listed_components") else None
        names = {r["name"] for r in reference.binary_parameter_table(fs)} if fs else set()
        assert names == set(row["pairs"]["names"]), package


def test_ranges_and_refused_components_are_those_of_the_engine():
    gerg = METHODS["GERG2008"]["range"]
    assert tuple(gerg["temperature"]) == gerg_mixture.T_RANGE and gerg["pressure_max"] == gerg_mixture.P_MAX
    water = METHODS["IAPWS97"]["range"]
    assert water["temperature"] == [steam._T_MIN, steam._T_REGION5]
    steam.SteamFlasher().flash(T=water["temperature"][1], P=water["pressure_max"])
    with pytest.raises(ValueError):
        steam.SteamFlasher().flash(T=500.0, P=1.01 * water["pressure_max"])
    for package in saft.CORRESPONDING_STATES:
        assert set(limits(package, "no_association")[0]["components"]) == saft.BONDED
    assert {p: limits(p, "liquid_water_heat")[0]["percent"] for p in METHODS if limits(p, "liquid_water_heat")} == reference._WATER_HEAT_ERROR


def test_petroleum_and_henry_agree_with_the_engine():
    assert {p for p in METHODS if not limits(p, "no_petroleum")} - {"GERG2008", "IAPWS97", "PITZER"} == {"PR", "SRK"}
    henry = {p for p in METHODS if any(row.get("unless") == "henry" for row in limits(p, "supercritical"))}
    assert henry == reference._HENRY_PACKAGES
    assert {p for p in METHODS if limits(p, "supercritical")} == {p for p, row in METHODS.items() if row["kind"] in ("ideal", "activity")}


@pytest.mark.parametrize("package", ["MARGULES", "VANLAAR"])
def test_two_constant_models_refuse_a_third_component(package):
    assert limits(package, "two_components")
    with pytest.raises(ValueError, match="two components"):
        reference._Thermo(sheet(package, ETHANOL, WATER, HEXANE))
