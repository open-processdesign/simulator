"""Plant data: time stamps, tag mapping, averages and comparison with the run (T321)."""

from __future__ import annotations

import copy
import json
import math
import random
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from opd_engine.plant_data import UNITS, average, parse_time, parse_value
from opd_engine.runtime import plant_data, plant_data_json

ROOT = Path(__file__).resolve().parents[2]


def q(v, u):
    return {"value": v, "unit": u}


DOC = {"components": [{"id": "water", "cas": "7732-18-5"}], "units": [{"id": "F", "type": "feed"}, {"id": "H-1", "type": "heater"}],
       "streams": [{"id": "S1", "from": {"unit": "F", "port": "out"}, "to": {"unit": "H-1", "port": "in"}}],
       "results": {"converged": True, "units": {"H-1": {"duty": q(2.0e6, "W")}},
                   "streams": {"S1": {"temperature": q(350.0, "K"), "pressure": q(5e5, "Pa"), "mass_flow": q(10.0, "kg/s"), "mole_fractions": {"water": 1.0}}}}}
FLOW = {"tag": "FI-101", "kind": "stream", "id": "S1", "quantity": "mass_flow", "unit": "t/h"}


def codes(result):
    return [i["code"] for i in result["issues"]]


def utc(*args):
    return datetime(*args, tzinfo=timezone.utc).timestamp()


def ask(times, values, mapping=FLOW, **more):
    return plant_data(DOC, {"time": times, "tags": {mapping["tag"]: values}, "mapping": [mapping], "utc_offset": 180, **more})


@pytest.mark.parametrize("text, expected", [
    ("2026-12-24T10:00:00+03:00", utc(2026, 12, 24, 7)), ("2026-12-24T07:00:00Z", utc(2026, 12, 24, 7)), ("2026-12-24 10:00", utc(2026, 12, 24, 7)),
    ("24.12.2026 10:00:30", utc(2026, 12, 24, 7, 0, 30)), ("24/12/2026 10:00", utc(2026, 12, 24, 7)), ("2026-12-24", utc(2026, 12, 23, 21)),
    ("2026-12-24T10:00:00.250+0300", utc(2026, 12, 24, 7) + 0.25), ("24/12/2026 1:05 PM", utc(2026, 12, 24, 10, 5)), ("24/12/2026 12:00 AM", utc(2026, 12, 23, 21)),
    ("2026-12-23T23:30:00-05:30", utc(2026, 12, 24, 5)),
])
def test_time_stamps(text, expected):
    assert parse_time(text, 180, "dmy")[0] == pytest.approx(expected, abs=1e-6)


@pytest.mark.parametrize("text", ["", "10:00", "2026-13-01 10:00", "31.02.2026", "2026-12-24 25:00", "2026-12-24 10h", "13/13/2026", "24/12/2026 13:00 PM"])
def test_bad_time_stamps(text):
    with pytest.raises(ValueError):
        parse_time(text, 0, "dmy")


def test_the_order_of_slashed_dates_is_found_or_asked_for():
    values = ["36", "36", "36"]
    day_first = ask(["11/12/2026 10:00", "12/12/2026 10:00", "13/12/2026 10:00"], values)
    assert day_first["plant"]["date_order"] == "dmy" and day_first["plant"]["start"].startswith("2026-12-11T10:00")
    assert ask(["12/13/2026", "12/14/2026", "12/15/2026"], values)["plant"]["date_order"] == "mdy"
    unclear = ["01/02/2026 10:00", "01/02/2026 11:00", "01/02/2026 12:00"]
    assert codes(ask(unclear, values)) == ["plant_date_order"]
    assert ask(unclear, values, date_order="mdy")["plant"]["start"].startswith("2026-01-02")


def test_values_with_commas_and_bad_readings():
    assert [parse_value(v) for v in ("1,5", " 2.5e3 ", 7, "-.5", "Bad", "", None, "NaN", math.inf, True, "1.234,5")] == \
        [1.5, 2500.0, 7.0, -0.5, None, None, None, None, None, None, None]


def test_time_weighted_mean_by_hand():
    # 0 to 10 s at 1 -> 3, 10 to 40 s at 3 -> 3: linear (2*10 + 3*30)/40; held (1*10 + 3*30)/40.
    ts, xs = [0.0, 10.0, 40.0], [1.0, 3.0, 3.0]
    assert average(ts, xs, 0, 40, 100, False) == pytest.approx((2.75, 40))
    assert average(ts, xs, 0, 40, 100, True) == pytest.approx((2.5, 40))
    assert average(ts, xs, 5, 10, 100, False) == pytest.approx((2.5, 5))  # clipped window: from 2 to 3
    assert average(ts, xs, 0, 40, 20, False) == pytest.approx((2.0, 10))  # the long interval is a gap


def test_comparison_with_the_run_in_si():
    start = datetime(2026, 12, 24, 10, 0)
    times = [(start + timedelta(minutes=k)).isoformat(" ") for k in range(60)]
    flow = [f"{36.36 + 0.2 * math.sin(k):.4f}".replace(".", ",") for k in range(60)]
    temperature = [77.0 + 0.1 * (-1) ** k for k in range(60)]
    flow[7] = "Bad"
    r = plant_data(DOC, {"time": times, "tags": {"FI-101": flow, "TI-1": temperature, "PI-1": [4.0] * 60, "JI-1": [1.9] * 60, "spare": ["x"] * 60},
                         "utc_offset": 180, "mapping": [FLOW, {"tag": "TI-1", "kind": "stream", "id": "S1", "quantity": "temperature", "unit": "degC"},
                                                        {"tag": "PI-1", "kind": "stream", "id": "S1", "quantity": "pressure", "unit": "barg"},
                                                        {"tag": "JI-1", "kind": "unit", "id": "H-1", "quantity": "duty", "unit": "MW"}]})
    assert r["ok"] and not codes(r)
    flow_row, temp, pressure, duty = r["plant"]["tags"]
    assert flow_row["bad"] == 1 and flow_row["readings"] == 59 and flow_row["coverage"] == pytest.approx(1.0)
    assert flow_row["mean"]["value"] == pytest.approx(10.1, rel=1e-3) and flow_row["difference"]["value"] == pytest.approx(0.1, rel=0.05)
    assert flow_row["steady"] and not flow_row["agrees"]  # 0.1 kg/s against twice 0.04 kg/s
    assert temp["mean"]["value"] == pytest.approx(350.15) and temp["agrees"]
    assert pressure["mean"]["value"] == pytest.approx(4e5 + 101325) and not pressure["agrees"]
    assert duty["difference"]["value"] == pytest.approx(-1e5)
    assert r["plant"]["start"] == "2026-12-24T10:00:00+03:00" and len(r["plant"]["series"]["TI-1"]["time"]) == 60


def test_unsorted_duplicate_and_stepping_back():
    falling = ask(["2026-12-24 12:00", "2026-12-24 11:00", "2026-12-24 10:00"], [38, 37, 36])
    assert not codes(falling) and falling["plant"]["series"]["FI-101"]["value"] == pytest.approx([10.0, 37 / 3.6, 38 / 3.6])
    # Clocks set back: 02:30 comes after 02:50 without an offset.
    autumn = [f"2026-10-25 {t}" for t in ("02:10", "02:30", "02:50", "02:10", "02:30", "03:10")]
    assert codes(ask(autumn, [36] * 6)) == ["plant_time_order", "plant_duplicates"]
    marked = [f"2026-10-25T{t}" for t in ("02:10+02:00", "02:50+02:00", "02:10+01:00", "02:50+01:00")]
    clean = ask(marked, [36] * 4)
    assert not codes(clean) and clean["plant"]["own_offsets"] == 4


def test_window_gaps_and_coverage():
    times = [f"2026-12-24 10:{m:02d}" for m in (0, 1, 2, 3, 4, 34, 35, 36, 37, 38)]
    r = ask(times, [36] * 10)
    assert codes(r) == ["plant_coverage"] and r["plant"]["tags"][0]["coverage"] == pytest.approx(8 / 38)
    part = ask(times, [36] * 5 + [72] * 5, start="2026-12-24 10:34", end="2026-12-24 10:38")
    assert not codes(part) and part["plant"]["tags"][0]["mean"]["value"] == pytest.approx(20.0)
    assert codes(ask(times, [36] * 10, start="2027-01-01")) == ["plant_window"]
    assert codes(ask(times, ["Bad"] * 10)) == ["plant_no_data"]


def test_drift_against_scatter():
    rng = random.Random(3)
    times = [(datetime(2026, 12, 24) + timedelta(minutes=k)).isoformat() for k in range(200)]
    noise = [36 + rng.gauss(0, 0.3) for _ in range(200)]
    assert ask(times, noise)["plant"]["tags"][0]["steady"]
    ramp = ask(times, [x + 0.01 * k for k, x in enumerate(noise)])
    assert codes(ramp) == ["plant_not_steady"]
    assert ramp["plant"]["tags"][0]["drift"]["value"] == pytest.approx(0.01 * 199 / 3.6, rel=0.15)


def test_bad_requests_are_named():
    times = ["2026-12-24 10:00", "2026-12-24 10:01", "2026-12-24 10:02"]
    for change, code in [({"quantity": "colour"}, "invalid_option"), ({"id": "S9"}, "plant_unknown_target"), ({"unit": "bar"}, "plant_unit"),
                         ({"unit": "furlong"}, "plant_unit"), ({"quantity": "mole_fraction", "unit": "%"}, "plant_unknown_target")]:
        assert codes(ask(times, [36] * 3, {**FLOW, **change})) == [code], change
    assert codes(ask([*times[:2], "later"], [36] * 3)) == ["plant_time"]
    assert codes(ask(times, [36] * 2)) == ["plant_table"]
    assert codes(ask(times, [36] * 3, utc_offset=10000)) == ["out_of_range"]
    assert codes(ask(times, [36] * 3, max_gap=0)) == ["out_of_range"]
    assert codes(plant_data({**DOC, "results": None}, {"time": times, "tags": {}, "mapping": [FLOW]})) == ["plant_need_results"]
    assert codes(plant_data(DOC, {"time": times, "tags": {"FI-101": [1] * 3}, "mapping": []})) == ["plant_need_mapping"]


def test_nothing_is_written_to_the_document():
    before = copy.deepcopy(DOC)
    text = plant_data_json(json.dumps(DOC), json.dumps({"time": ["2026-12-24", "2026-12-25"], "tags": {"FI-101": [36, 36]}, "mapping": [FLOW]}))
    assert json.loads(text, parse_constant=lambda c: pytest.fail(c))["ok"]
    ask(["2026-12-24", "2026-12-25"], [36, 36])
    assert DOC == before


def test_units_agree_with_the_choices_of_the_app():
    source = (ROOT / "web" / "src" / "analysis" / "plantUnits.ts").read_text(encoding="utf-8")
    for name, (dimension, _, _) in UNITS.items():
        assert f'"{name}"' in source.split(f"{dimension}:")[1].split("]")[0], name
