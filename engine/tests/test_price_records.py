"""Price records with currency and date, and cost index series (T245, T247). Index values are made up."""

from __future__ import annotations

import json

import pytest

from opd_engine.diagrams import DiagramError
from opd_engine.price_records import Series, parse_period
from opd_engine.runtime import price_records, price_records_json


def q(v, u):
    return {"value": v, "unit": u}


def stream(name, start, end):
    return {"id": name, "from": {"unit": start, "port": "out"}, "to": {"unit": end, "port": "in"}}


DOC = {"units": [{"id": "F", "type": "feed"}, {"id": "R", "type": "heater"}, {"id": "S", "type": "splitter"}, {"id": "P", "type": "product"}, {"id": "W", "type": "product"}],
       "streams": [stream("S1", "F", "R"), stream("S2", "R", "S"), stream("S3", "S", "P"), stream("S4", "S", "W")],
       "results": {"converged": True, "streams": {n: {"mass_flow": q(m, "kg/s"), "molar_flow": q(m * 10, "mol/s"), "volumetric_flow": q(m / 800, "m3/s")}
                                                  for n, m in (("S1", 2.0), ("S2", 2.0), ("S3", 1.5), ("S4", 0.5))}}}
INDEX = {"name": "Example index", "points": [{"date": "2020", "value": 500.0}, {"date": "2022", "value": 600.0}, {"date": "2024", "value": 660.0}]}


def codes(result):
    return [i["code"] for i in result["issues"]]


def record(**change):
    return {"stream": "S3", "price": 1.2, "currency": "USD", "per": "kg", "date": "2024", "source": "quote", **change}


def ask(prices=(), **more):
    return price_records(DOC, {"target": {"currency": "USD", "date": "2024"}, "prices": list(prices), **more})


def test_periods():
    assert parse_period("2023") == (2023.0, 2024.0)
    assert parse_period("2023-02") == pytest.approx((2023 + 31 / 365, 2023 + 59 / 365))
    assert parse_period("2024-12-31") == pytest.approx((2024 + 365 / 366, 2025.0))
    for bad in ("23", "2023-13", "2023-02-29", "2023/02", None, "1700"):
        with pytest.raises(DiagramError):
            parse_period(bad)


def test_a_series_is_read_by_period_mean_or_line():
    yearly = Series(INDEX["points"], "x")
    assert yearly.at("2022") == (600.0, "given")
    assert yearly.at("2021") == (pytest.approx(550.0), "interpolated")  # middle of 2020 and 2022
    monthly = Series([{"date": f"2023-{m:02d}", "value": 100.0 + m} for m in range(1, 13)], "m")
    assert monthly.at("2023") == (pytest.approx(106.5), "mean")
    assert monthly.at("2023-04") == (104.0, "given")
    with pytest.raises(DiagramError):
        monthly.at("2024-06")
    assert Series([{"date": "2023", "value": 7.0}], "one").at("2023-03-04") == (7.0, "given")
    with pytest.raises(DiagramError):  # the last half year is outside the middles of the series
        yearly.at("2025")


def test_escalation_and_exchange_by_hand():
    r = ask(costs=[{"name": "Reactor", "amount": 1e5, "currency": "EUR", "date": "2020", "source": "quote"}], index=INDEX,
            rates=[{"currency": "EUR", "date": "2020", "value": 1.14}, {"currency": "EUR", "date": "2024", "value": 1.08}])
    row = r["price_records"]["costs"][0]
    assert row["exchange_rate"] == 1.14 and row["index_factor"] == pytest.approx(1.32)
    assert row["converted"] == pytest.approx(1e5 * 1.14 * 1.32) and not codes(r)


def test_yearly_amounts_by_unit_of_the_price():
    r = ask([record(), record(stream="S1", price=300.0, per="t"), record(stream="S4", price=-2.0, per="m3")], operating_hours=8000)
    assert not codes(r)
    by = {p["stream"]: p for p in r["price_records"]["prices"]}
    assert by["S3"]["role"] == "product" and by["S1"]["role"] == "feed"
    assert by["S3"]["yearly_amount"] == pytest.approx(1.2 * 1.5 * 3600 * 8000)
    assert by["S1"]["yearly_quantity"] == pytest.approx(2.0 * 3.6 * 8000)
    assert by["S4"]["yearly_amount"] == pytest.approx(-2.0 * 0.5 / 800 * 3600 * 8000)  # disposal is paid for
    v = r["values"]
    assert v["revenue"]["value"] == pytest.approx(by["S3"]["yearly_amount"] + by["S4"]["yearly_amount"])
    assert v["margin"]["value"] == pytest.approx(v["revenue"]["value"] - 300 * 2.0 * 3.6 * 8000)
    assert ask([record(per="kmol")])["price_records"]["prices"][0]["yearly_quantity"] == pytest.approx(15 / 1000 * 3600 * 8000)
    assert ask([record(per="lb")])["price_records"]["prices"][0]["yearly_quantity"] == pytest.approx(1.5 / 0.45359237 * 3600 * 8000)


def test_what_is_left_open_is_said():
    assert codes(ask([record(date="2020")])) == ["price_not_escalated", "price_unpriced"]
    r = ask([record(source="")])
    assert codes(r) == ["price_no_source", "price_unpriced"] and r["issues"][1]["params"]["items"] == ["S1", "S4"]


def test_bad_records_are_named():
    twice = {"points": [{"date": "2020", "value": 1.0}, {"date": "2020", "value": 2.0}]}
    for result, code in [
        (ask(), "price_need_records"), (ask([record(stream="S2")]), "price_stream_boundary"), (ask([record(stream="S9")]), "plant_unknown_target"),
        (ask([record(currency="EUR")]), "price_rate_missing"), (ask([record(currency="")]), "price_currency"), (ask([record(date="soon")]), "price_date"),
        (ask([record(price=None)]), "out_of_range"), (ask([record(per="barrel")]), "invalid_option"), (ask([record(), record()]), "price_stream_twice"),
        (ask([record(date="2010")], index=INDEX), "price_series_range"), (ask([record()], index=twice), "price_series_twice"),
        (ask([record()], index={"points": [{"date": "2020", "value": 0}]}), "out_of_range"), (ask([record()], operating_hours=9000), "out_of_range"),
    ]:
        assert not result["ok"] and codes(result) == [code]
    no_run = price_records({**DOC, "results": None}, {"target": {"currency": "USD", "date": "2024"}, "prices": [record()]})
    assert codes(no_run) == ["safety_need_results"]


def test_json_is_strict():
    text = price_records_json(json.dumps(DOC), json.dumps({"target": {"currency": "usd", "date": "2024"}, "prices": [record()], "index": INDEX}))
    assert json.loads(text, parse_constant=lambda c: pytest.fail(c))["price_records"]["currency"] == "USD"
