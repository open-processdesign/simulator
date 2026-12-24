import jsonschema
import pytest

from opd_engine.models import load
from test_flowsheet_solids import SCHEMA, stream
from test_reference_adapter import ENGINE, feed_doc, q


def case(cas="7647-14-5"):
    feed = stream("A", "F", "E")
    feed["state"] = {"temperature": q(298.15, "K"), "pressure": q(1e5, "Pa"),
                     "molar_flow": q(60, "mol/s"), "mole_fractions": {"w": 55/60, "s": 5/60}}
    return feed_doc([{"id": "F", "type": "feed"}, {"id": "E", "type": "evaporator",
                     "specs": {"water_fraction": q(0.5, "1"), "temperature": q(350, "K")}},
                     {"id": "C", "type": "crystallizer", "specs": {"temperature": q(298.15, "K")}},
                     {"id": "P", "type": "product"}, {"id": "V", "type": "product"}],
                    [feed, stream("B", "E", "C"), stream("D", "C", "P"), stream("G", "E", "V", "vapor")],
                    "PITZER", [{"id": "w", "name": "water", "cas": "7732-18-5"},
                               {"id": "s", "name": "salt", "cas": cas}])


@pytest.mark.parametrize("cas,mw,limit", [("7647-14-5", .05844277, 6.16), ("7447-40-7", .0745513, 4.76)])
def test_brine_closure(cas, mw, limit):
    result = ENGINE.simulate(case(cas))
    assert result.converged, result.issues
    load(result.document)
    jsonschema.validate(result.document, SCHEMA)
    streams = result.document["results"]["streams"]
    liquid = streams["D"]
    solid = liquid["solids"]["s"]["mass_flow"]
    assert solid + liquid["mass_flow"]["value"] + streams["G"]["mass_flow"]["value"] == pytest.approx(
        55 * .01801528 + 5 * mw)
    dissolved = liquid["molar_flow"]["value"] * liquid["mole_fractions"]["s"]
    assert dissolved + solid / mw == pytest.approx(5)
    assert dissolved / (27.5 * .01801528) == pytest.approx(limit, rel=.03)


@pytest.mark.parametrize("value", [0, 1, -1])
def test_reject_bad_removal(value):
    doc = case()
    doc["units"][1]["specs"]["water_fraction"]["value"] = value
    assert ENGINE.validate(doc)[0].target.id == "E"
    assert not ENGINE.simulate(doc).converged
