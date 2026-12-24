import json
import math

import pytest

from opd_engine import solubility_data as module
from opd_engine.solubility_data import solubility_data

PAIR = {"solute": "7647-14-5", "solvent": "7732-18-5"}


def test_records_and_mass_percent():
    r = solubility_data(PAIR)
    assert r["ok"] and len(r["records"]) == 5
    assert len({(row["temperature"], row["published"]["value"]) for row in r["records"]}) == 5
    assert r["validity"]["temperature"] == [290.77, 302.01]
    for row in r["records"]:
        assert row["solid_phase"] == "halite"
        assert row["solute"]["cas"] == PAIR["solute"] and row["solvent"]["cas"] == PAIR["solvent"]
        assert 0 < row["mole_fraction"] < 1
        assert all(row["source"][k] for k in ("publisher", "title", "year", "url", "license", "attribution", "table"))
        assert row["comparison"]["status"] == "calculated"
    # 100 g solution: 26.18 g salt / 58.44 = 0.448 mol.
    # 73.82 g water / 18.015 = 4.098 mol, so x is about 0.09856.
    assert r["records"][0]["mole_fraction"] == pytest.approx(0.09856, abs=0.00002)
    json.dumps(r, allow_nan=False)


def test_interpolation_replicates_and_limits():
    a = solubility_data({**PAIR, "temperature": 290.77})["estimate"]
    b = solubility_data({**PAIR, "temperature": 301.79})["estimate"]
    c = solubility_data({**PAIR, "temperature": 2 / (1 / 290.77 + 1 / 301.79)})["estimate"]
    assert a["method"] == b["method"] == "measured"
    assert c["method"] == "interpolated"
    # The midpoint in inverse temperature gives the geometric mean.
    assert c["mole_fraction"] == pytest.approx(math.sqrt(a["mole_fraction"] * b["mole_fraction"]))
    # At 28.64 C the two solutions contain 0.45072 and 0.45106 mol NaCl
    # per 100 g, with 4.08882 and 4.08770 mol water. Mean x rounds to 0.09933.
    assert b["mole_fraction"] == pytest.approx(0.09933, abs=0.000005)
    r = solubility_data({**PAIR, "solid_phase": "halite", "temperature": 310})
    assert r["ok"] and r["estimate"] is None and r["issues"][0]["severity"] == "warning"


def test_filters_and_bad_input():
    for request in (None, {**PAIR, "solid_phase": "hydrate"}, {**PAIR, "temperature": float("inf")}):
        r = solubility_data(request)
        assert not r["ok"]
        json.dumps(r, allow_nan=False)
    assert solubility_data({**PAIR, "solid_phase": "hydrate"})["available"]["solid_phase"] == ["halite"]


def test_interpolation_stops_at_phase_change(monkeypatch):
    cas = PAIR["solute"]
    solute, _ = module.SOLUTES[cas]
    monkeypatch.setitem(module.SOLUTES, cas, (solute, ((20, 26, "phase-a"), (25, 27, "phase-b"), (30, 28, "phase-a"))))
    for phase in ({}, {"solid_phase": "phase-a"}):
        r = solubility_data({**PAIR, **phase, "temperature": 295})
        assert r["estimate"] is None and r["issues"][0]["severity"] == "warning"


@pytest.mark.parametrize("cas,count", [("7647-14-5", 5), ("7447-40-7", 11), ("7778-80-5", 6),
                                       ("10043-52-4", 14), ("7757-82-6", 22)])
def test_catalog(cas, count):
    result = solubility_data({**PAIR, "solute": cas})
    assert result["ok"]
    rows = result["records"]
    assert len(rows) == len({(r["temperature"], r["solid_phase"], r["published"]["value"]) for r in rows}) == count
    for row in rows:
        assert row["solute"]["cas"] == cas and row["solvent"]["cas"] == PAIR["solvent"]
        assert row["solid_phase"] and 0 < row["mole_fraction"] < 1
        assert all(row["source"][k] for k in ("publisher", "year", "title", "url", "license", "attribution", "table"))
    json.dumps(result, allow_nan=False)


def test_calcium_chloride_hydrates():
    request = {**PAIR, "solute": "10043-52-4"}
    result = solubility_data({**request, "temperature": 304})
    assert result["estimate"] is None and result["issues"][0]["severity"] == "warning"
    filtered = solubility_data({**request, "solid_phase": "CaCl2·6H2O"})
    assert len(filtered["records"]) == 4
    first = filtered["records"][0]
    assert first["comparison"]["status"] == "missing"
    # 38.96 g of anhydrous salt is 0.3511 mol; 61.04 g water is 3.388 mol.
    assert first["mole_fraction"] == pytest.approx(0.0939, abs=0.00003)
