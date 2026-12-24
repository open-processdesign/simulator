import json
import os
import time

from opd_engine import parallel


def _timed_case(case):
    number, delay = case
    time.sleep(delay)
    return {"ok": True, "number": number, "pid": os.getpid()}


def _crashing_case(number):
    if number == 1:
        os._exit(17)
    time.sleep(0.1)
    return {"ok": True, "number": number}


def test_processes_spawn_and_results_keep_input_order():
    results = parallel._map_cases([(7, 0.3), (2, 0), (5, 0.1)], 2, _timed_case)
    assert [row["number"] for row in results] == [7, 2, 5]
    assert all(row["pid"] != os.getpid() for row in results)


def _threads(_):
    return os.environ.get("OPENBLAS_NUM_THREADS")


def test_processes_do_not_compete_for_the_cores(monkeypatch):
    monkeypatch.delenv("OPENBLAS_NUM_THREADS", raising=False)
    assert parallel._map_cases([1, 2], 2, _threads) == ["1", "1"] and "OPENBLAS_NUM_THREADS" not in os.environ
    monkeypatch.setenv("OPENBLAS_NUM_THREADS", "3")
    assert parallel._map_cases([1, 2], 2, _threads) == ["3", "3"]


def test_abrupt_worker_exit_only_fails_its_case():
    results = parallel._map_cases([0, 1, 2], 2, _crashing_case)
    assert [row["ok"] for row in results] == [True, False, True]
    assert results[1]["issues"][0]["code"] == "invalid_study"
    assert [results[i]["number"] for i in (0, 2)] == [0, 2]
    json.dumps(results, allow_nan=False)


def test_serial_and_parallel_reference_cases_are_identical():
    from test_reference_adapter import heater_doc, q

    doc = heater_doc({"temperature": q(330, "K")})
    temperature = {"kind": "unit", "id": "H-1", "field": "temperature"}
    outlet = {"kind": "stream", "id": "S2", "field": "temperature"}
    uncertainty = {"inputs": [{"variable": temperature, "distribution": "uniform", "lower": 325, "upper": 335}],
                   "outputs": [outlet], "samples": 10}
    cases = [{"seed": 123, "uncertainty": uncertainty},
             {"inputs": [{"variable": temperature, "value": 345}]},
             {"inputs": [{"variable": {**temperature, "field": "missing"}, "value": 345}]},
             doc, {"seed": 456, "uncertainty": uncertainty}]
    request = {"document": doc, "cases": cases}
    serial = parallel.run_parallel(request)
    for workers in (2, 3):
        assert parallel.run_parallel({**request, "workers": workers}) == serial
    rows = serial["results"]
    assert [row["ok"] for row in rows] == [True, True, False, True, True]
    assert rows[0]["columns"] != rows[4]["columns"]
    assert rows[1]["document"]["results"]["streams"]["S2"]["temperature"]["value"] == 345
    assert doc["units"][1]["specs"]["temperature"]["value"] == 330
    assert rows[2]["issues"][0]["code"] == "invalid_study"
    json.dumps(serial, allow_nan=False)


def test_unavailable_processes_fall_back_to_serial(monkeypatch):
    def unavailable():
        raise OSError("no processes")

    monkeypatch.setattr(parallel, "_process_context", unavailable)
    cases = [(3, 0), (8, 0)]
    assert parallel._map_cases(cases, 2, _timed_case) == parallel._map_cases(cases, 1, _timed_case)


def test_bad_request_and_one_non_json_case():
    assert not parallel.run_parallel({"cases": [], "workers": False})["ok"]
    result = parallel.run_parallel({"cases": [{"document": {"value": float("nan")}}, None]})
    assert [row["ok"] for row in result["results"]] == [False, False]
    json.dumps(result, allow_nan=False)
