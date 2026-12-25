"""The forms of the web app against the calculators (D500).

`data/tool_requests.json` is written by `web/src/analysis/models/models.test.tsx` from the definitions of the forms:
their first request and the keys they show. Every one must be answered here by the real calculator."""

import json
from functools import lru_cache
from pathlib import Path

import pytest

from opd_engine.calc import TOOLS
from opd_engine.runtime import simulate, tool_json

CONTRACT = json.loads((Path(__file__).parent / "data" / "tool_requests.json").read_text(encoding="utf-8"))
EXAMPLES = Path(__file__).resolve().parents[2] / "examples"


@lru_cache
def cooler() -> str:
    doc = json.loads((EXAMPLES / "toluene-cooler-shell-and-tube.opd.json").read_text(encoding="utf-8"))
    unit = next(u for u in doc["units"] if u["id"] == "E-101")
    unit.update(options={}, specs={"hot_outlet_temperature": {"value": 320.0, "unit": "K"}})
    solved = simulate(doc)
    assert solved["converged"], solved["issues"]
    return json.dumps(solved["document"])


@lru_cache
def filtered() -> str:
    from test_solids_units import filtered as solved_filter

    return json.dumps(solved_filter())


@lru_cache
def drum() -> str:
    doc = json.loads((EXAMPLES / "flash-drum.opd.json").read_text(encoding="utf-8"))
    return json.dumps(simulate(doc)["document"])


@lru_cache
def membranes() -> str:
    doc = json.loads((EXAMPLES / "two-stage-co2-membranes.opd.json").read_text(encoding="utf-8"))
    return json.dumps(simulate(doc)["document"])


_COOLED, _VAPOUR = (cooler, {"stream": "S3"}), (drum, {"stream": "S2", "start_pressure": 1e5 + 101325, "temperature": 420.0})
_FROZEN = (membranes, {"stream": "S1"})
SOLVED = {"solid_flash": _FROZEN, "gas_hydrate": _FROZEN, "relief_flow": _COOLED, "relief_rating": _COOLED, "rupture_disk": _COOLED, "blowdown": _VAPOUR, "filter_cycle": (filtered, {"unit": "U"}), "double_pipe": (cooler, {"unit": "E-101"}), "phase_change": (cooler, {"stream": "S1"}), "reboiler": (cooler, {"stream": "S1"}), "pressure_network": (cooler, {"stream": "S1"})}  # tool: (document, choice) for the form that takes the flowsheet

#: The process of the tools that need components; the web test calls them a and b.
PROCESS = json.dumps({"components": [{"id": "a", "name": "Benzene", "cas": "71-43-2"}, {"id": "b", "name": "Toluene", "cas": "108-88-3"}], "thermo": {"package": "IDEAL"}})
WITH_PROCESS = {"batch_rectifier", "batch_cycle"}

SEVERAL_SERVICES = {"property_fit", "gas_hydrate", "electrolyte_fit", "electrolyte_flash", "glycol_drying", "solid_flash", "relief_flow", "rupture_disk", "blowdown", "batch_rectifier", "equipment_price", "operating_cost", "polymer_solution", "polymerization", "pipe_transient", "phase_change", "reboiler", "filter_cycle", "adsorption_mixture"}  # their figures depend on a choice; the form opens with one of them


def test_every_calculator_has_a_form():
    assert sorted(entry["tool"] for entry in CONTRACT) == sorted(TOOLS)


@pytest.mark.parametrize(("entry", "request_"), [(e, r) for e in CONTRACT for r in e["requests"]], ids=lambda v: v.get("tool", "form"))
def test_the_form_as_it_opens_gives_an_answer(entry, request_):
    document, source = PROCESS if entry["tool"] in WITH_PROCESS else "null", {}
    if entry["from"] and request_ == entry["requests"][0]:
        build, source = SOLVED[entry["tool"]]
        document = build()
    answer = json.loads(tool_json(entry["tool"], document, json.dumps({**source, **request_})))
    assert answer["ok"], answer["issues"]
    if entry["tool"] not in SEVERAL_SERVICES:
        assert set(entry["values"]) <= set(answer["values"])
        assert set(entry["columns"]) <= set(answer.get("columns", {}))
    if entry["sides"]:
        assert all(set(entry["sides"]) <= set(answer["sides"][side]) for side in ("hot", "cold"))
    assert set(answer["values"]) <= set(entry["values"])  # nothing is calculated and not shown
    texts = json.loads((Path(__file__).resolve().parents[2] / "web" / "locales" / "tools.json").read_text(encoding="utf-8"))["issues"]
    known = json.loads((Path(__file__).resolve().parents[2] / "web" / "locales" / "en.json").read_text(encoding="utf-8"))["issues"]
    assert all(i["code"] in texts or i["code"] in known for i in answer["issues"])


def test_every_issue_of_the_calculators_has_a_text():
    import re

    root = Path(__file__).resolve().parents[2]
    source = "\n".join(p.read_text(encoding="utf-8") for p in (root / "engine" / "opd_engine" / "calc").glob("*.py"))
    used = set(re.findall(r'(?:Problem|warning|note|failed)\(\s*"(\w+)"', source))
    texts = {k for name in ("tools", "en") for k in json.loads((root / "web" / "locales" / f"{name}.json").read_text(encoding="utf-8"))["issues"]}
    assert "solve_first" in used and used <= texts, sorted(used - texts)
