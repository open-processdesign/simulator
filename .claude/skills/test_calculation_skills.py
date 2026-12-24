"""The scripts of add-calculation, validate-calculation and stress-flowsheet find what they promise to find."""

import copy
import importlib.util
import json
import math
import random
import time
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]


def script(path):
    spec = importlib.util.spec_from_file_location(Path(path).stem, HERE / path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


check, mutate, stress = (script(p) for p in ("add-calculation/check.py", "validate-calculation/mutate.py", "stress-flowsheet/stress.py"))
FLASH = json.loads((ROOT / "examples" / "flash-drum.opd.json").read_text(encoding="utf-8"))


def missing(found):
    return [text for kind, text in found if kind == "missing"]


# --- check.py


def test_a_finished_module_has_nothing_missing():
    from opd_engine.runtime import cooling_tower_json

    request = {"water_flow": 1000, "hot_water_temperature": 313.15, "cold_water_temperature": 303.15, "wet_bulb_temperature": 298.15}
    assert missing(check.file_findings("cooling_tower")) == []
    assert missing(check.input_findings(check.limited(lambda r: json.loads(cooling_tower_json(json.dumps(r)))), request)) == []


def test_an_unfinished_module_is_reported(tmp_path, monkeypatch):
    for folder in ("engine/opd_engine", "engine/tests", "web/locales", "web/src/engine", "docs", "validation"):
        (tmp_path / folder).mkdir(parents=True)
    for lang in ("en", "tr"):
        (tmp_path / f"web/locales/{lang}.json").write_text('{"issues": {"known": "x"}}')
    for name in ("docs/VALIDATION.md", "docs/engine-requests.md", "web/src/engine/bootstrap.ts"):
        (tmp_path / name).write_text("")
    (tmp_path / "engine/opd_engine/tower.py").write_text(
        '"""From https://www.scribd.com/document/1 ."""\nraise DiagramError("known")\nraise DiagramError("new_code")\n')
    (tmp_path / "engine/opd_engine/runtime.py").write_text(
        "def tower(request):\n    from . import tower\n\ndef tower_json(text):\n    return tower(text)\n")
    monkeypatch.setattr(check, "ROOT", tmp_path)
    monkeypatch.setattr(check, "ENGINE", tmp_path / "engine/opd_engine")
    text = "\n".join(missing(check.file_findings("tower")))
    assert all(part in text for part in ("scribd", "issues.new_code in web/locales/en.json", "locales/tr.json", "no test", "tower_json"))
    assert "issues.known" not in text


@pytest.mark.parametrize(("calculate", "complaint"), [
    (lambda x: {"value": 1 / x}, "no `ok` and `issues`|no `ok` answer"),
    (lambda x: {"ok": True, "issues": [], "value": 1 / x}, "ZeroDivisionError"),
    (lambda x: {"ok": True, "issues": [], "value": math.inf if x == 0 else x}, "nan or inf"),
    (lambda x: {"ok": x == 2, "issues": []}, "refused without an error"),
])
def test_bad_answers_are_reported(calculate, complaint):
    import re

    assert re.search(complaint, "\n".join(missing(check.input_findings(lambda r: calculate(r["x"]), {"x": 2}))))


def test_a_call_that_never_ends_is_reported(monkeypatch):
    monkeypatch.setattr(check, "SECONDS", 1)
    with pytest.raises(TimeoutError):
        check.limited(lambda _: time.sleep(5))({})


# --- mutate.py


def test_numbers_are_changed_in_place():
    source = 'A = {"µ": 0.5}  # 7\nB = -3\nC = x**2\n'
    places = mutate.literals(source)
    assert [p[3] for p in places] == [0.5, 3]
    assert mutate.changed(source, places[0], 0.1) == source.replace("0.5", "0.55")
    assert mutate.changed(source, places[1], 0.05) == source.replace("-3", "-4")


def test_a_constant_that_no_test_checks_is_found(tmp_path, monkeypatch):
    (tmp_path / "engine/opd_engine").mkdir(parents=True)
    (tmp_path / "engine/tests").mkdir()
    (tmp_path / "engine/opd_engine/__init__.py").write_text("")
    module = tmp_path / "engine/opd_engine/tower.py"
    module.write_text("CHECKED = 4.186\nREPEATED = 9.81\n")
    (tmp_path / "engine/tests/test_tower.py").write_text(
        "from opd_engine import tower\ndef test():\n    assert tower.CHECKED == 4.186 and tower.REPEATED == tower.REPEATED\n")
    monkeypatch.setattr(mutate, "ROOT", tmp_path)
    before = module.read_text()
    missed, tried, _ = mutate.survivors("tower", ["test_tower.py"], 0.05, 60, 0, 2)
    assert [p[3] for p in missed] == [9.81] and len(tried) == 2
    assert module.read_text() == before


# --- stress.py


def test_a_sound_flowsheet_passes():
    result = stress.stress(FLASH, runs=2, spread=0.05, seed=0)
    assert result["solved"] and result["scaled"] and result["broken"] == []


def test_defects_and_differences_are_seen():
    answer = stress.solve(FLASH)
    assert stress.defects(answer) == [] and stress.differences(answer, answer) == []
    bad = copy.deepcopy(answer)
    s = bad["document"]["results"]["streams"]["S2"]
    s["temperature"]["value"] += 1
    s["molar_flow"]["value"] = math.nan
    assert any("nan" in d for d in stress.defects(bad))
    assert any("temperature" in d for d in stress.differences(answer, bad))
    s["molar_flow"]["value"] = -1.0
    assert "S2: negative flow" in stress.defects(bad)


def test_changed_documents():
    rng = random.Random(0)
    new = stress.disturbed(FLASH, rng, 0.1)
    old, state = (next(s for s in d["streams"] if s["id"] == "S1")["state"] for d in (FLASH, new))
    assert state != old and sum(state["mole_fractions"].values()) == pytest.approx(1)
    assert stress.scaled(FLASH, 2)["streams"][0]["state"]["molar_flow"]["value"] == 2 * old["molar_flow"]["value"]
    rated = json.loads((ROOT / "examples" / "toluene-cooler-shell-and-tube.opd.json").read_text(encoding="utf-8"))
    assert stress.scaled(rated, 2) is None


def test_an_exception_of_the_engine_is_broken(monkeypatch):
    solve = stress.solve
    monkeypatch.setattr(stress, "solve", lambda doc, method=None: solve(doc) if doc["components"][0]["id"] == "benzene" else 1 / 0)
    assert any("ZeroDivisionError" in what for _, what, _ in stress.stress(FLASH, 0, 0.1, 0)["broken"])
