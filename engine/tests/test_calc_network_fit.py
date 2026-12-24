"""Several rate constants at once (T414)."""

import math

import pytest

from opd_engine.calc import run

# Thermal isomerization of α-pinene at 189.5 °C, Fuguitt and Hawkins (1947); the data as in the COPS problem set (GAMS model library, pinene)
PINENE = """T t pinene dipentene alloocimene pyronene dimer
462.65 0 100 0 0 0 0
462.65 1230 88.35 7.3 2.3 0.4 1.75
462.65 3060 76.4 15.6 4.5 0.7 2.8
462.65 4920 65.1 23.1 5.3 1.1 5.8
462.65 7800 50.4 32.9 6.0 1.5 9.3
462.65 10680 37.5 42.7 6.0 1.9 12.0
462.65 15030 25.9 49.1 5.9 2.2 17.0
462.65 22620 14.0 57.4 5.1 2.6 21.0
462.65 36420 4.5 63.1 3.8 2.9 25.7"""
SCHEME = """pinene -> dipentene ; k = 1e-4
pinene -> alloocimene ; k = 1e-4
alloocimene -> pyronene ; k = 1e-4
alloocimene -> dimer ; k = 1e-4
dimer -> alloocimene ; k = 1e-4"""


def fitted(reactions, data, **more):
    out = run("network_fit", None, {"reactions": reactions, "data": data, **more})
    assert out["ok"], out["issues"]
    return {row[0]: row[1:] for row in out["tables"]["fitted"]["rows"]}, out


def test_alpha_pinene():
    """Benchmarking Optimization Software with COPS 3.0 (Argonne, 2004), problem 5: least sum of squares 19.8721. The report
    gives no constants; those below are our own result, kept against changes."""
    found, out = fitted(SCHEME, PINENE)
    for name, value in (("k1", 5.93e-5), ("k2", 2.96e-5), ("k3", 2.05e-5), ("k4", 27.5e-5), ("k5", 4.00e-5)):
        assert found[name][0] == pytest.approx(value, rel=0.005)
        assert found[name][2] < value < found[name][3]
    assert out["values"]["sum_of_squares"]["value"] == pytest.approx(19.8721, abs=1e-3)
    assert out["values"]["points"]["value"] == 40 and not out["issues"]


def series(temperatures, k1, E1, k2, E2, reference=350.0, columns=(0, 1, 2)):
    """Exact A → B → C."""
    names = ["A", "B", "C"]
    lines = ["T t " + " ".join(names[i] for i in columns)]
    for T in temperatures:
        a, b = (k * math.exp(-E / 8.314462618 * (1 / T - 1 / reference)) for k, E in ((k1, E1), (k2, E2)))
        for t in (0, 100, 300, 600, 1000, 2000):
            x = 1000 * math.exp(-a * t)
            y = 1000 * a / (b - a) * (math.exp(-a * t) - math.exp(-b * t))
            lines.append(f"{T} {t} " + " ".join(f"{(x, y, 1000 - x - y)[i]:.8f}" for i in columns))
    return "\n".join(lines)


def test_exact_series_gives_back_constants_and_energies():
    data = series((330.0, 350.0, 370.0), 1e-3, 60000, 2e-3, 80000)
    found, out = fitted("A -> B ; k = 5e-3 ; Ea = 50000\nB -> C ; k = 5e-4 ; Ea = 50000", data, reference_temperature=350.0)
    assert found["k1"][0] == pytest.approx(1e-3, rel=1e-5) and found["k2"][0] == pytest.approx(2e-3, rel=1e-5)
    assert found["Ea1"][0] == pytest.approx(60000, rel=1e-4) and found["Ea2"][0] == pytest.approx(80000, rel=1e-4)
    kept, _ = fitted("A -> B ; k = 1e-3* ; Ea = 60000*\nB -> C ; k = 5e-4 ; Ea = 80000*", data, reference_temperature=350.0)
    assert set(kept) == {"k2"} and kept["k2"][0] == pytest.approx(2e-3, rel=1e-5)


def test_constants_the_data_cannot_tell_apart():
    """Two paths from A to unmeasured products: only the sum of the constants shows in A."""
    data = series((350.0,), 1e-3, 0, 2e-3, 0, columns=(0,))
    found, out = fitted("A -> P ; k = 4e-4\nA -> Q ; k = 7e-4", data)
    issue = next(i for i in out["issues"] if i.code == "network_unidentified")
    assert "k1" in issue.params["constants"] and "k2" in issue.params["constants"]
    assert found["k1"][0] + found["k2"][0] == pytest.approx(1e-3, rel=1e-4)
    assert found["k1"][1] is None  # no standard error is given for them


def test_orders_and_stoichiometry():
    """2 A → B with r = k C_A²: 1/C = 1/C0 + 2 k t."""
    lines = ["T t A B", "300 0 100 0"] + [f"300 {t} {1 / (0.01 + 2 * 1e-4 * t):.10f} {(100 - 1 / (0.01 + 2 * 1e-4 * t)) / 2:.10f}" for t in (20, 50, 100, 300)]
    for law in ("2 A -> B ; k = 1e-3", "2 A -> B ; k = 1e-3 ; orders A 2"):
        assert fitted(law, "\n".join(lines))[0]["k1"][0] == pytest.approx(1e-4, rel=1e-5)


@pytest.mark.parametrize(("change", "code"), [
    ({"reactions": "A = B ; k = 1"}, "network_reaction"), ({"reactions": "A -> B"}, "network_constant"), ({"reactions": "A -> B ; k = -1"}, "network_constant"),
    ({"reactions": "A -> B ; k = 1 ; order A"}, "network_reaction"), ({"reactions": "A -> B ; k = 1*"}, "network_nothing"), ({"data": "T t A\n300 5 1"}, "network_data"),
    ({"data": "T t A\n300 0 1\n300 5 x"}, "network_data"), ({"data": "T t A\n300 0 1\n300 5 0.5"}, "network_too_few"), ({"data": ""}, "missing_spec"),
])
def test_input_problems(change, code):
    out = run("network_fit", None, {"reactions": "A -> B ; k = 1e-3", "data": "T t A\n300 0 10\n300 5 9\n300 10 8", **change})
    assert not out["ok"] and out["issues"][0].code == code
