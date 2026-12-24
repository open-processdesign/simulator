"""Run independent reference-engine cases in input order (T295).

`run_parallel({"cases": [...], "document": <optional common OPD document>,
"workers": 2})` accepts OPD documents or cases with an optional `document`
and `inputs` (a list of `{"variable": <StudyVariable>, "value": <SI number>}`).
The overrides use the same input references as Study. With `uncertainty`,
the case runs that uncertainty request on the changed document. An optional
case `seed` overrides the uncertainty request's seed. There is no worker RNG.

The result has `results` in input order, with each case's own `ok` and
`issues`. The optional wall-clock result timestamp is omitted. Uses
multiprocessing's spawn context. A broken process pool
invalidates outstanding futures, so ambiguous cases are retried individually
in fresh processes. This is safe for independent reference-engine studies,
which have no external side effects. Process startup failure uses serial
execution, as does Pyodide or an explicit worker count of one.
"""

from __future__ import annotations

import copy
import json
import math
import os
import sys
from contextlib import contextmanager

from .adapter import Issue, Severity
from .runtime import _issue_dict, _load_engine, simulate


def _failed(detail):
    issue = Issue(Severity.ERROR, "invalid_study", "issues.invalid_study", params={"detail": detail})
    return {"ok": False, "issues": [_issue_dict(issue)]}


def _run_case(payload):
    common, case = payload
    try:
        if not isinstance(case, dict):
            raise ValueError("expected a case object")
        if case.get("format") == "opd-flowsheet":
            case = {"document": case}
        if case.keys() - {"document", "inputs", "uncertainty", "seed"}:
            raise ValueError("unknown case options")
        doc = case.get("document", common)
        if not isinstance(doc, dict):
            raise ValueError("the case requires a document")
        doc = copy.deepcopy(doc)
        inputs = case.get("inputs", [])
        if not isinstance(inputs, list):
            raise ValueError("case inputs must be a list")
        if inputs:
            from .adapters.study import StudyRunner
            from .models import StudyVariable

            seen = set()
            for override in inputs:
                if not isinstance(override, dict) or override.keys() != {"variable", "value"}:
                    raise ValueError("each case input needs a variable and value")
                variable = StudyVariable.model_validate(override["variable"])
                value = override["value"]
                if type(value) not in (int, float) or not math.isfinite(value) or variable.key() in seen:
                    raise ValueError("case inputs require finite values and unique variables")
                StudyRunner._input(doc, variable)["value"] = float(value)
                seen.add(variable.key())
        if "uncertainty" in case:
            from .uncertainty import uncertainty

            request = case["uncertainty"]
            if not isinstance(request, dict):
                raise ValueError("expected an uncertainty request object")
            if "seed" in case:
                if type(case["seed"]) is not int:
                    raise ValueError("case seed must be an integer")
                request = {**request, "seed": case["seed"]}
            result = uncertainty(doc, request, _load_engine("reference"))
            result["issues"] = [_issue_dict(issue) for issue in result["issues"]]
        else:
            result = simulate(doc)
            result["ok"] = result["converged"]
            calculated = result["document"].get("results")
            if isinstance(calculated, dict):
                calculated.pop("timestamp", None)
        json.dumps(result, allow_nan=False)
        return result
    except Exception as exc:
        return _failed(f"{type(exc).__name__}: {exc}")


def _worker_ready():
    return True


def _process_context():
    if sys.platform in {"emscripten", "wasi"}:
        return None
    import multiprocessing

    return multiprocessing.get_context("spawn")


@contextmanager
def _one_thread_each():
    """Processes started here share the cores: matrix routines with a thread per core in each would wait for each other (D492)."""
    name = "OPENBLAS_NUM_THREADS"
    if name in os.environ:
        yield
        return
    os.environ[name] = "1"
    try:
        yield
    finally:
        del os.environ[name]


def _map_cases(payloads, workers, worker):
    if workers == 1 or not payloads:
        return [worker(case) for case in payloads]
    with _one_thread_each():
        return _in_processes(payloads, workers, worker)


def _in_processes(payloads, workers, worker):
    try:
        from concurrent.futures import ProcessPoolExecutor, as_completed
        from concurrent.futures.process import BrokenProcessPool

        context = _process_context()
    except (ImportError, OSError, RuntimeError, ValueError, NotImplementedError):
        context = None
    if context is None:
        return [worker(case) for case in payloads]

    def open_pool(count):
        return ProcessPoolExecutor(max_workers=count, mp_context=context)

    results = [None] * len(payloads)
    ready = False
    try:
        with open_pool(min(workers, len(payloads))) as pool:
            # Detect unsupported process startup before submitting a case.
            ready = pool.submit(_worker_ready).result()
            pending = {}
            for i, payload in enumerate(payloads):
                try:
                    pending[pool.submit(worker, payload)] = i
                except (BrokenProcessPool, OSError, RuntimeError):
                    break
            for future in as_completed(pending):
                i = pending[future]
                try:
                    results[i] = future.result()
                except BrokenProcessPool:
                    continue
                except Exception as exc:
                    results[i] = _failed(f"{type(exc).__name__}: {exc}")
    except (OSError, RuntimeError, ValueError, NotImplementedError):
        if not ready:
            return [worker(case) for case in payloads]

    for i, result in enumerate(results):
        if result is not None:
            continue
        # The pool cannot identify which of its outstanding cases crashed.
        # Isolate each retry so a second crash cannot cancel another case.
        started = False
        try:
            with open_pool(1) as pool:
                started = pool.submit(_worker_ready).result()
                results[i] = pool.submit(worker, payloads[i]).result()
        except BrokenProcessPool:
            results[i] = _failed("the case worker exited unexpectedly" if started else "the case worker could not start")
        except Exception as exc:
            results[i] = _failed(f"{type(exc).__name__}: {exc}")
    return results


def run_parallel(request: dict) -> dict:
    """Run a batch of deterministic cases and preserve failures in their slots."""
    if not isinstance(request, dict) or request.keys() - {"cases", "document", "workers"}:
        return {**_failed("expected cases and optional document and workers"), "results": []}
    cases, common, workers = request.get("cases"), request.get("document"), request.get("workers", 1)
    if not isinstance(cases, list) or type(workers) is not int or not 1 <= workers <= 61:
        return {**_failed("cases must be a list and workers an integer from 1 to 61"), "results": []}
    try:
        if common is not None and not isinstance(common, dict):
            raise ValueError("the common document must be an object")
        json.dumps(common, allow_nan=False)
    except (TypeError, ValueError, OverflowError, RecursionError) as exc:
        return {**_failed(str(exc)), "results": []}

    results, ready, payloads = [None] * len(cases), [], []
    for i, case in enumerate(cases):
        try:
            json.dumps(case, allow_nan=False)
            ready.append(i)
            payloads.append((common, case))
        except (TypeError, ValueError, OverflowError, RecursionError) as exc:
            results[i] = _failed(str(exc))
    for i, result in zip(ready, _map_cases(payloads, workers, _run_case)):
        results[i] = result
    return {"ok": all(result["ok"] for result in results), "results": results, "issues": []}
