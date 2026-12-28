"""Per-screen reuse for generated shortcut trees only. No state crosses requests."""

from ..adapter import SimulationResult
from ..adapters.reference import _solve_feed, _solve_shortcut_column, _state_out
from ..models import load
from .sequences import _document, trees


class SeparationStore:
    def __init__(self, fs, problem, thermo):
        self.thermo = thermo
        self.entries = {}
        self.expected = {f"SEQ-{i}": tree for i, tree in enumerate(trees(0, len(problem.components)-1), 1)}
        self.fs = fs
        self.problem = problem

    def estimate(self, candidate):
        """Supply just the fields consumed by screening and utilities, or defer to the adapter."""
        tree = self.expected.get(candidate.id)
        if tree is None or candidate.document != _document(self.fs, self.problem, tree)[0]:
            return None
        fs = load(candidate.document)
        # The generator orders units from feed to products. Only the unit label
        # and identifier are irrelevant in a shortcut calculation.
        inputs = {s.to.unit: s.id for s in fs.streams}
        outputs = {}
        for stream in candidate.document["streams"]:
            source = stream["from"]
            outputs.setdefault(source["unit"], {})[source["port"]] = stream["id"]
        states, values = {}, {}
        for unit in fs.units:
            if unit.type == "product":
                continue
            ports = outputs[unit.id]
            if unit.type == "feed":
                outlets, _ = _solve_feed(unit, {}, ports, self.thermo, fs)
            else:
                feed = states[inputs[unit.id]]
                spec = tuple(sorted((k, v.value, v.unit) for k, v in unit.specs.items()))
                key = (tuple(sorted(unit.options.items())), spec, feed.F, feed.P, feed.T,
                       feed.H, feed.VF, tuple(feed.zs or ()))
                if key not in self.entries:
                    outlets, results = _solve_shortcut_column(unit, {"in": feed}, ports, self.thermo, fs)
                    self.entries[key] = outlets, {k: results[k] for k in (
                        "reboiler_duty", "condenser_duty", "stages", "reflux_ratio")}
                outlets, values[unit.id] = self.entries[key]
            states.update({ports[port]: state for port, state in outlets.items()})
        streams = {name: _state_out(state, self.thermo.ids) for name, state in states.items()}
        results = {"streams": streams, "units": values, "converged": True}
        return SimulationResult(True, {**candidate.document, "results": results})
