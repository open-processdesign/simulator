"""All streams as unknowns (T286, T511, T512): exact Jacobians, and the answers of the other ways to solve."""

import copy
import importlib.util
import json
from pathlib import Path

import numpy as np
import pytest

from opd_engine.adapters.reference import _Thermo
from opd_engine.flash_derivatives import flash_derivatives
from opd_engine.models import load
from opd_engine.simultaneous import simultaneous
from opd_engine.unit_equations import EXACT, Equations

ROOT = Path(__file__).parents[2]
EXAMPLES = ROOT / "examples"
STREAMS = {"unknowns": "streams"}
found = importlib.util.spec_from_file_location("large_flowsheets", ROOT / "engine/scripts/large_flowsheets.py")
large = importlib.util.module_from_spec(found)
found.loader.exec_module(large)


def q(value, unit="1"):
    return {"value": value, "unit": unit}


def example(name):
    doc = json.loads((EXAMPLES / name).read_text(encoding="utf-8"))
    return {k: v for k, v in doc.items() if k not in ("results", "study")}


def adjust(doc, *rows):
    ref = lambda text: dict(zip(("kind", "id", "field"), text.split("|")))
    doc = copy.deepcopy(doc)
    doc["study"] = {"adjust": [{"variable": ref(v), "observe": ref(o), "target": q(*target), "lower": low, "upper": high} for v, o, target, low, high in rows]}
    return doc


def errors(answer):
    return [i.code for i in answer["issues"] if i.severity.value == "error"]


COMPONENTS = {"benzene": "71-43-2", "toluene": "108-88-3", "hydrogen": "1333-74-0", "ethanol": "64-17-5", "water": "7732-18-5"}


def chain(package, feeds, *units):
    """Feeds to a mixer, then one unit after the other; what leaves by the second outlet of a unit is a product."""
    ids = list(feeds[0][3])
    doc = {"format": "opd-flowsheet", "version": "0.1", "name": "chain", "components": [{"id": c, "name": c, "cas": COMPONENTS[c]} for c in ids],
           "thermo": {"package": package}, "units": [], "streams": []}

    def link(a, out, b, port, state=None):
        doc["streams"].append({"id": f"S{len(doc['streams']) + 1}", "from": {"unit": a, "port": out}, "to": {"unit": b, "port": port}, **({"state": state} if state else {})})

    doc["units"].append({"id": "M", "type": "mixer"})
    for k, (T, P, F, z) in enumerate(feeds, 1):
        doc["units"].append({"id": f"F{k}", "type": "feed"})
        link(f"F{k}", "out", "M", f"in{k}", {"temperature": q(T, "K"), "pressure": q(P, "Pa"), "molar_flow": q(F, "mol/s"), "mole_fractions": z})
    last = ("M", "out")
    for k, (kind, first, *others) in enumerate(units, 1):
        uid = f"U{k}"
        doc["units"].append({"id": uid, **kind})
        link(*last, uid, "in")
        for port in others:
            doc["units"].append({"id": f"P{k}{port}", "type": "product"})
            link(uid, port, f"P{k}{port}", "in")
        last = (uid, first)
    doc["units"].append({"id": "END", "type": "product"})
    link(*last, "END", "in")
    return doc


GASES = [(310.0, 2.2e6, 3.0, {"hydrogen": 0.6, "benzene": 0.3, "toluene": 0.1}), (400.0, 2e6, 1.0, {"hydrogen": 0.1, "benzene": 0.2, "toluene": 0.7})]
SPIRITS = [(300.0, 2e5, 1.0, {"ethanol": 0.5, "water": 0.5}), (340.0, 2.5e5, 2.0, {"ethanol": 0.1, "water": 0.9})]


@pytest.mark.parametrize("doc", [
    chain("PR", GASES, ({"type": "heater", "specs": {"temperature": q(390, "K"), "pressure_drop": q(5e4, "Pa")}}, "out"),
          ({"type": "valve", "specs": {"pressure": q(1e6, "Pa")}}, "out"), ({"type": "flash", "specs": {"duty": q(-2e4, "W"), "pressure_drop": q(1e4, "Pa")}}, "liquid", "vapor"),
          ({"type": "splitter", "specs": {"split_out1": q(0.3)}}, "out2", "out1"),
          ({"type": "component_splitter", "specs": {"pressure_drop": q(1e4, "Pa")}, "options": {"recoveries": {"hydrogen": 1.0, "benzene": 0.7}}}, "top", "bottom")),
    chain("NRTL", SPIRITS, ({"type": "heater", "specs": {"vapor_fraction": q(0.3), "pressure_drop": q(1e4, "Pa")}}, "out"),
          ({"type": "valve", "specs": {"pressure_drop": q(4e4, "Pa")}}, "out"), ({"type": "flash", "specs": {"vapor_fraction": q(0.5), "pressure": q(1.1e5, "Pa")}}, "vapor", "liquid"),
          ({"type": "heater", "specs": {"duty": q(-1e4, "W")}}, "out")),
], ids=["gases", "spirits"])
def test_exact_derivatives_agree_with_moved_inlets(doc):
    system = Equations(doc)
    states = system.start(1)
    x = system.vector(states, system.values)
    point = system.evaluate(x, states)
    checked = set()
    for uid in system.order:
        kind = system.fs.unit(uid).type
        if kind not in EXACT:
            continue
        exact, moved = system._exact(uid, point), system._moved(uid, x, point, [], [])
        assert exact is not None and exact.keys() == moved.keys(), uid
        checked.add(kind)
        for (out, into), values in exact.items():
            rows = np.array(system.scale[system.place[out]:system.place[out] + system.width])
            columns = np.array(system.scale[system.place[into]:system.place[into] + system.width])
            other = moved[out, into].copy()
            other[:, -1] = values[:, -1]  # the vapour fraction of an inlet is not looked at by these units
            assert np.all(moved[out, into][:, -1] == 0) and np.all(values[:, -1] == 0) or kind == "splitter"
            assert values * columns / rows[:, None] == pytest.approx(other * columns / rows[:, None], abs=2e-4), (uid, into)
    assert len(checked) >= 4


def test_the_whole_jacobian_with_targets():
    doc = adjust(example("hda-recycle-loop.opd.json"), ("unit|SP-1|split_out1", "stream|S9|molar_flow", (300.0, "mol/s"), 0.05, 0.9),
                 ("unit|H-1|temperature", "stream|S5|temperature", (940.0, "K"), 700, 1000), ("unit|H-2|temperature", "unit|C-1|temperature", (317.0, "K"), 290, 330))
    doc["streams"][0]["state"]["pressure"]["value"] *= 0.99  # equal pressures at a mixer have no single derivative
    system = Equations(doc)
    states = system.start(6)
    x = np.array(system.vector(states, system.values))
    J = system.jacobian(list(x), system.evaluate(list(x), states)).toarray()
    first = len(system.tears) * system.width
    for j in range(len(x)):
        if j < first and j % system.width == system.width - 1:
            continue  # vapour fractions sit at 0 or 1
        h = 1e-6 * system.scale[j]
        up, down = x.copy(), x.copy()
        up[j] += h
        if x[j] >= h or j >= first:
            down[j] -= h
        a, b = (np.array(system.evaluate(list(v), states)["r"]) for v in (up, down))
        assert J[:, j] == pytest.approx((a - b) / (up[j] - down[j]) * system.scale[j], abs=2e-3), (system.name(j), j % system.width)


@pytest.mark.parametrize("name", ["hda-recycle-loop.opd.json", "two-stage-co2-membranes.opd.json"])
def test_examples_get_the_same_answer(name):
    doc = example(name)
    whole, cut = simultaneous(doc, STREAMS), simultaneous(doc)
    assert whole["ok"] and whole["values"]["residual"]["value"] < 1e-9 and whole["values"]["gap"]["value"] < 1e-6
    for sid, state in cut["document"]["results"]["streams"].items():
        assert whole["document"]["results"]["streams"][sid]["molar_flow"]["value"] == pytest.approx(state["molar_flow"]["value"], rel=1e-6, abs=1e-9)


def test_coupled_sections_meet_their_exact_answer():
    """Ten sections in one connected loop. The balances are linear, so the answer is known without the engine."""
    doc = large.plant(10)
    whole = simultaneous(doc, STREAMS)
    assert whole["ok"] and whole["values"]["iterations"]["value"] <= 5
    exact = large.exact(10)
    streams = whole["document"]["results"]["streams"]
    for sid, flows in exact.items():
        state = streams[sid]
        assert [state["molar_flow"]["value"] * state["mole_fractions"][c] for c in large.IDS] == pytest.approx([flows[c] for c in large.IDS], rel=1e-7, abs=1e-9)
    # Most units answer with derivatives, so the work grows with the plant and not with its square.
    assert whole["values"]["unit_evaluations"]["value"] < simultaneous(doc)["values"]["unit_evaluations"]["value"] / 2


def test_targets_of_different_units_are_met_together():
    doc = adjust(example("hda-recycle-loop.opd.json"), ("unit|SP-1|split_out1", "stream|S9|molar_flow", (300.0, "mol/s"), 0.05, 0.9),
                 ("unit|H-1|temperature", "stream|S5|temperature", (940.0, "K"), 700, 1000), ("unit|H-2|temperature", "unit|C-1|temperature", (317.0, "K"), 290, 330))
    whole, cut = simultaneous(doc, STREAMS), simultaneous(doc)
    assert whole["ok"] and cut["ok"], (errors(whole), errors(cut))
    for a, b in zip(whole["simultaneous"]["adjusted"], cut["simultaneous"]["adjusted"], strict=True):
        assert a["observed"]["value"] == pytest.approx(a["target"], rel=1e-8)
        assert a["value"]["value"] == pytest.approx(b["value"]["value"], rel=1e-6)


def test_homotopy_search_and_wrong_requests():
    doc = example("hda-recycle-loop.opd.json")
    assert simultaneous(doc, {**STREAMS, "method": "homotopy"})["simultaneous"]["method"] == "homotopy"
    assert len(simultaneous(doc, {**STREAMS, "search": True})["simultaneous"]["states"]) == 1
    assert errors(simultaneous(doc, {"unknowns": "some"})) == ["invalid_option"]
    lost = adjust(doc, ("unit|H-2|temperature", "unit|H-1|temperature", (940.0, "K"), 280, 350))
    answer = simultaneous(lost, STREAMS)
    assert errors(answer) == ["simultaneous_singular"] and answer["issues"][-1].params["items"] == ["H-2.temperature"]


def test_an_input_waits_at_its_limit_while_the_others_move():
    """The duty of the cooler hardly depends on its temperature here, so the first steps run into the limit."""
    doc = adjust(example("hda-recycle-loop.opd.json"), ("unit|SP-1|split_out1", "stream|S9|molar_flow", (300.0, "mol/s"), 0.05, 0.9),
                 ("unit|H-1|temperature", "stream|S5|temperature", (940.0, "K"), 700, 1000), ("unit|H-2|temperature", "unit|H-2|duty", (-1.47e7, "W"), 290, 322))
    answer = simultaneous(doc, {**STREAMS, "method": "newton"})
    assert answer["ok"], errors(answer)
    assert answer["simultaneous"]["adjusted"][2]["observed"]["value"] == pytest.approx(-1.47e7, rel=1e-8)
    assert 290 < answer["simultaneous"]["adjusted"][2]["value"]["value"] < 322


def check_flash(package, flows, T, P, phases):
    """Derivatives of a flash at T, at its enthalpy and at its vapour fraction, against flashes at moved inputs."""
    ids = {"benzene": "71-43-2", "toluene": "108-88-3", "hydrogen": "1333-74-0", "methane": "74-82-8", "water": "7732-18-5", "hexane": "110-54-3"}
    th = _Thermo(load({"format": "opd-flowsheet", "version": "0.1", "name": "f", "components": [{"id": c, "name": c, "cas": ids[c]} for c in flows],
                       "thermo": {"package": package}, "units": [], "streams": []}))
    f = np.array(list(flows.values()))
    n = len(f)

    def flash(feed, P, spec, value):
        F = feed.sum()
        r = th.flash_raw(list(feed / F), P=P, **{spec: value / F if spec == "H" else value})
        present = ([r.gas] if r.gas is not None else []) + list(r.liquids)
        amounts = np.array([b * F * np.array(p.zs) for b, p in zip(r.betas, present)])
        return r, present, np.concatenate([[r.T], amounts.ravel()])

    at = flash(f, P, "T", T)
    assert len(at[1]) == phases
    for spec, value, step in (("T", T, 1e-3), ("H", at[0].H() * f.sum(), 1.0 * f.sum()), ("VF", at[0].betas[0], 1e-4)):
        moved = flash_derivatives(at[1], at[0].betas, f, spec)
        for j in range(n + 2):
            h = np.zeros(n + 2)
            h[j] = 1e-4 * f.sum() if j < n else 10.0 if j == n else step
            if j < n and f[j] < h[j]:
                h[j] = 1e-7 * f.sum()
            base = np.array([*f, P, value])
            low = base - h if j >= n or f[j] >= h[j] else base
            a, b = (flash(v[:n], v[n], spec, v[n + 1])[2] for v in (base + h, low))
            found = np.concatenate([[moved.T[j]], moved.amounts[..., j].ravel()])
            size = np.array([T] + [f.sum()] * (len(found) - 1))
            unit = f.sum() if j < n else base[j]
            assert found * unit / size == pytest.approx((a - b) / (base + h - low)[j] * unit / size, abs=1e-4, rel=1e-4), (spec, j)


def test_derivatives_of_a_flash_with_an_absent_component():
    check_flash("PR", {"hydrogen": 6.0, "methane": 0.0, "benzene": 1.5, "toluene": 0.5}, 320.0, 2e6, 2)


def test_derivatives_of_three_phases():
    check_flash("PR", {"water": 3.0, "hexane": 5.0, "methane": 2.0}, 330.0, 1e6, 3)
