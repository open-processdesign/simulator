"""Files saved with earlier releases still open and give the results they gave then (T1029, docs/FILE_FORMAT.md)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from opd_engine import migrate, runtime
from opd_engine.models import load

pytest.importorskip("thermo")

KEPT = Path(__file__).parent / "saved_files"
FILES = sorted(KEPT.glob("*/*.opd.json"))
SCHEMA = json.loads((Path(__file__).parents[2] / "schema" / "flowsheet.schema.json").read_text(encoding="utf-8"))

#: Kept results that a later correction of the engine changed on purpose: {"release/file": "decision and reason"}.
CORRECTED: dict[str, str] = {
    name: "D660: heat capacity and heat of vaporization of liquids from their own data, not from an ideal gas"
    for name in ("0.1.0/dme-unit-200-validation.opd.json", "0.1.0/methanol-water-column-nrtl.opd.json", "0.1.0/mtbe-liquid-equilibrium.opd.json",
                 "0.1.0/steam-vaporizer-zones.opd.json", "0.1.0/toluene-cooler-shell-and-tube.opd.json",
                 "2026-12-24/ethanol-extractive-distillation.opd.json")} | {
    name: "D740: heat capacities of hot gases from TRC, NASA or Shomate above the range of the reference equation of state"
    for name in ("0.1.0/cumene-unit-800-validation.opd.json", "0.1.0/ethane-cracking-pfr.opd.json", "0.1.0/hda-benzene-plant-template.opd.json",
                 "0.1.0/hda-recycle-loop.opd.json", "0.1.0/water-gas-shift-equilibrium.opd.json", "0.1.1/hda-chemcad-validation.opd.json",
                 "0.1.2/hda-chemcad-validation.opd.json", "2026-12-24/cumene-unit-800-validation.opd.json", "2026-12-24/hda-chemcad-validation.opd.json")} | {
    name: "D701 and D761: density of liquids between 0.9 Tc and Tc; liquid reflux of a shortcut column with a distillate that is partly vapour"
    for name in ("2026-12-24-2/cumene-unit-800-validation.opd.json", "2026-12-24-2/dme-unit-200-validation.opd.json",
                 "2026-12-24-2/hda-chemcad-validation.opd.json")}

#: Quantities that a correction changed while everything else stays: D662, effect of pressure on density and viscosity of streams
#: (density of compressed liquids up to 0.7 %, viscosity of gases under pressure up to 15 %).
TRANSPORT: dict[str, frozenset[str]] = {
    name: frozenset({"density", "volumetric_flow", "viscosity"})
    for name in ("2026-12-24/cumene-unit-800-validation.opd.json", "2026-12-24/hda-chemcad-validation.opd.json")}
TRANSPORT |= {f"2026-12-24-2/{name}.opd.json": frozenset({"viscosity"})  # D432: viscosity of liquids and their mixtures from measurements
              for name in ("dme-unit-200-validation", "ethanol-extractive-distillation", "methanol-water-column-nrtl", "mtbe-liquid-equilibrium")}

#: Results kept with the last digits of an older flash: `thermo` stops when the fugacities agree within about 1e-6, the engine now goes on to 1e-13 (D452).
#: The vapour fractions there differ by less than 1e-7, which is more than 1e-6 of a small one.
OLD_DIGITS = {"2026-12-24-2/dme-unit-200-validation.opd.json": 1e-5}

#: Smallest size to which a difference is compared: noise around zero is not a changed result.
FLOOR = {"W": 1.0, "Pa": 1.0, "K": 1.0, "mol/s": 1e-6}


def name(path: Path) -> str:
    return f"{path.parent.name}/{path.name}"


@pytest.fixture(scope="module", params=FILES, ids=name)
def kept(request):
    return name(request.param), json.loads(request.param.read_text(encoding="utf-8"))


def test_every_release_is_there():
    assert {p.parent.name for p in FILES} >= {"0.1.0", "0.1.1", "0.1.2"}  # 0.1.3 had the files of 0.1.2


def test_opens_unchanged(kept):
    _, record = kept
    assert load(record["file"]).to_dict() == record["file"]


def test_same_result(kept):
    """With the interaction parameters of that time: a better data bank may change a result, the engine may not."""
    key, record = kept
    if key in CORRECTED:
        pytest.skip(CORRECTED[key])
    doc = json.loads(json.dumps(record["file"]))
    doc["thermo"]["binary_parameters"] = [{**p, "source": "user"} for p in record["binary_parameters"]]
    run = runtime.simulate(doc)
    assert run["converged"]
    results = run["document"]["results"]
    wrong = []
    for part in ("streams", "units"):
        for item, values in record[part].items():
            for quantity, then in values.items():
                if part == "streams" and quantity in TRANSPORT.get(key, ()):
                    continue
                now = results[part][item].get(quantity)
                if quantity == "mole_fractions":
                    pairs = [(f"{quantity}.{c}", x, now[c], 1e-6) for c, x in then.items()]
                elif "value" in then:
                    assert now and now["unit"] == then["unit"], (item, quantity)
                    pairs = [(quantity, then["value"], now["value"], FLOOR.get(then["unit"], 1e-3))]
                else:
                    continue
                wrong += [(item, q, a, b) for q, a, b, floor in pairs if abs(a - b) > OLD_DIGITS.get(key, 1e-6) * max(abs(a), floor)]
    assert not wrong


def test_opens_with_the_present_data(kept):
    """As a user opens it: the parameters come from the present data bank."""
    _, record = kept
    run = runtime.simulate(record["file"])
    assert run["converged"], [i for i in run["issues"] if i["severity"] == "error"]


def _resolved(node: dict, root: dict) -> dict:
    while "$ref" in node:
        ref = root
        for part in node["$ref"].removeprefix("#/").split("/"):
            ref = ref[part]
        node = {**ref, **{k: v for k, v in node.items() if k != "$ref"}}
    return node


def _lost(old: dict, new: dict, roots: tuple[dict, dict], at: str = "", depth: int = 0) -> list[str]:
    """What the old schema allowed and the new one does not."""
    if depth > 12:  # results and subflowsheets refer to themselves
        return []
    old, new = _resolved(old, roots[0]), _resolved(new, roots[1])
    lost = []
    if "const" in old and new.get("const", old["const"]) != old["const"]:
        lost.append(f"{at}: value {old['const']}")
    if "enum" in new:
        lost += [f"{at}: value {v}" for v in old.get("enum", []) if v not in new["enum"]]
    lost += [f"{at}: now needs {k}" for k in new.get("required", []) if k not in old.get("required", [])]
    for key, value in old.get("properties", {}).items():
        if key in new.get("properties", {}):
            lost += _lost(value, new["properties"][key], roots, f"{at}/{key}", depth + 1)
        elif new.get("additionalProperties") is False:
            lost.append(f"{at}/{key}: gone")
    for key in ("items", "additionalProperties"):
        if isinstance(old.get(key), dict) and isinstance(new.get(key), dict):
            lost += _lost(old[key], new[key], roots, f"{at}/{key}", depth + 1)
    return lost


@pytest.mark.parametrize("path", sorted(KEPT.glob("*/schema.json")), ids=lambda p: p.parent.name)
def test_format_only_grows(path):
    """Without a new version number, a field or value of an earlier release may not go away or become required."""
    old = json.loads(path.read_text(encoding="utf-8"))
    assert _lost(old, SCHEMA, (old, SCHEMA)) == []


def test_the_schema_check_notices_a_loss():
    changed = json.loads(json.dumps(SCHEMA))
    del changed["properties"]["layout"]
    changed["properties"]["units"]["items"]["required"].append("label")
    assert _lost(SCHEMA, changed, (SCHEMA, changed)) == ["/units/items: now needs label", "/layout: gone"]


def test_steps_run_one_after_the_other(monkeypatch):
    old = {"format": "opd-flowsheet", "version": "0.0a", "title": "x", "components": [], "units": [], "streams": [], "method": "PR"}
    monkeypatch.setitem(migrate.STEPS, "0.0a", ("0.0b", lambda d: {"name": d.pop("title"), **d}))
    monkeypatch.setitem(migrate.STEPS, "0.0b", (migrate.FORMAT_VERSION, lambda d: {"thermo": {"package": d.pop("method")}, **d}))
    assert load(json.dumps(old)).name == "x"
    assert old["title"] == "x"


def test_an_unknown_version_is_refused():
    with pytest.raises(ValueError, match="version"):
        load({"format": "opd-flowsheet", "version": "9.0", "name": "x", "components": [], "units": [], "streams": [], "thermo": {"package": "PR"}})
