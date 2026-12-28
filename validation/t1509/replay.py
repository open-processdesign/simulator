"""Patil and Jadhav System 2. Run from the root with the reference engine."""
import json
import math
from pathlib import Path

from opd_engine.runtime import simulate

# Table 1 p. 1626. Same feed rate and fractions as System 1.
FEED = {"benzene": .33, "toluene": .33, "ethylbenzene": .34}
MINIMA = (.995, .96, .96)
PRESSURE = 175000  # 1.75 bar
# Table 4 p. 1629 (stages and feed stage), p. 1630 (R, D, B, Qc, Qr).
# Rates in kmol/h and duties in kW. Preserve printed precision of outputs.
COLUMNS = {
    "direct": [(51, 22, 3.125, 32.9, "67.1", "-1114.50", "649.00"),
               (35, 18, 2.593, 32.775, "34.325", "-1057.88", "1067.51")],
    "indirect": [(51, 19, 1.57, 65.5, "34.5", "-1489.82", "1019.23"),
                 (35, 27, 1.65, 32.7, "32.8", "-711.98", "726.65")],
}
TOTALS = {"direct": "1716.5", "indirect": "1745.88"}  # Table 4 p. 1630


def document(order):
    path = Path(__file__).resolve().parents[1] / f"patil-{order}.case.json"
    doc = json.loads(path.read_text())["document"]
    doc["name"] = f"Patil and Jadhav, System 2, {order}"
    doc["description"] = "Fixed-column replay under D958"
    doc["components"][-1] = {"id": "ethylbenzene", "name": "ethylbenzene", "cas": "100-41-4"}
    units = {u["id"]: u for u in doc["units"]}
    units["PROD-3"]["label"] = "ethylbenzene"
    feed = next(s["state"] for s in doc["streams"] if s["id"] == "S1")
    feed["pressure"]["value"] = PRESSURE
    feed["mole_fractions"] = FEED.copy()
    assert feed["molar_flow"]["value"] == 100 / 3.6 and doc["thermo"]["package"] == "PR"
    for i, (n, tray, reflux, rate, *_) in enumerate(COLUMNS[order], 1):
        column = units[f"T-{i}"]
        assert column["options"] == {"condenser": "total", "reboiler": "kettle"}
        for key, value in zip(("number_of_stages", "feed_stage", "reflux_ratio", "top_rate"),
                              (n, tray, reflux, rate/3.6), strict=True):
            column["specs"][key]["value"] = value
    return doc


def report(label, value, printed, heat=False):
    ref = float(printed)
    limit = .5 * 10**-len(printed.split(".")[1])
    if heat:
        limit += .02 * abs(ref)
    ok = abs(value-ref) <= limit and (not heat or value*ref > 0)
    print(label, value, printed, limit, "within" if ok else "outside")


def replay(order):
    doc = document(order)
    answer = simulate(doc)
    if not answer["converged"]:
        print(order, "failed", answer["issues"])
        return
    result = answer["document"]["results"]
    streams = result["streams"]
    inlet = {s["to"]["unit"]: streams[s["id"]] for s in doc["streams"]}
    outlet = {(s["from"]["unit"], s["from"]["port"]): streams[s["id"]] for s in doc["streams"]}
    total = 0
    for i, (n, tray, reflux, rate, bottoms, qc, qr) in enumerate(COLUMNS[order], 1):
        uid = f"T-{i}"
        unit = result["units"][uid]
        assert len(result["profiles"][uid]["axis"]["values"]) == n
        assert unit["pressure"]["value"] == PRESSURE and unit["column_pressure_drop"]["value"] == 0
        assert inlet[uid]["vapor_fraction"]["value"] == 0
        assert abs(unit["reflux_ratio"]["value"]-reflux) <= 8*math.ulp(reflux)
        d, b = (outlet[uid, port]["molar_flow"]["value"]*3.6 for port in ("top", "bottom"))
        assert abs(d-rate) <= 8*math.ulp(rate)
        assert abs(inlet[uid]["molar_flow"]["value"]*3.6-d-b) <= 1e-5
        print(order, uid, "stages/feed", n, tray)
        report("bottoms", b, bottoms)
        report("condenser", unit["condenser_duty"]["value"]/1000, qc, True)
        heat = unit["reboiler_duty"]["value"]/1000
        report("reboiler", heat, qr, True)
        total += heat
    report("total", total, TOTALS[order], True)
    for i, (key, minimum) in enumerate(zip(FEED, MINIMA, strict=True), 1):
        product = inlet[f"PROD-{i}"]
        x = product["mole_fractions"][key]
        recovery = x*product["molar_flow"]["value"]*3.6/(100*FEED[key])
        print(key, "purity", x, "met" if x >= minimum else "below", "recovery", recovery)


if __name__ == "__main__":
    for sequence in COLUMNS:
        replay(sequence)
