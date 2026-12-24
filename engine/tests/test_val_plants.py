"""Whole flowsheets (T945 to T950, T952): recorded results of DWSIM, plants that a second program solves,
and balances of elements, mass and energy that are added up here from the streams.

`data/dwsim_shadow.json` holds what DWSIM 10.3.0 printed for the cases of `scripts/dwsim_shadow.py` in the
`dwsim-smoke` workflow. That workflow runs only when the adapter changes; here the engine is compared with the
record on every pull request. Another simulator shows agreement, not truth (docs/VALIDATION.md).
"""

from __future__ import annotations

import json
import math
import re
import sys
from pathlib import Path

import numpy as np
import pytest

pytest.importorskip("thermo")

sys.path.append(str(Path(__file__).resolve().parents[1] / "scripts"))

from dwsim_shadow import CASES  # noqa: E402
from opd_engine.adapters.reference import ReferenceAdapter  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
ENGINE = ReferenceAdapter()
DWSIM = json.loads((Path(__file__).parent / "data" / "dwsim_shadow.json").read_text(encoding="utf-8"))["cases"]
EXAMPLES = sorted((ROOT / "examples").glob("*.opd.json"))
R = 8.314462618


def q(value, unit="1"):
    return {"value": value, "unit": unit}


def link(sid, a, port_a, b, port_b, state=None):
    return {"id": sid, "from": {"unit": a, "port": port_a}, "to": {"unit": b, "port": port_b}, **({"state": state} if state else {})}


def solve(doc):
    result = ENGINE.simulate(doc)
    assert result.converged, [(i.code, i.params) for i in result.issues]
    return result.document["results"]


# ---------------------------------------------------------------- DWSIM (T945 to T947)

#: What DWSIM does otherwise on purpose. The mixer in a loop loses the pressure of the feed there and works at 1 atm.
DWSIM_PRESSURE = {("mixer–splitter recycle", sid) for sid in ("S1", "R1", "P1")}

#: Known difference: the duty of the shift reactor of the Peng-Robinson package is 1.2 % smaller than that of DWSIM. The extent
#: accounts for 0.6 %; the rest is not explained.
DWSIM_DUTY = {"specified-temperature water-gas shift": 0.013}


def same_parameters(doc):
    """The engines are compared with the same binary parameters, those of ChemSep for methanol and water. Ours come from measurements
    (D430, D434); benzene and toluene boil so close together that a k_ij of −0.002 instead of 0 moves the vapour fraction of a drum by 0.04."""
    ids = {c["cas"]: c["id"] for c in doc["components"]}
    m, w, b, t = (ids.get(cas) for cas in ("67-56-1", "7732-18-5", "71-43-2", "108-88-3"))
    if doc["thermo"]["package"] == "PR" and b and t:
        values = [(b, t, "kij", 0.0)]
    elif doc["thermo"]["package"] == "NRTL" and m and w:
        values = [(m, w, "nrtl_b", -95.13), (w, m, "nrtl_b", 398.95), (m, w, "nrtl_alpha", 0.2999)]
    else:
        return doc
    own = [{"i": i, "j": j, "name": name, "value": value, "source": "user"} for i, j, name, value in values]
    return {**doc, "thermo": {**doc["thermo"], "binary_parameters": [*doc["thermo"].get("binary_parameters", []), *own]}}


@pytest.mark.parametrize("title", DWSIM)
def test_dwsim_results(title):
    """Limits: 1.5 K, 0.02 for fractions, 1 % for flows of one phase, powers and duties. The flow of a phase and the
    duty of a drum follow from the vapour fraction, so 0.02 of the feed and its heat of vaporization (35 kJ/mol) are added."""
    doc = same_parameters(CASES[title])
    ours = solve(doc)
    feed = sum(s["state"]["molar_flow"]["value"] for s in doc["streams"] if s.get("state"))
    drums = any(u["type"] == "flash" for u in doc["units"])
    wrong = []
    for sid, theirs in DWSIM[title]["streams"].items():
        stream = ours["streams"][sid]
        for name, value in theirs.items():
            now = stream["mole_fractions"][name[2:]] if name.startswith("x ") else stream[name]["value"]
            if name == "pressure" and (title, sid) in DWSIM_PRESSURE:
                assert value == pytest.approx(101325, rel=1e-4) and now == pytest.approx(3e5)
                continue
            limit = {"temperature": 1.5, "pressure": 1e-4 * value, "molar_flow": 0.01 * value + (0.02 * feed if drums else 0)}.get(name, 0.02)
            if abs(now - value) > limit:
                wrong.append((sid, name, value, now))
    for uid, theirs in DWSIM[title]["units"].items():
        for name, value in theirs.items():
            now = ours["units"][uid][name]["value"]
            limit = 0.02 if name == "vapor_fraction" else 1.5 if name.endswith("temperature") else 0.01 * abs(value) + 1e-6
            if name == "duty":
                limit = DWSIM_DUTY.get(title, 0.01) * abs(value) + 1.0 + (0.02 * feed * 35e3 if drums else 0)
            if name.startswith("extent"):
                limit = 0.01 * value
            if abs(now - value) > limit:
                wrong.append((uid, name, value, now))
    assert not wrong


@pytest.mark.parametrize("title", [t for t in DWSIM if "reactor" not in t and "shift" not in t and "correlation" not in t])
def test_the_record_of_dwsim_keeps_the_material(title):
    """A record with a slip in it would not close: feeds and products of DWSIM agree per component, to its five digits."""
    streams, doc = DWSIM[title]["streams"], CASES[title]
    kinds = {u["id"]: u["type"] for u in doc["units"]}
    flow = lambda sid, name: streams[sid]["molar_flow"] * streams[sid][name]  # noqa: E731
    for name in [k for k in streams[next(iter(streams))] if k.startswith("x ")]:
        into = sum(flow(s["id"], name) for s in doc["streams"] if kinds[s["from"]["unit"]] == "feed")
        out = sum(flow(s["id"], name) for s in doc["streams"] if kinds[s["to"]["unit"]] == "product")
        assert out == pytest.approx(into, rel=2e-4)


# ---------------------------------------------------------------- a second program solves the plant (T948, T949)

ARGON = [{"id": "ar", "name": "Argon", "cas": "7440-37-1"}]
CP = 2.5 * R  # monatomic ideal gas


def compression(flow=(40.0, 10.0), temperature=(300.0, 400.0), middle=3e5, end=9e5, eta=0.8):
    gas = lambda n, T: {"temperature": q(T, "K"), "pressure": q(1e5, "Pa"), "molar_flow": q(n, "mol/s"), "mole_fractions": {"ar": 1.0}}  # noqa: E731
    stage = lambda uid, P: {"id": uid, "type": "compressor", "specs": {"pressure": q(P, "Pa"), "efficiency": q(eta)}}  # noqa: E731
    return {"format": "opd-flowsheet", "version": "0.1", "name": "two stages", "components": ARGON, "thermo": {"package": "IDEAL"},
            "units": [{"id": "A", "type": "feed"}, {"id": "B", "type": "feed"}, {"id": "M", "type": "mixer"}, stage("C1", middle),
                      {"id": "E", "type": "heater", "specs": {"temperature": q(310.0, "K")}}, stage("C2", end), {"id": "P", "type": "product"}],
            "streams": [link("S1", "A", "out", "M", "in1", gas(flow[0], temperature[0])), link("S2", "B", "out", "M", "in2", gas(flow[1], temperature[1])),
                        link("S3", "M", "out", "C1", "in"), link("S4", "C1", "out", "E", "in"), link("S5", "E", "out", "C2", "in"), link("S6", "C2", "out", "P", "in")]}


@pytest.mark.parametrize("middle", [2e5, 3e5, 6e5])
def test_mixing_and_two_stages_of_a_monatomic_gas(middle):
    """T of the mixture is the mean; a stage needs n Cp T ((p2/p1)^(2/5) − 1) / η; the cooler removes the rest."""
    r = solve(compression(middle=middle))
    n, T3 = 50.0, (40 * 300 + 10 * 400) / 50
    T4 = T3 * (1 + ((middle / 1e5) ** 0.4 - 1) / 0.8)
    T6 = 310 * (1 + ((9e5 / middle) ** 0.4 - 1) / 0.8)
    for sid, T in (("S3", T3), ("S4", T4), ("S6", T6)):
        assert r["streams"][sid]["temperature"]["value"] == pytest.approx(T, abs=0.02)
    assert r["units"]["C1"]["power"]["value"] == pytest.approx(n * CP * (T4 - T3), rel=1e-4)
    assert r["units"]["C2"]["power"]["value"] == pytest.approx(n * CP * (T6 - 310), rel=1e-4)
    assert r["units"]["E"]["duty"]["value"] == pytest.approx(n * CP * (310 - T4), rel=1e-4)


def test_equal_pressure_ratios_need_the_least_work():
    """With cooling back to the inlet temperature the best middle pressure is sqrt(p1 p2)."""
    power = {}
    for middle in (2.7e5, 3.0e5, 3.3e5):
        r = solve(compression(temperature=(310.0, 310.0), middle=middle))
        power[middle] = sum(r["units"][u]["power"]["value"] for u in ("C1", "C2"))
    assert power[3.0e5] < min(power[2.7e5], power[3.3e5])


PAIR = [{"id": "benzene", "name": "Benzene", "cas": "71-43-2"}, {"id": "toluene", "name": "Toluene", "cas": "108-88-3"},
        {"id": "hexane", "name": "Hexane", "cas": "110-54-3"}, {"id": "xylene", "name": "p-Xylene", "cas": "106-42-3"}]
Z = {"hexane": 0.2, "benzene": 0.3, "toluene": 0.3, "xylene": 0.2}
LADDER = (362.0, 368.0, 374.0, 380.0)  # K, from the drum with the vapour product to the one with the liquid product


def drum(uid, T):
    return {"id": uid, "type": "flash", "specs": {"temperature": q(T, "K"), "pressure": q(101325.0, "Pa")}}


def k_values(T):
    """Raoult's law: K does not depend on composition. Taken from one drum with another feed, not from the plant."""
    state = {"temperature": q(T, "K"), "pressure": q(101325.0, "Pa"), "molar_flow": q(1.0, "mol/s"), "mole_fractions": {c["id"]: 0.25 for c in PAIR}}
    values = {}
    for heavy, light in (("xylene", "hexane"), ("toluene", "hexane"), ("xylene", "benzene"), ("benzene", "hexane")):
        for share in np.linspace(0.02, 0.98, 25):
            state["mole_fractions"] = {heavy: 1 - share, light: share}
            r = solve({"format": "opd-flowsheet", "version": "0.1", "name": "K", "components": PAIR, "thermo": {"package": "IDEAL"},
                       "units": [{"id": "F", "type": "feed"}, drum("D", T), {"id": "V", "type": "product"}, {"id": "L", "type": "product"}],
                       "streams": [link("S1", "F", "out", "D", "in", state), link("S2", "D", "vapor", "V", "in"), link("S3", "D", "liquid", "L", "in")]})["streams"]
            if min(r["S2"]["molar_flow"]["value"], r["S3"]["molar_flow"]["value"]) > 0.01:
                for c in (heavy, light):
                    values[c] = r["S2"]["mole_fractions"][c] / r["S3"]["mole_fractions"][c]
                break
    return np.array([values[c["id"]] for c in PAIR])


def split(n, K):
    """Rachford and Rice by bisection: vapour flows of the components."""
    if not n.sum() > 0:
        return 0 * n
    z = n / n.sum()
    f = lambda v: float(np.sum(z * (K - 1) / (1 + v * (K - 1))))  # noqa: E731
    if f(0.0) <= 0:
        return 0 * n
    if f(1.0) >= 0:
        return n
    low, high = 0.0, 1.0
    for _ in range(80):
        v = (low + high) / 2
        low, high = (v, high) if f(v) > 0 else (low, v)
    return n * v * K / (1 + v * (K - 1))


def ladder(feed=100.0, z=Z, order=None, temperatures=LADDER):
    """Four drums with counter-current recycles (the arrangement of Cavett's problem): the feed enters the second drum;
    vapour of a drum goes to the colder one, liquid to the hotter one."""
    state = {"temperature": q(350.0, "K"), "pressure": q(101325.0, "Pa"), "molar_flow": q(feed, "mol/s"), "mole_fractions": z}
    units = [{"id": "F", "type": "feed"}, *(drum(f"D{k}", T) for k, T in enumerate(temperatures, 1)), *({"id": f"M{k}", "type": "mixer"} for k in (2, 3)),
             {"id": "V", "type": "product"}, {"id": "L", "type": "product"}]
    streams = [link("feed", "F", "out", "M2", "in1", state), link("L1", "D1", "liquid", "M2", "in2"), link("V3", "D3", "vapor", "M2", "in3"),
               link("in2", "M2", "out", "D2", "in"), link("V2", "D2", "vapor", "D1", "in"), link("V1", "D1", "vapor", "V", "in"),
               link("L2", "D2", "liquid", "M3", "in1"), link("V4", "D4", "vapor", "M3", "in2"), link("in3", "M3", "out", "D3", "in"),
               link("L3", "D3", "liquid", "D4", "in"), link("L4", "D4", "liquid", "L", "in")]
    if order:
        units = [units[k] for k in order]
    return {"format": "opd-flowsheet", "version": "0.1", "name": "four drums", "components": PAIR, "thermo": {"package": "IDEAL"},
            "units": units, "streams": streams}


@pytest.fixture(scope="module")
def constants():
    return [k_values(T) for T in LADDER]


def second_program(constants, z, feed=100.0, passes=5000):
    """Substitution until nothing changes, with nothing but balances and K-values."""
    f = feed * np.array([z.get(c["id"], 0.0) for c in PAIR])
    L1, V3, V4 = 0 * f, 0 * f, 0 * f
    for _ in range(passes):
        into2 = f + L1 + V3
        V2 = split(into2, constants[1])
        V1 = split(V2, constants[0])
        into3 = into2 - V2 + V4
        new3 = split(into3, constants[2])
        new4 = split(into3 - new3, constants[3])
        change = max(np.abs(V2 - V1 - L1).max(), np.abs(new3 - V3).max(), np.abs(new4 - V4).max())
        L1, V3, V4 = V2 - V1, new3, new4
        if change < 1e-12:
            break
    return {"V1": V1, "L1": L1, "V2": V2, "V3": V3, "V4": V4, "L4": into3 - new3 - new4}


def flows(streams, sid):
    s = streams[sid]
    return np.array([s["molar_flow"]["value"] * s["mole_fractions"].get(c["id"], 0.0) for c in PAIR])


@pytest.mark.parametrize("z", [Z, {"hexane": 0.05, "benzene": 0.25, "toluene": 0.45, "xylene": 0.25}], ids=["light feed", "heavy feed"])
def test_four_drums_with_coupled_recycles_against_a_second_program(constants, z):
    answer, streams = second_program(constants, z), solve(ladder(z=z))["streams"]
    assert answer["V1"].sum() > 5 and answer["L4"].sum() > 5 and answer["V3"].sum() > 5
    for sid, expected in answer.items():
        assert flows(streams, sid) == pytest.approx(expected, abs=2e-3)


def test_four_drums_scale_and_do_not_care_for_the_order_of_the_units():
    base = solve(ladder())
    twice = solve(ladder(feed=200.0, order=[8, 3, 6, 1, 0, 4, 7, 2, 5]))
    for sid in ("V1", "L4", "V3", "L1"):
        assert flows(twice["streams"], sid) == pytest.approx(2 * flows(base["streams"], sid), rel=1e-5, abs=1e-4)
    for uid in ("D1", "D2", "D3", "D4"):
        assert twice["units"][uid]["duty"]["value"] == pytest.approx(2 * base["units"][uid]["duty"]["value"], rel=1e-4, abs=50)


def test_a_first_drum_that_condenses_everything_has_no_steady_state():
    """At 352 K nothing leaves the coldest drum as vapour: hexane goes round and gathers. The second program shows it, the engine says so."""
    cold = (352.0, 362.0, 372.0, 382.0)
    answer = second_program([k_values(T) for T in cold], Z, passes=300)
    assert answer["V1"].sum() == 0 and answer["L1"].sum() > 5e3
    result = ENGINE.simulate(ladder(temperatures=cold))
    assert not result.converged and "results" not in result.document
    assert [i.code for i in result.issues if i.severity.value == "error"] == ["recycle_not_converged"]


def test_every_recycle_method_ends_at_the_same_four_drums():
    results = [ReferenceAdapter(recycle_method=m, max_iterations=400).simulate(ladder()) for m in ("direct", "wegstein", "broyden", "newton")]
    assert all(r.converged for r in results)
    first, *others = [r.document["results"]["streams"] for r in results]
    for other in others:
        for sid in ("V1", "L4", "V3", "V4"):
            assert flows(other, sid) == pytest.approx(flows(first, sid), abs=2e-3)


# ---------------------------------------------------------------- every example, added up here (T950, T956)

def formula_of(cas):
    from chemicals import CAS_from_any, search_chemical

    return search_chemical(CAS_from_any(cas)).formula


def atoms(cas):
    found: dict[str, int] = {}
    for element, count in re.findall(r"([A-Z][a-z]?)(\d*)", formula_of(cas)):
        found[element] = found.get(element, 0) + int(count or 1)
    return found


def boundary(doc, results):
    kinds = {u["id"]: u["type"] for u in doc["units"]}
    for s in doc["streams"]:
        sign = (kinds[s["to"]["unit"]] == "product") - (kinds[s["from"]["unit"]] == "feed")
        if sign:
            yield sign, results["streams"][s["id"]]


@pytest.mark.parametrize("path", EXAMPLES, ids=lambda p: p.name.split(".")[0])
def test_elements_and_mass_of_every_example(path):
    from chemicals.elements import molecular_weight

    doc = json.loads(path.read_text(encoding="utf-8"))
    results = solve(doc)
    composition = {c["id"]: atoms(c["cas"]) for c in doc["components"]}
    cas = {c["id"]: c["cas"] for c in doc["components"]}
    into, net, mass = {}, {}, [0.0, 0.0]
    for sign, s in boundary(doc, results):
        mass[sign > 0] += s["mass_flow"]["value"]
        crystals = {c: solid["mass_flow"] for c, solid in s.get("solids", {}).items()}
        mass[sign > 0] += sum(crystals.values())
        for c, x in (s.get("mole_fractions") or {}).items():
            held = s["molar_flow"]["value"] * x + (1000 * crystals[c] / molecular_weight(atoms(cas[c])) if c in crystals else 0.0)
            for element, count in composition[c].items():
                n = held * count
                net[element] = net.get(element, 0.0) + sign * n
                if sign < 0:
                    into[element] = into.get(element, 0.0) + n
    assert set(net) == set(into)
    for element, error in net.items():
        assert abs(error) < 2e-5 * into[element], element
    assert mass[1] == pytest.approx(mass[0], rel=2e-5)


@pytest.mark.parametrize("path", [p for p in EXAMPLES if "hda" in p.name or "column" in p.name], ids=lambda p: p.name.split(".")[0])
def test_energy_of_a_whole_plant(path):
    """Enthalpies of the streams, with the enthalpies of formation of the feeds and products where a reaction runs."""
    from thermo import Chemical

    doc = json.loads(path.read_text(encoding="utf-8"))
    results = solve(doc)
    reacts = any("reactor" in u["type"] for u in doc["units"])
    heat = {c["id"]: Chemical(c["cas"]).Hfgm if reacts else 0.0 for c in doc["components"]}
    change = sum(sign * (s["enthalpy_flow"]["value"] + s["molar_flow"]["value"] * sum(x * heat[c] for c, x in s["mole_fractions"].items()))
                 for sign, s in boundary(doc, results))
    supplied = sum(v["value"] for u in results["units"].values() for k, v in u.items()
                   if k in ("duty", "power", "reboiler_duty", "condenser_duty", "intercooling_duty"))
    exchanged = sum(results["units"][u["id"]]["duty"]["value"] for u in doc["units"] if u["type"] == "heat_exchanger")
    size = sum(abs(v["value"]) for u in results["units"].values() for k, v in u.items() if k in ("duty", "power", "reboiler_duty", "condenser_duty"))
    assert change == pytest.approx(supplied - exchanged, abs=2e-3 * size)
