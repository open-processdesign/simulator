"""Runtime observation and cancellation of a reference solve."""
from contextvars import ContextVar
from typing import Any, Callable


class SolveCancelled(BaseException):
    """Unwind the solve without treating cancellation as an equipment error."""


class SolveMonitor:
    def __init__(self, stop: Callable[[], bool] | None):
        self.stop = stop
        self.order: dict[str, None] = {}
        self.loops: dict[str, Any] = {}

    def report(self, cancelled: bool):
        return {"order": list(self.order), "loops": [
            {"tears": log.tears, "method": "wegstein_broyden" if log.handed_over else log.method,
             "tolerance": log.tolerance, "limit": log.limit, "passes": log.passes,
             "history": [{"pass": number, "residual": row[0]} for number, row in zip(log.row_passes, log.rows)],
             "start": [{"stream": sid, "temperature": T, "pressure": P, "flow": F}
                       for sid, (T, P, F) in zip(log.tears, log.start)],
             "reason": None if cancelled and log.reason == "unit_failed" else log.reason}
            for log in self.loops.values()
        ]}


active: ContextVar[SolveMonitor | None] = ContextVar("solve_monitor", default=None)


def checkpoint():
    monitor = active.get()
    if monitor and monitor.stop and monitor.stop():
        raise SolveCancelled()


def enter(unit: str):
    checkpoint()
    if monitor := active.get():
        monitor.order[unit] = None


def recycle(log):
    if monitor := active.get():
        monitor.loops[log.tears[0]] = log


def observe(solve, stop):
    monitor = SolveMonitor(stop)
    token = active.set(monitor)
    try:
        checkpoint()
        result = solve()
        checkpoint()
    except SolveCancelled:
        result = {"converged": False, "cancelled": True, "document": {}, "issues": [],
                  "engine": "reference", "engine_version": ""}
    finally:
        active.reset(token)
    return {**result, "diagnostics": monitor.report(result.get("cancelled", False))}
