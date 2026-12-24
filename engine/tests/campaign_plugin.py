"""Pytest options of the validation campaign (T539, T541).

    pytest --suite T572                      the tests linked to one calculation in docs/validation_case_plan.csv
    pytest --suite VAL-TH-0001               the test of one planned case
    pytest --check negative                  one kind of check: reference, balance, negative or variation
    pytest --campaign-record FOLDER          write what every test did, for scripts/campaign.py

The record holds, for every test, its outcome and time, the public functions of the engine that it entered and
the kinds of units that it solved. It is taken while the tests run, so a link in it is never a guess from a name.
"""

from __future__ import annotations

import json
import os
import sys
from collections import defaultdict
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "engine" / "scripts"))

import campaign  # noqa: E402

ENGINE = str(ROOT / "engine" / "opd_engine") + os.sep


def pytest_addoption(parser):
    group = parser.getgroup("campaign")
    group.addoption("--suite", action="append", default=[], help="task or case ID of docs/validation_case_plan.csv; may be repeated")
    group.addoption("--check", choices=campaign.CHECKS, help="only tests linked to planned cases of this kind")
    group.addoption("--campaign-record", metavar="FOLDER", help="write the record of this run into FOLDER")


def pytest_configure(config):
    folder = config.getoption("--campaign-record")
    # With xdist the controller runs no test; its workers write one file each.
    if folder and (hasattr(config, "workerinput") or not config.getoption("numprocesses", None)):
        config.pluginmanager.register(Recorder(Path(folder).resolve(), getattr(config, "workerinput", {}).get("workerid", "main")))


def pytest_collection_modifyitems(config, items):
    wanted, check = config.getoption("--suite"), config.getoption("--check")
    if not wanted and not check:
        return
    rows = campaign.read_plan()
    unknown = set(wanted) - {r["task_id"] for r in rows} - {r["case_id"] for r in rows}
    if unknown:
        raise pytest.UsageError(f"not in the campaign plan: {', '.join(sorted(unknown))}")
    links = [campaign.pytest_link(r["reference_fixture"]) for r in rows
             if (not wanted or r["task_id"] in wanted or r["case_id"] in wanted) and (not check or campaign.check_of(r) == check)]
    links = [link for link in links if link]
    chosen = [i for i in items if any(campaign.covers(link, campaign.full_id(i.nodeid)) for link in links)]
    config.hook.pytest_deselected(items=[i for i in items if i not in chosen])
    items[:] = chosen


class Recorder:
    def __init__(self, folder: Path, worker: str):
        self.path = folder / f"{worker}-{os.getpid()}.json"
        self.test: str | None = None
        self.tests: dict[str, dict] = {}
        self.calls: dict[str, set[str]] = defaultdict(set)
        self.imported: set[str] = set()
        self.solved: dict[tuple, set[str]] = defaultdict(set)
        self.outputs: dict[str, set[str]] = defaultdict(set)
        monitoring = sys.monitoring
        monitoring.use_tool_id(monitoring.PROFILER_ID, "opd-campaign")
        monitoring.register_callback(monitoring.PROFILER_ID, monitoring.events.PY_START, self._entered)
        monitoring.set_events(monitoring.PROFILER_ID, monitoring.events.PY_START)
        self._watch_solver()

    def _entered(self, code, _offset):
        if code.co_filename.startswith(ENGINE):
            module = code.co_filename[len(ENGINE):].removesuffix(".py").replace(os.sep, ".").removesuffix(".__init__")
            name = f"{module}:{code.co_qualname}"
            if not self.test or self._loading():
                self.imported.add(name)
            else:
                self.calls[name].add(self.test)
        return sys.monitoring.DISABLE  # once per test is enough; `restart_events` turns it on again

    @staticmethod
    def _loading() -> bool:
        """Is a module of the engine being loaded? A function that only builds a table then is not under test."""
        frame = sys._getframe(2)
        while frame:
            if frame.f_code.co_name == "<module>" and frame.f_code.co_filename.startswith(ENGINE):
                return True
            frame = frame.f_back
        return False

    def _watch_solver(self):
        """Unit types with their set of specifications, the property method and the results they returned."""
        try:
            from opd_engine.adapters import reference
        except ImportError:
            return
        solve, seen = reference.ReferenceAdapter.simulate, self

        def simulate(adapter, doc):
            result = solve(adapter, doc)
            if seen.test and result.converged:
                found = (result.document.get("results") or {}).get("units") or {}
                for unit in doc.get("units", []):
                    package = (unit.get("thermo") or doc.get("thermo") or {}).get("package") or doc["thermo"].get("package")
                    seen.solved[unit["type"], package, tuple(sorted(unit.get("specs") or {}))].add(seen.test)
                    for name in found.get(unit["id"]) or {}:
                        seen.outputs[f"{unit['type']}.{name}"].add(seen.test)
            return result

        reference.ReferenceAdapter.simulate = simulate

        from opd_engine import unit_models
        one = unit_models.solve

        def solve_one(unit, inlets, outs, th, fs, *more):  # tests of the units call it without a flowsheet
            result = one(unit, inlets, outs, th, fs, *more)
            if seen.test:
                seen.solved[unit.type, fs.thermo.package, tuple(sorted(unit.specs))].add(seen.test)
            return result

        unit_models.solve = solve_one
        for kind in unit_models.MODELS:
            reference._SOLVERS[kind] = solve_one

    @pytest.hookimpl(hookwrapper=True)
    def pytest_runtest_protocol(self, item):
        self.test = campaign.full_id(item.nodeid)
        self.tests[self.test] = {"outcome": "passed", "seconds": 0.0}
        sys.monitoring.restart_events()
        yield
        self.test = None

    def pytest_runtest_logreport(self, report):
        entry = self.tests.get(campaign.full_id(report.nodeid))
        if entry is None:
            return
        entry["seconds"] = round(entry["seconds"] + report.duration, 3)
        if report.outcome != "passed" and entry["outcome"] != "failed":
            entry["outcome"] = report.outcome

    def pytest_sessionfinish(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps({
            "tests": self.tests, "calls": {k: sorted(v) for k, v in self.calls.items()}, "imported": sorted(self.imported),
            "solved": [[*k, sorted(v)] for k, v in self.solved.items()],
            "outputs": {k: sorted(v) for k, v in self.outputs.items()}}), encoding="utf-8")
