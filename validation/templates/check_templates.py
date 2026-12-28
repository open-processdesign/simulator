"""T1533 gate for the saved template points and declared range endpoints."""

import csv
from collections import Counter
from copy import deepcopy
from math import isclose, isfinite
from pathlib import Path
from time import perf_counter

from opd_engine.runtime import benchmark, simulate
from opd_engine.templates.metadata import Template

from replay import ROOT, linked_cases, projects, read

HERE = Path(__file__).resolve().parent
D961 = "DECISIONS.md#D961"


def endpoints(template, doc):
    capacity_inputs = [v for v in template.variables if v.limits and v.limits.source == D961
                       and v.field == "molar_flow"]
    if capacity_inputs:
        primary = next(v for v in capacity_inputs if v.id == "S1")
        base = primary.value(doc)
        for linked in capacity_inputs:
            ratio = linked.value(doc) / base
            for bound in ("lower", "upper"):
                if not isclose(getattr(linked.limits, bound), getattr(primary.limits, bound) * ratio):
                    raise ValueError(f"{template.example}: inconsistent D961 capacity bound for {linked.id}")
    for variable in template.variables:
        limits = variable.limits
        if limits is None:
            continue
        capacity = limits.source == D961 and variable.field == "molar_flow"
        if capacity and variable.id != "S1":
            # The additional D961 feed limits describe the same capacity axis.
            continue
        saved = variable.value(doc)
        for bound in dict.fromkeys((limits.lower, limits.upper)):
            if bound == saved:
                continue
            changed = deepcopy(doc)
            group = "state" if variable.kind == "stream" else "specs"
            owner = next(item for item in changed[variable.kind + "s"] if item["id"] == variable.id)
            if capacity:
                for stream in changed["streams"]:
                    flow = stream.get("state", {}).get("molar_flow")
                    if flow is not None:
                        flow["value"] *= bound / saved
            else:
                owner[group][variable.field]["value"] = bound
            label = f"{variable.id}.{variable.field}={bound!r}"
            if variable.unit != "1":
                label += f" {variable.unit}"
            if capacity:
                label += " (all saved flows scaled together)"
            is_open = limits.source == D961 and (
                (capacity and bound == 0)
                or (variable.field == "hk_recovery" and bound in (0, 1))
                or (variable.field == "reflux_ratio_factor" and bound == 1)
            )
            yield label, changed, is_open


def solve(doc):
    doc = {key: value for key, value in doc.items() if key != "results"}
    result = simulate(doc)
    errors = [f"{i['code']} {i['params']}" for i in result["issues"] if i["severity"] == "error"]
    outputs = result["document"].get("results") or {}
    if result["converged"] and not errors and outputs.get("streams") and "units" in outputs:
        return None
    return "; ".join(errors) or "No converged stream and unit results"


def gap_records(template):
    path = template.evidence.replay if template.evidence else None
    path = ROOT / (path or f"validation/templates/{template.category}.csv")
    if not path.is_file():
        return []
    with path.open(encoding="utf-8", newline="") as file:
        return [row for row in csv.DictReader(file) if row["status"] == "gap"]


def known_gap(case_id, row, records):
    deviation = row["deviation"]
    if row["status"] != "gap" or deviation is None or not isfinite(deviation):
        return False
    matches = [
        record for record in records
        if (record["case"], record["path"], record["unit"]) == (case_id, row["path"], row["unit"])
        and record.get("measurement", row["label"]["en"]) == row["label"]["en"]
        and float(record["reference"]) == row["reference"]
        and record["absolute"] == str(row["absolute"])
        and float(record["tolerance"]) == row["tolerance"]
    ]
    if len(matches) != 1:
        return False
    previous = abs(float(matches[0]["deviation"]))
    return isfinite(previous) and (
        abs(deviation) <= previous or isclose(abs(deviation), previous, rel_tol=1e-9, abs_tol=1e-12)
    )


def check(answers=None):
    """An existing benchmark answer also proves convergence at its input."""
    started = perf_counter()
    answers = {} if answers is None else answers
    counts, measurements = Counter(), Counter()
    findings, failures = [], []
    open_boundaries = read(HERE / "open-boundaries.json")
    for path, meta, doc in projects():
        name = path.relative_to(ROOT / "examples").as_posix().removesuffix(".template.json")
        template = Template.model_validate(meta)
        counts["templates"] += 1
        counts["no range"] += not any(v.limits is not None for v in template.variables)
        counts["no reference"] += not template.cases
        saved_checks = []
        records = gap_records(template) if template.cases else []
        for source, case in linked_cases(meta, doc):
            answer = answers[source] if source in answers else benchmark(doc, case)
            if case["kind"] == "flowsheet" and case.get("package", doc["thermo"]["package"]) == doc["thermo"]["package"]:
                saved_checks.append(answer)
            if answer["error"]:
                failures.append(f"{name} / {case['id']}: {answer['error']}")
                continue
            for row in answer["rows"]:
                if row["status"] == "pass":
                    measurements["passed"] += 1
                    continue
                status = "failed"
                if known_gap(case["id"], row, records):
                    status = "recorded gap"
                measurements[status] += 1
                basis = row["unit"] if row["absolute"] else "relative"
                detail = (f"{name} / {case['id']} / {row['label']['en']}: {status}, "
                          f"deviation {row['deviation']!r}, limit {row['tolerance']:g} ({basis})")
                if status == "recorded gap":
                    findings.append(f"{detail}. {row['gap']['en']}")
                else:
                    failures.append(detail)

        def record(point, error, is_open=False):
            if error is None:
                counts["solved"] += 1
            else:
                counts["failed"] += 1
                key = f"{name} / {point}"
                if is_open and open_boundaries.get(key) == error:
                    counts["open boundary"] += 1
                    findings.append(f"{key}: {error} (documented open boundary)")
                else:
                    failures.append(f"{key}: {error}")

        saved_error = next((result["error"] for result in saved_checks if result["error"]), None)
        record("saved point", saved_error if saved_checks else solve(doc))
        for point, changed, is_open in endpoints(template, doc):
            counts["endpoints"] += 1
            record(point, solve(changed), is_open)

    return counts, measurements, findings, failures, perf_counter() - started


def main(report=False):
    answers = {}
    benchmark_failed = False
    if report:
        from opd_engine.__main__ import benchmark_markdown, changes_markdown, errors_markdown, run_benchmarks

        folder = str(ROOT / "validation")
        runs = run_benchmarks(folder)
        print(benchmark_markdown(runs))
        print("\n### Errors by kind of evidence\n\n" + errors_markdown(runs))
        print("\n" + changes_markdown(folder, runs))
        answers = {f"validation/{case['id']}.case.json": answer for case, answer in runs}
        benchmark_failed = any(answer["status"] == "fail" for answer in answers.values())
    counts, measurements, findings, failures, seconds = check(answers)
    print(f"\n### Template replay ({seconds:.2f} s)\n")
    print("| Templates | No range | No linked reference | Endpoints | Solved points | Failed points | Open boundaries |")
    print("|---:|---:|---:|---:|---:|---:|---:|")
    keys = ("templates", "no range", "no reference", "endpoints", "solved", "failed", "open boundary")
    print("| " + " | ".join(str(counts[key]) for key in keys) + " |")
    print(f"\nMeasurements: {measurements['passed']} passed, {measurements['recorded gap']} recorded gaps, "
          f"{measurements['failed']} failed.\n")
    for line in findings:
        print(f"- {line}")
    for line in failures:
        print(f"- **Failure** {line}")
    return int(bool(benchmark_failed or failures))
