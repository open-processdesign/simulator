import pytest

from opd_engine.calc import run

#: Typed again from the source, so that a changed constant is noticed.
MEASURED = {273.15: 2.63e6, 278.15: 4.32e6, 283.15: 6.95e6, 288.15: 12.41e6, 293.15: 23.08e6}


def values(**request):
    answer = run("methane_hydrate", None, request)
    assert answer["ok"], answer["issues"]
    return {k: v["value"] for k, v in answer["values"].items()}


@pytest.mark.parametrize("t,p", MEASURED.items())
def test_meets_the_measured_points_from_both_sides(t, p):
    assert values(temperature=t) == {"hydrate_pressure": pytest.approx(p)}
    assert values(pressure=p) == {"hydrate_temperature": pytest.approx(t)}


def test_between_two_points():
    p = values(temperature=280)["hydrate_pressure"]
    assert 4.32e6 < p < 6.95e6
    assert values(pressure=p)["hydrate_temperature"] == pytest.approx(280)


@pytest.mark.parametrize("pressure,code", [(6e6, "hydrate_stable"), (4e6, "hydrate_free")])
def test_says_on_which_side_a_state_is(pressure, code):
    answer = run("methane_hydrate", None, {"temperature": 280, "pressure": pressure})
    assert [i.code for i in answer["issues"]] == [code]
    assert (answer["values"]["margin"]["value"] < 0) == (code == "hydrate_stable")


@pytest.mark.parametrize("request_", [{}, {"temperature": 270}, {"temperature": 294}, {"pressure": 1e5}, {"pressure": 24e6},
                                      {"pressure": -1}, {"temperature": "280"}, {"temperature": 280, "salt": 1}])
def test_what_the_data_do_not_cover_is_refused(request_):
    answer = run("methane_hydrate", None, request_)
    assert not answer["ok"] and answer["issues"] and not answer["values"]
